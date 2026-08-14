import json
import pathlib
import subprocess
import shutil

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge

ROOT = pathlib.Path(__file__).resolve().parent.parent
GOLDEN = json.loads((ROOT / "golden.json").read_text())

CC_BITS = {"N": 0b100, "Z": 0b010, "P": 0b001}
MAX_CYCLES = 5000


# ---- DUT signal paths -------------------------------------------------------
# Main memory lives outside the CPU, so the toplevel is tb_top: cpu + memory.
# Everything that reaches into the design goes through these so a future
# hierarchy change touches one place.
def cpu(dut):
    return dut.cpu


def memory(dut):
    return dut.mem.MEMORY


def cache(dut):
    return dut.cpu.c1
# -----------------------------------------------------------------------------

# Cache geometry, mirrored from rtl/cache.sv. Kept here rather than hard-coded
# inline so a geometry change is a one-line edit on this side too.
WAYS = 2
SETS = 4
LINE_BYTES = 16

# ---- adjust this if your assembler's CLI differs ----------------------------
def assemble(name):
    """assembler.py takes only the input path and always writes ./output.hex,
    so run it from the project root and copy the result to sim/<name>.hex."""
    asm = ROOT / "test_cases" / f"{name}.asm"
    out_dir = ROOT / "sim"
    out_dir.mkdir(exist_ok=True)
    hexf = out_dir / f"{name}.hex"
    subprocess.run(
        ["python3", str(ROOT / "assembler.py"), str(asm)],
        check=True,
        cwd=str(ROOT),
        capture_output=True,
    )
    shutil.copy(ROOT / "output.hex", hexf)
    return hexf
# -----------------------------------------------------------------------------


def parse_hex(path):
    """Parse @word_index / 4-digit-word format into {word_index: value}."""
    words = {}
    idx = 0
    for tok in path.read_text().split():
        if tok.startswith("@"):
            idx = int(tok[1:], 16)
        else:
            words[idx] = int(tok, 16)
            idx += 1
    return words


def load_memory(dut, words):
    mem = memory(dut)
    for widx, val in words.items():
        mem[widx][0].value = val & 0xFF
        mem[widx][1].value = (val >> 8) & 0xFF


def read_word(dut, byte_addr):
    """Current value of the word at byte_addr, wherever it actually lives.

    The D-cache is write-back, so a store that has not been evicted yet is held
    in a dirty cache line and main memory still holds the old value. Checking
    only MEMORY would report stale data for every store a program makes.

    A clean cached line matches memory anyway, so there is no need to test the
    dirty bit -- if the line is present, it is authoritative either way.
    """
    c = cache(dut)
    set_idx = (byte_addr // LINE_BYTES) % SETS
    tag = byte_addr // (LINE_BYTES * SETS)
    word_sel = (byte_addr >> 1) % (LINE_BYTES // 2)

    for way in range(WAYS):
        if int(c.valid[way][set_idx].value) and int(c.tag[way][set_idx].value) == tag:
            line = int(c.data[way][set_idx].value)
            return (line >> (word_sel * 16)) & 0xFFFF

    mem = memory(dut)
    widx = byte_addr >> 1
    lo = int(mem[widx][0].value)
    hi = int(mem[widx][1].value)
    return (hi << 8) | lo


def cache_stats(dut):
    """(hits, misses) for the run so far.

    The cache counts every completed access and every fill. Because a miss is
    replayed after its line lands, that replay also registers as a completed
    access -- so completed includes one entry per miss, and true hits are the
    difference.
    """
    c = cache(dut)
    misses = int(c.miss_count.value)
    completed = int(c.completed_count.value)
    return completed - misses, misses


async def run_program(dut, name):
    exp = GOLDEN[name]

    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())

    dut.reset.value = 1
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)

    load_memory(dut, parse_hex(assemble(name)))

    dut.reset.value = 0

    cycles = 0
    while cycles < MAX_CYCLES:
        await RisingEdge(dut.clk)
        cycles += 1
        if int(cpu(dut).halted.value) == 1:
            break
    else:
        raise AssertionError(f"{name}: never halted after {MAX_CYCLES} cycles")

    failures = []

    for i, want_s in enumerate(exp["registers"]):
        want = int(want_s, 16)
        got = int(cpu(dut).r1.registers[i].value)
        if got != want:
            failures.append(f"R{i}: expected 0x{want:04X}, got 0x{got:04X}")

    want_pc = int(exp["pc"], 16)
    got_pc = int(cpu(dut).PC.value)
    if got_pc != want_pc:
        failures.append(f"PC: expected 0x{want_pc:04X}, got 0x{got_pc:04X}")

    want_cc = CC_BITS[exp["cc"]]
    got_cc = int(cpu(dut).CC.value)
    if got_cc != want_cc:
        inv = {v: k for k, v in CC_BITS.items()}
        failures.append(
            f"CC: expected {exp['cc']} (0b{want_cc:03b}), "
            f"got {inv.get(got_cc, '?')} (0b{got_cc:03b})"
        )

    for addr_s, want_s in exp.get("memory", {}).items():
        addr = int(addr_s, 16)
        want = int(want_s, 16)
        got = read_word(dut, addr)
        if got != want:
            failures.append(f"MEM[0x{addr:04X}]: expected 0x{want:04X}, got 0x{got:04X}")

    hits, misses = cache_stats(dut)

    # Optional: cache behaviour. Architectural state alone cannot tell a
    # correct replacement policy from a wrong one -- both return the same
    # values, one just misses more. The counters are what make LRU testable.
    want_cache = exp.get("cache")
    if want_cache is not None:
        if hits != want_cache["hits"] or misses != want_cache["misses"]:
            failures.append(
                f"cache: expected {want_cache['hits']} hits / "
                f"{want_cache['misses']} misses, got {hits} / {misses}"
            )

    if failures:
        raise AssertionError(
            f"\n{name} ({exp['desc']}) — halted after {cycles} cycles\n  "
            + "\n  ".join(failures)
        )

    total = hits + misses
    rate = f"{100 * hits / total:.0f}%" if total else "n/a"
    dut._log.info(
        f"{name}: PASS ({cycles} cycles, {hits} hits / {misses} misses, {rate})"
    )


def _make(name):
    async def _t(dut):
        await run_program(dut, name)

    _t.__name__ = f"test_{name}"
    _t.__qualname__ = f"test_{name}"
    return cocotb.test()(_t)


for _n in sorted(k for k in GOLDEN if not k.startswith("_")):
    globals()[f"test_{_n}"] = _make(_n)
