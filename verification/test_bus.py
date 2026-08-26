"""Standalone tests for coherence_bus.

Runs the bus on its own, before any cache exists. Python plays both caches and
main memory, so every scenario can be set up exactly rather than coaxed out of
a running program.

    make TOPLEVEL=coherence_bus MODULE=verification.test_bus \
         VERILOG_SOURCES=$PWD/rtl/coherence_bus.sv
"""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

IDLE, SNOOP, FLUSH, ACCESS = 0, 1, 2, 3
BUS_RD, BUS_RDX, BUS_UPGRADE, BUS_WB = 0, 1, 2, 3
NAMES = {IDLE: "IDLE", SNOOP: "SNOOP", FLUSH: "FLUSH", ACCESS: "ACCESS"}

LATENCY = 4
FILL_DATA = 0x1111_2222_3333_4444_5555_6666_7777_8888


async def setup(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for sig in ("request_a", "cmd_a", "addr_a", "wdata_a",
                "request_b", "cmd_b", "addr_b", "wdata_b",
                "snoop_hit_a", "snoop_m_a", "snoop_wdata_a",
                "snoop_hit_b", "snoop_m_b", "snoop_wdata_b",
                "mem_ready", "mem_rdata"):
        getattr(dut, sig).value = 0
    dut.reset.value = 1
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    dut.reset.value = 0
    await RisingEdge(dut.clk)


def drive_request(dut, core, cmd, addr, wdata=0):
    """Hold a request the way a cache does -- until it sees done."""
    if core == 0:
        dut.request_a.value, dut.cmd_a.value = 1, cmd
        dut.addr_a.value, dut.wdata_a.value = addr, wdata
    else:
        dut.request_b.value, dut.cmd_b.value = 1, cmd
        dut.addr_b.value, dut.wdata_b.value = addr, wdata


def drive_snoop(dut, core, hit=0, m=0, wdata=0):
    """Set what the *other* cache reports when snooped."""
    if core == 0:
        dut.snoop_hit_a.value, dut.snoop_m_a.value = hit, m
        dut.snoop_wdata_a.value = wdata
    else:
        dut.snoop_hit_b.value, dut.snoop_m_b.value = hit, m
        dut.snoop_wdata_b.value = wdata


async def run(dut, core, timeout=60):
    """Step until the given core sees done.

    Returns the state trace, every memory access observed, and the value of
    shared at completion -- so a test can assert on the path taken rather than
    only the final result.

    Memory is modelled to match tb/main_memory.sv: a busy flag plus a
    countdown, ready asserted combinationally when busy and the count reaches
    zero. That matters because the bus holds mem_request high across the
    FLUSH -> ACCESS boundary, and both halves must be serviced as separate
    transfers rather than one.

    Ordering inside a cycle: settle, read mem_request, drive mem_ready, settle
    again, then sample done. Sampling before driving would miss the completion
    cycle entirely, because done is combinational on mem_ready.
    """
    trace, mem_ops = [], []
    busy, countdown = False, 0

    for _ in range(timeout):
        await RisingEdge(dut.clk)
        await Timer(1, units="ns")

        mem_req = int(dut.mem_request.value)
        mem_we = int(dut.mem_we.value)
        mem_addr = int(dut.mem_addr.value)
        mem_wdata = int(dut.mem_wdata.value)

        ready_now = busy and countdown == 0
        dut.mem_ready.value = 1 if ready_now else 0
        if ready_now:
            dut.mem_rdata.value = FILL_DATA

        await Timer(1, units="ns")

        trace.append(int(dut.current_state.value))
        done = int(dut.done_a.value if core == 0 else dut.done_b.value)
        shared = int(dut.shared_a.value if core == 0 else dut.shared_b.value)

        if done:
            # a cache drops its request once it sees done
            if core == 0:
                dut.request_a.value = 0
            else:
                dut.request_b.value = 0
            return trace, mem_ops, shared

        if not busy and mem_req:
            busy, countdown = True, LATENCY - 1
            mem_ops.append({"we": mem_we, "addr": mem_addr, "wdata": mem_wdata})
        elif busy and countdown > 0:
            countdown -= 1
        elif busy:
            busy = False

    raise AssertionError(f"core {core} never saw done; trace = "
                         f"{[NAMES[s] for s in trace]}")


def path(trace):
    """Collapse a cycle-by-cycle trace into the sequence of states visited."""
    out = []
    for s in trace:
        if not out or out[-1] != s:
            out.append(s)
    return [NAMES[s] for s in out]


@cocotb.test()
async def test_buswb_skips_snoop(dut):
    """A writeback goes straight to memory -- nobody else can hold the line."""
    await setup(dut)
    drive_request(dut, 0, BUS_WB, 0x3000, 0xABCD)
    trace, ops, _ = await run(dut, 0)

    assert "SNOOP" not in path(trace), f"BusWB must not snoop: {path(trace)}"
    assert len(ops) == 1, f"expected 1 memory access, got {len(ops)}"
    assert ops[0]["we"] == 1, "BusWB must be a write"
    dut._log.info(f"BusWB path: {path(trace)}")


@cocotb.test()
async def test_busupgr_never_touches_memory(dut):
    """An upgrade only needs to invalidate others -- no data moves.

    This is the one that catches a `done` driven only from ACCESS: BusUpgr
    never reaches ACCESS, so the transaction would complete never."""
    await setup(dut)
    drive_request(dut, 0, BUS_UPGRADE, 0x3000)
    drive_snoop(dut, 1, hit=1, m=0)
    trace, ops, _ = await run(dut, 0)

    assert len(ops) == 0, f"BusUpgr must not access memory, saw {len(ops)}"
    assert "SNOOP" in path(trace), "BusUpgr must still snoop"
    dut._log.info(f"BusUpgr path: {path(trace)}")


@cocotb.test()
async def test_read_miss_nobody_sharing(dut):
    """No other cache holds it -> shared must be low, so the fill lands in E.

    Fails if the self-mask is wrong: the requester would see its own
    snoop_hit and E would be unreachable forever."""
    await setup(dut)
    drive_request(dut, 0, BUS_RD, 0x3000)
    drive_snoop(dut, 1, hit=0)
    trace, ops, shared = await run(dut, 0)

    assert shared == 0, "shared must be low when no other cache holds the line"
    assert len(ops) == 1 and ops[0]["we"] == 0, "expected one memory read"
    assert "FLUSH" not in path(trace), "nothing dirty, must not flush"
    dut._log.info(f"clean read miss path: {path(trace)}, shared={shared}")


@cocotb.test()
async def test_read_miss_other_holds_shared(dut):
    """Another cache has a clean copy -> shared high, still no flush."""
    await setup(dut)
    drive_request(dut, 0, BUS_RD, 0x3000)
    drive_snoop(dut, 1, hit=1, m=0)
    trace, ops, shared = await run(dut, 0)

    assert shared == 1, "shared must be high when another cache holds the line"
    assert "FLUSH" not in path(trace), "clean sharer, must not flush"
    assert len(ops) == 1, f"expected one memory access, got {len(ops)}"
    dut._log.info(f"shared read miss path: {path(trace)}, shared={shared}")


@cocotb.test()
async def test_read_miss_other_holds_modified(dut):
    """The dirty case: the owner's line is written back before the fill.

    Two memory accesses in order -- a write carrying the victim's data, then
    a read. Checks the FLUSH/ACCESS data sources are not swapped."""
    await setup(dut)
    victim = 0xDEAD_BEEF_DEAD_BEEF_DEAD_BEEF_DEAD_BEEF
    drive_request(dut, 0, BUS_RD, 0x3000)
    drive_snoop(dut, 1, hit=1, m=1, wdata=victim)
    trace, ops, shared = await run(dut, 0)

    assert "FLUSH" in path(trace), f"dirty sharer must flush: {path(trace)}"
    assert len(ops) == 2, f"expected writeback then fill, got {len(ops)}"
    assert ops[0]["we"] == 1, "first access must be the writeback"
    assert ops[0]["wdata"] == victim, (
        f"writeback must carry the victim's line, not the requester's: "
        f"got {ops[0]['wdata']:#034x}")
    assert ops[1]["we"] == 0, "second access must be the fill read"
    assert shared == 1, "a dirty sharer still counts as shared"
    dut._log.info(f"dirty read miss path: {path(trace)}, ops={len(ops)}")


@cocotb.test()
async def test_arbitration_core0_wins(dut):
    """Both request in the same cycle. Core 0 is served first, core 1 is not
    dropped -- it wins the next arbitration round."""
    await setup(dut)
    drive_request(dut, 0, BUS_RD, 0x3000)
    drive_request(dut, 1, BUS_RD, 0x4000)
    drive_snoop(dut, 0, hit=0)
    drive_snoop(dut, 1, hit=0)

    trace, ops, _ = await run(dut, 0)
    assert ops[0]["addr"] >> 4 == 0x3000 >> 4, "core 0 should win the tie"

    trace1, ops1, _ = await run(dut, 1)
    assert ops1[0]["addr"] >> 4 == 0x4000 >> 4, "core 1 must still be served"
    dut._log.info("arbitration: core 0 then core 1, neither lost")
