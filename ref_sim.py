#!/usr/bin/env python3
"""Independent LC-3b reference interpreter.

Written from the LC-3b ISA definition, NOT from the RTL, so that goldens
produced here are an independent check rather than a restatement of the DUT.
Reads the assembler's @word-index hex format, runs to HALT, prints the
golden.json fragment.
"""
import json
import pathlib
import subprocess
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent


# sign-extend a bits-wide two's complement field to a Python int
def sext(val, bits):
    if val & (1 << (bits - 1)):
        return val - (1 << bits)
    return val


# wrap to 16 bits, since the hardware silently truncates
def to16(v):
    return v & 0xFFFF


# a whole LC-3b in one object: 8 registers, PC, condition codes and a flat
# byte memory. no cache and no timing, because this model answers "what should
# the final state be", not "how many cycles did it take".
class Machine:
    def __init__(self, words, start_pc=0x3000):
        # byte-addressable memory, little endian
        self.mem = {}
        for widx, val in words.items():
            self.mem[widx * 2] = val & 0xFF
            self.mem[widx * 2 + 1] = (val >> 8) & 0xFF
        self.reg = [0] * 8
        self.pc = start_pc
        self.cc = "Z"
        self.halted = False

    # byte access. memory is little endian, so the low byte sits at the lower address
    def rb(self, a):
        return self.mem.get(a & 0xFFFF, 0)

    def wb(self, a, v):
        self.mem[a & 0xFFFF] = v & 0xFF

    # word access, always to an even address
    def rw(self, a):
        a &= 0xFFFE
        return self.rb(a) | (self.rb(a + 1) << 8)

    def ww(self, a, v):
        a &= 0xFFFE
        self.wb(a, v & 0xFF)
        self.wb(a + 1, (v >> 8) & 0xFF)

    # N/Z/P are set from the value written to a destination register,
    # interpreted as a signed 16-bit integer
    def setcc(self, v):
        v = to16(v)
        if v == 0:
            self.cc = "Z"
        elif v & 0x8000:
            self.cc = "N"
        else:
            self.cc = "P"

    # execute one instruction: fetch at PC, increment past it, then decode on
    # the top four bits and act. mirrors the ISA description, not the RTL.
    def step(self):
        ir = self.rw(self.pc)
        op = (ir >> 12) & 0xF
        dr = (ir >> 9) & 0x7
        sr1 = (ir >> 6) & 0x7
        sr2 = ir & 0x7
        npc = to16(self.pc + 2)

        if ir == 0xF025:
            self.halted = True
            return

        if op == 0x1 or op == 0x5 or op == 0x9:  # ADD / AND / XOR-NOT
            if (ir >> 5) & 1:
                b = sext(ir & 0x1F, 5)
            else:
                b = self.reg[sr2]
            a = self.reg[sr1]
            if op == 0x1:
                r = a + b
            elif op == 0x5:
                r = a & b
            else:
                r = a ^ b
            self.reg[dr] = to16(r)
            self.setcc(r)

        elif op == 0x0:  # BR
            n, z, p = (ir >> 11) & 1, (ir >> 10) & 1, (ir >> 9) & 1
            take = (n and self.cc == "N") or (z and self.cc == "Z") or (p and self.cc == "P")
            if take:
                npc = to16(npc + (sext(ir & 0x1FF, 9) << 1))

        elif op == 0x2:  # LDB
            addr = to16(self.reg[sr1] + sext(ir & 0x3F, 6))
            v = to16(sext(self.rb(addr), 8))
            self.reg[dr] = v
            self.setcc(v)

        elif op == 0x6:  # LDW
            addr = to16(self.reg[sr1] + (sext(ir & 0x3F, 6) << 1))
            v = self.rw(addr)
            self.reg[dr] = v
            self.setcc(v)

        elif op == 0x3:  # STB
            addr = to16(self.reg[sr1] + sext(ir & 0x3F, 6))
            self.wb(addr, self.reg[dr] & 0xFF)

        elif op == 0x7:  # STW
            addr = to16(self.reg[sr1] + (sext(ir & 0x3F, 6) << 1))
            self.ww(addr, self.reg[dr])

        elif op == 0x4:  # JSR / JSRR
            temp = npc
            if (ir >> 11) & 1:
                npc = to16(npc + (sext(ir & 0x7FF, 11) << 1))
            else:
                npc = self.reg[sr1]
            self.reg[7] = temp

        elif op == 0xC:  # JMP / RET
            npc = self.reg[sr1]

        elif op == 0xD:  # SHF
            amt = ir & 0xF
            a = self.reg[sr1]
            mode = (ir >> 4) & 0x3
            if mode == 0:
                r = to16(a << amt)
            elif mode == 1:
                r = a >> amt
            else:
                r = to16(sext(a, 16) >> amt)
            self.reg[dr] = to16(r)
            self.setcc(r)

        elif op == 0xE:  # LEA  (does NOT set CC in LC-3b)
            self.reg[dr] = to16(npc + (sext(ir & 0x1FF, 9) << 1))

        else:
            raise RuntimeError(f"unimplemented opcode {op:X} at {self.pc:04X} ir={ir:04X}")

        self.pc = npc

    # run to HALT, with a ceiling so a runaway program fails instead of hanging
    def run(self, limit=500):
        n = 0
        while not self.halted and n < limit:
            self.step()
            n += 1
        if not self.halted:
            raise RuntimeError("never halted")
        return n


# read the assembler's output: @<word index> sets the load address, every
# other token is one 16-bit word. returns the image and the entry PC.
def parse_hex(path):
    """Returns the word image plus the entry point.

    The first @ directive is the program's first .ORIG, which is where
    execution starts. Programs written for a second core originate somewhere
    other than x3000, so the reset vector cannot be assumed."""
    words, idx, first = {}, 0, None
    for tok in path.read_text().split():
        if tok.startswith("@"):
            idx = int(tok[1:], 16)
            if first is None:
                first = idx
        else:
            words[idx] = int(tok, 16)
            idx += 1
    return words, (first * 2 if first is not None else 0x3000)


def find_program(name):
    """Locate <name>.asm under programs/.

    Programs live in one of two places: test_inventory/ holds the suite that
    ships with the project, user_tests/ is where you put your own. Both are
    searched so a program registered in golden.json works from either.
    """
    for sub in ("test_inventory", "user_tests"):
        p = ROOT / "programs" / sub / f"{name}.asm"
        if p.exists():
            return p
    raise FileNotFoundError(
        f"{name}.asm not found in programs/test_inventory or programs/user_tests"
    )

def assemble(name):
    asm = find_program(name)
    subprocess.run(["python3", str(ROOT / "assembler.py"), str(asm)],
                   check=True, cwd=str(ROOT), capture_output=True)
    out = ROOT / "sim" / f"{name}.hex"
    out.parent.mkdir(exist_ok=True)
    shutil.copy(ROOT / "output.hex", out)
    return out


def main():
    names = sys.argv[1:]
    result = {}
    for name in names:
        hexf = assemble(name)
        words, start_pc = parse_hex(hexf)
        m = Machine(words, start_pc)
        cycles = m.run()
        # report every word that differs from the initial image
        init = Machine(words, start_pc)
        changed = {}
        for widx in sorted(words):
            addr = widx * 2
            if m.rw(addr) != init.rw(addr):
                changed[f"0x{addr:04X}"] = f"0x{m.rw(addr):04X}"
        result[name] = {
            "desc": "",
            "registers": [f"0x{r:04X}" for r in m.reg],
            "cc": m.cc,
            "pc": f"0x{m.pc:04X}",
            "memory": changed,
            "_cycles": cycles,
        }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
