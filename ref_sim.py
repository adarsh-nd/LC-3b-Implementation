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


def sext(val, bits):
    if val & (1 << (bits - 1)):
        return val - (1 << bits)
    return val


def to16(v):
    return v & 0xFFFF


class Machine:
    def __init__(self, words):
        # byte-addressable memory, little endian
        self.mem = {}
        for widx, val in words.items():
            self.mem[widx * 2] = val & 0xFF
            self.mem[widx * 2 + 1] = (val >> 8) & 0xFF
        self.reg = [0] * 8
        self.pc = 0x3000
        self.cc = "Z"
        self.halted = False

    def rb(self, a):
        return self.mem.get(a & 0xFFFF, 0)

    def wb(self, a, v):
        self.mem[a & 0xFFFF] = v & 0xFF

    def rw(self, a):
        a &= 0xFFFE
        return self.rb(a) | (self.rb(a + 1) << 8)

    def ww(self, a, v):
        a &= 0xFFFE
        self.wb(a, v & 0xFF)
        self.wb(a + 1, (v >> 8) & 0xFF)

    def setcc(self, v):
        v = to16(v)
        if v == 0:
            self.cc = "Z"
        elif v & 0x8000:
            self.cc = "N"
        else:
            self.cc = "P"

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

    def run(self, limit=500):
        n = 0
        while not self.halted and n < limit:
            self.step()
            n += 1
        if not self.halted:
            raise RuntimeError("never halted")
        return n


def parse_hex(path):
    words, idx = {}, 0
    for tok in path.read_text().split():
        if tok.startswith("@"):
            idx = int(tok[1:], 16)
        else:
            words[idx] = int(tok, 16)
            idx += 1
    return words


def assemble(name):
    asm = ROOT / "test_cases" / f"{name}.asm"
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
        words = parse_hex(hexf)
        m = Machine(words)
        cycles = m.run()
        # report every word that differs from the initial image
        init = Machine(words)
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
