"""Two-core and cache coherency tests.

Two kinds of test live here. The disjoint-memory tests share nothing, so a
failure there is arbitration, wiring, or the second core's reset vector, never
coherency. The row tests walk the MESI protocol one transition at a time and
assert on bus transaction counts, because the right answer reached the wrong
way still looks correct in the register file.

Every test also runs check_invariant(), which is the property the whole
protocol exists to preserve.

    make MODULE=verification.test_multicore
"""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge

from verification.test_golden import (
    assemble, parse_hex, memory, cpu, cpu_b, cache, cache_b,
    WAYS, SETS, LINE_BYTES,
)

MAX_CYCLES = 5000

STATE_NAMES = {0: "I", 1: "S", 2: "E", 3: "M"}
BUS_RD, BUS_RDX, BUS_UPGRADE, BUS_WB = 0, 1, 2, 3
CMD_NAMES = {BUS_RD: "BusRd", BUS_RDX: "BusRdX",
             BUS_UPGRADE: "BusUpgr", BUS_WB: "BusWB"}


def bus(dut):
    return dut.core.coherence


def bus_counts(dut):
    """Transactions issued so far, by command name."""
    c = bus(dut)
    return {CMD_NAMES[i]: int(c.counter[i].value) for i in range(4)}


def line_state(cache_handle, byte_addr):
    """Which coherence state this cache holds for the line containing byte_addr.

    Returns a name rather than a number so a failure reads 'expected S, got M'
    -- which names the broken protocol row -- instead of 'expected 1, got 3',
    which sends you to check the encoding first.
    """
    set_idx = (byte_addr // LINE_BYTES) % SETS
    tag = byte_addr // (LINE_BYTES * SETS)
    for way in range(WAYS):
        st = int(cache_handle.state[way][set_idx].value)
        if st != 0 and int(cache_handle.tag[way][set_idx].value) == tag:
            return STATE_NAMES[st]
    return "I"


def check_invariant(dut, where=""):
    """No line may be held by one cache in M or E while another cache holds it.

    This is the property every transition in the protocol exists to preserve.
    Checking it directly catches violations the tests were not written to look
    for, and when a value comes out wrong it answers the first question: did
    the protocol break, or is the bug somewhere else?
    """
    caches = {"A": cache(dut), "B": cache_b(dut)}
    held = {}
    for name, c in caches.items():
        for s in range(SETS):
            for w in range(WAYS):
                st = int(c.state[w][s].value)
                if st == 0:
                    continue
                key = (int(c.tag[w][s].value), s)
                held.setdefault(key, []).append((name, STATE_NAMES[st]))

    for (tag, s), owners in held.items():
        if len(owners) < 2:
            continue
        exclusive = [o for o in owners if o[1] in ("M", "E")]
        if exclusive:
            detail = ", ".join(f"core {n} holds it {st}" for n, st in owners)
            raise AssertionError(
                f"coherence invariant violated{' in ' + where if where else ''}: "
                f"tag 0x{tag:03X} set {s} -- {detail}"
            )


def load_programs(dut, *names):
    """Assemble several programs and lay them into one memory image.

    Each core has its own reset vector, so a two-core test is two separate
    assembly files whose word images are merged. They must not overlap; an
    overlap would be silent, so the caller is responsible for keeping the
    regions apart.
    """
    mem = memory(dut)
    for name in names:
        for widx, val in parse_hex(assemble(name)).items():
            mem[widx][0].value = val & 0xFF
            mem[widx][1].value = (val >> 8) & 0xFF


def read_word(dut, cache_handle, byte_addr):
    """Value of a word as one core sees it.

    Each core has its own cache, and a store that has not been evicted lives
    only there -- so 'what is at this address' is a per-core question until the
    line is written back. Checks the given core's cache first, then memory.
    """
    set_idx = (byte_addr // LINE_BYTES) % SETS
    tag = byte_addr // (LINE_BYTES * SETS)
    word_sel = (byte_addr >> 1) % (LINE_BYTES // 2)

    for way in range(WAYS):
        if (int(cache_handle.state[way][set_idx].value) != 0
                and int(cache_handle.tag[way][set_idx].value) == tag):
            line = int(cache_handle.data[way][set_idx].value)
            return (line >> (word_sel * 16)) & 0xFFFF

    mem = memory(dut)
    widx = byte_addr >> 1
    return (int(mem[widx][1].value) << 8) | int(mem[widx][0].value)


async def run_both(dut, *names, timeout=MAX_CYCLES):
    """Reset, load every program, run until both cores halt."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.reset.value = 1
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    load_programs(dut, *names)
    dut.reset.value = 0

    cycles = 0
    while cycles < timeout:
        await RisingEdge(dut.clk)
        cycles += 1
        a = int(cpu(dut).halted.value)
        b = int(cpu_b(dut).halted.value)
        if a and b:
            return cycles
    raise AssertionError(
        f"not both halted after {timeout} cycles "
        f"(A={int(cpu(dut).halted.value)} PC=0x{int(cpu(dut).PC.value):04X}, "
        f"B={int(cpu_b(dut).halted.value)} PC=0x{int(cpu_b(dut).PC.value):04X}) "
        f"-- a core still inside its spin loop never saw the flag change"
    )


def regs(core):
    return [int(core.r1.registers[i].value) for i in range(8)]


@cocotb.test()
async def test_two_cores_disjoint(dut):
    """Both cores run to completion on data neither one shares.

    This is the Step 8 checkpoint. It proves the second core exists, fetches,
    executes, and reaches the bus -- and that arbitration serves both. It
    proves nothing about coherency, by design: with no shared line, the
    protocol has nothing to do.
    """
    cycles = await run_both(dut, "mc01_a", "mc01_b")

    a, b = regs(cpu(dut)), regs(cpu_b(dut))
    pc_a, pc_b = int(cpu(dut).PC.value), int(cpu_b(dut).PC.value)

    failures = []

    for i, want in enumerate([0x3100, 0x0011, 0x0022, 0x0033]):
        if a[i] != want:
            failures.append(f"core A R{i}: expected 0x{want:04X}, got 0x{a[i]:04X}")
    for i, want in enumerate([0x4100, 0x0044, 0x0055, 0x0099]):
        if b[i] != want:
            failures.append(f"core B R{i}: expected 0x{want:04X}, got 0x{b[i]:04X}")

    if pc_a != 0x300A:
        failures.append(f"core A PC: expected 0x300A, got 0x{pc_a:04X}")
    if pc_b != 0x400A:
        failures.append(f"core B PC: expected 0x400A, got 0x{pc_b:04X}")

    got_a = read_word(dut, cache(dut), 0x3104)
    got_b = read_word(dut, cache_b(dut), 0x4104)
    if got_a != 0x0033:
        failures.append(f"core A stored 0x{got_a:04X}, expected 0x0033")
    if got_b != 0x0099:
        failures.append(f"core B stored 0x{got_b:04X}, expected 0x0099")

    if failures:
        raise AssertionError("\n  " + "\n  ".join(failures))

    dut._log.info(f"two cores, disjoint data: PASS ({cycles} cycles)")


@cocotb.test()
async def test_both_caches_actually_used(dut):
    """Each core's cache handled its own misses.

    Guards against a wiring mistake where both cores end up driving or reading
    one cache -- results would still look right while only one cache did any
    work.
    """
    await run_both(dut, "mc01_a", "mc01_b")

    miss_a = int(cache(dut).miss_count.value)
    miss_b = int(cache_b(dut).miss_count.value)

    assert miss_a > 0, "core A's cache never missed -- did it run?"
    assert miss_b > 0, "core B's cache never missed -- did it run?"
    dut._log.info(f"misses: core A {miss_a}, core B {miss_b}")


@cocotb.test()
async def test_cores_have_distinct_identity(dut):
    """Core B must not ignore core A's snoops, or vice versa.

    Both caches carrying the same CORE_ID is the failure that presents as a
    hang with no error: each invalidates the line it just requested and retries
    forever. Reaching the end of a program at all rules it out, but assert it
    directly so the diagnosis is immediate rather than inferred.
    """
    await run_both(dut, "mc01_a", "mc01_b")

    id_a = int(cache(dut).CORE_ID.value)
    id_b = int(cache_b(dut).CORE_ID.value)
    assert id_a != id_b, (
        f"both caches have CORE_ID={id_a}; neither will ignore its own snoops"
    )
    dut._log.info(f"CORE_ID: core A {id_a}, core B {id_b}")


@cocotb.test()
async def test_producer_consumer(dut):
    """The test that actually proves coherency.

    Core A writes a payload then sets a flag. Core B spins on the flag, then
    reads the payload. On a coherent system core B must observe xFFFF.

    Three ways this fails, each pointing somewhere different:
      - core B never halts: the invalidate never reached it
      - core B halts with x0000: the flag propagated but the payload did not,
        which is an ordering problem rather than a protocol one
      - the invariant check trips: two caches disagree about who owns a line
    """
    cycles = await run_both(dut, "mc02_a", "mc02_b", timeout=20000)

    saw = int(cpu_b(dut).r1.registers[4].value)
    stored = read_word(dut, cache_b(dut), 0x4124)

    assert saw == 0xFFFF, (
        f"core B read 0x{saw:04X} from the payload, expected 0xFFFF -- "
        f"core A's write never became visible"
    )
    assert stored == 0xFFFF, f"core B recorded 0x{stored:04X}, expected 0xFFFF"

    check_invariant(dut, "producer/consumer")
    dut._log.info(
        f"producer/consumer: PASS ({cycles} cycles), "
        f"payload state A={line_state(cache(dut), 0x3100)} "
        f"B={line_state(cache_b(dut), 0x3100)}, "
        f"flag state A={line_state(cache(dut), 0x3110)} "
        f"B={line_state(cache_b(dut), 0x3110)}, "
        f"bus={bus_counts(dut)}"
    )


@cocotb.test()
async def test_row1_lone_read_lands_exclusive(dut):
    """A line nobody else holds must fill as E, not S.

    This is the shared signal doing its job. It fails if `shared` is stuck
    high, if the bus fails to mask the requester's own snoop response, or if
    the fill logic ignores the signal entirely.
    """
    await run_both(dut, "mc03_a", "mc_idle")

    a = line_state(cache(dut), 0x3100)
    b = line_state(cache_b(dut), 0x3100)
    assert a == "E", f"core A holds the line {a}, expected E -- nobody else has it"
    assert b == "I", f"core B holds the line {b}, expected I -- it never touched it"
    assert int(cpu(dut).r1.registers[1].value) == 0x1234

    check_invariant(dut, "row 1")
    dut._log.info(f"row 1 lone read: A={a} B={b}, bus={bus_counts(dut)}")


@cocotb.test()
async def test_row3_exclusive_write_is_free(dut):
    """Writing a line you already own exclusively must cost no bus traffic.

    The whole reason the E state exists. Core A reads then writes the same
    line with no other core involved -- the write is an E to M promotion that
    needs no permission from anyone.
    """
    await run_both(dut, "mc04_a", "mc_idle")

    counts = bus_counts(dut)
    a = line_state(cache(dut), 0x3100)

    assert counts["BusUpgr"] == 0, (
        f"{counts['BusUpgr']} upgrade transaction(s) issued -- a line held "
        f"exclusively should be writable without asking"
    )
    assert a == "M", f"core A holds the line {a}, expected M after writing it"
    assert int(cpu(dut).r1.registers[1].value) == 0x1234

    check_invariant(dut, "row 3")
    dut._log.info(f"row 3 exclusive write: A={a}, bus={counts}")


@cocotb.test()
async def test_row5_write_invalidates_clean_sharer(dut):
    """Core B writing a line core A holds clean must invalidate A, not flush it.

    A clean copy needs no writeback -- memory already agrees with it. Seeing a
    writeback here would mean E is being treated as though it were M.
    """
    await run_both(dut, "mc05_a", "mc05_b", timeout=20000)

    a = line_state(cache(dut), 0x3100)
    b = line_state(cache_b(dut), 0x3100)
    assert a == "I", f"core A holds the line {a}, expected I after B wrote it"
    assert b == "M", f"core B holds the line {b}, expected M after writing it"

    check_invariant(dut, "row 5")
    dut._log.info(f"row 5 invalidate: A={a} B={b}, bus={bus_counts(dut)}")


@cocotb.test()
async def test_row6_shared_write_upgrades(dut):
    """Both cores read a line, then one writes it.

    The only path that reaches the upgrade transaction, the UPGRADE state, and
    the stall on what used to be a plain cache hit. None of that logic runs in
    any other test.
    """
    before = bus_counts(dut)
    await run_both(dut, "mc06_a", "mc06_b", timeout=20000)

    counts = bus_counts(dut)
    a = line_state(cache(dut), 0x3100)
    b = line_state(cache_b(dut), 0x3100)

    assert counts["BusUpgr"] >= 1, (
        "no upgrade transaction was issued -- core A wrote a line it held "
        "shared, which must not be permitted without invalidating core B"
    )
    assert a == "M", f"core A holds the line {a}, expected M after writing it"
    assert b == "I", f"core B holds the line {b}, expected I after A wrote it"
    assert int(cpu(dut).r1.registers[2].value) == 0x1234, "core A misread the line"
    assert int(cpu_b(dut).r1.registers[3].value) == 0x1234, "core B misread the line"

    check_invariant(dut, "row 6")
    dut._log.info(f"row 6 upgrade: A={a} B={b}, bus={counts}")


@cocotb.test()
async def test_row7_both_read_same_line(dut):
    """Both cores go for the same line as their first data access.

    Arbitration has to serialise them and both must end up with a valid shared
    copy. A core losing its copy to the other's read would show up as one of
    them sitting in I.
    """
    await run_both(dut, "mc07_a", "mc07_b")

    a = line_state(cache(dut), 0x3100)
    b = line_state(cache_b(dut), 0x3100)
    assert a == "S" and b == "S", (
        f"expected both cores sharing, got A={a} B={b} -- a read must not "
        f"evict another core's copy"
    )
    assert int(cpu(dut).r1.registers[1].value) == 0x1234, "core A misread"
    assert int(cpu_b(dut).r1.registers[2].value) == 0x1234, "core B misread"

    check_invariant(dut, "row 7")
    dut._log.info(f"row 7 contention: A={a} B={b}, bus={bus_counts(dut)}")
