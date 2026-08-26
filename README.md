# LC-3b

A 16-bit LC-3b processor written in SystemVerilog and taken from RTL all the way
to a manufacturable chip layout on SkyWater 130 nm.

There are four builds:

- **Single core.** One CPU with its own write-back data cache.
- **Dual-core chip.** Two CPUs, each with a private cache, kept consistent by a
  MESI coherency protocol over a snooping bus.
- **Flat place-and-route.** That dual-core design laid out as one problem, all
  22,574 cells solved together.
- **Hierarchical rebuild.** The same chip again, with the CPU hardened once into
  a reusable block and instantiated twice, which is how real chips get built.

Every build closes timing at 36 ns and passes DRC, LVS and XOR with zero errors.
Verification is 36 tests: a golden-reference regression checked against a
separately written model of the instruction set, protocol assertions on the
coherency state machine, and standalone unit tests on the bus.

---

## The chip at a glance

| | single core | flat 2-core | core macro | hierarchical top |
|---|---:|---:|---:|---:|
| **Geometry** | | | | |
| die | 381 x 381 µm | 591 x 591 µm | 440 x 440 µm | 1080 x 620 µm |
| die area | 145,140 µm² | 349,518 µm² | 193,600 µm² | 669,600 µm² |
| core area | 132,787 µm² | 329,740 µm² | 178,416 µm² | 636,532 µm² |
| standard-cell area | 86,066 µm² | 213,273 µm² | 98,498 µm² | 26,420 µm² |
| utilization | 64.82% | 64.68% | 55.21% | 64.98% |
| **Cell counts** | | | | |
| standard cells | 9,364 | 22,574 | 11,380 | 6,056 + 2 macros |
| sequential (flip-flops) | 1,275 | 2,831 | 1,276 | 280 |
| combinational | 3,850 | 9,572 | 4,672 | 748 |
| clock buffers | 138 | 384 | 166 | 51 |
| clock inverters | 87 | 258 | 104 | 29 |
| fill / decap | 7,392 | 16,788 | 10,851 | 17,382 |
| well taps | 1,904 | 4,686 | 2,557 | 2,900 |
| antenna diodes | 43 | 387 | 244 | 1,472 |
| **Timing @ 36 ns (27.8 MHz)** | | | | |
| setup worst slack | +1.194 ns | +4.344 ns | +3.726 ns | +8.640 ns |
| setup TNS | 0 | 0 | 0 | 0 |
| hold worst slack | +0.119 ns | +0.111 ns | +0.124 ns | −0.057 ns¹ |
| hold TNS | 0 | 0 | 0 | −0.450 ns¹ |
| clock skew (setup) | +0.290 ns | +0.295 ns | +0.387 ns | +0.904 ns |
| clock skew (hold) | −0.287 ns | −0.295 ns | −0.400 ns | −0.744 ns |
| **Routing and power** | | | | |
| wirelength | 253,128 µm | 791,033 µm | 399,020 µm | 324,458 µm |
| power | 4.16 mW | 10.62 mW | 4.96 mW | 10.94 mW |
| **Signoff** | | | | |
| DRC errors | 0 | 0 | 0 | 0 |
| LVS errors | 0 | 0 | 0 | 0 |
| GDS-vs-DEF XOR | 0 | 0 | 0 | 0 |
| antenna violations | 8 | 45 | 26 | 46 |
| max-slew violations | 131 | 694 | 130 | 1,799 |
| max-cap violations | 8 | 36 | 9 | 95 |
| max-fanout violations | 90 | 163 | 76 | 220 |

¹ Fast-silicon corner only (`*_ff_n40C_1v95`). Typical and slow corners pass at
+0.12 to +0.68 ns. See [Known limitations](#known-limitations).

**Verification:** 30 tests in the main regression, 6 standalone bus unit tests.
All passing.

---

## What's in here

**A processor.** Single-cycle, 13 of the LC-3b's 14 opcodes, across 12
SystemVerilog modules. No pipeline. That was on purpose, so that memory-system
bugs are unambiguous when they show up.

**A memory system.** A 128-byte, two-way set-associative, write-back data cache
with LRU replacement, backed by a four-state controller that handles misses,
dirty writebacks, and permission upgrades. A cache miss is the only thing that
stalls the core.

**Cache coherency.** Two cores with private write-back caches can disagree about
memory. The design implements MESI, where every cached line is Invalid, Shared,
Exclusive or Modified, over a snooping bus with four transaction types. Every
cache watches every transaction it didn't issue and reacts accordingly.

**Verification that doesn't just agree with itself.** The expected answers come
from `ref_sim.py`, a separate LC-3b interpreter written from the specification
rather than from the hardware, so a misunderstanding baked into the design doesn't
also get baked into its tests. On top of that, the cache and bus expose hit, miss
and transaction counters. A cache with a broken replacement policy still returns
*correct answers*, so final state alone can't tell a good one from a bad one.

**Three physical implementations**, taken through synthesis, floorplanning,
placement, clock-tree synthesis, routing, and multi-corner signoff timing, then
checked for design-rule violations and matched against the schematic.

**A hierarchical rebuild** that meant making the RTL reusable, planning 479 pins
on the block boundary, designing a floorplan with reserved routing channels, and
closing timing across a macro boundary. It cut the top-level problem from 22,574
cells to 6,056 and doubled setup margin, at a 1.92x area cost. It also surfaced a
textbook hold-time failure caused by clock insertion delay frozen inside the
hardened block.

---

## How to read this document

This file is in two parts, and most readers only need one of them.

**[Part I](#part-i-using-it) is how to use the project.** Install the tools, run
the tests, write your own assembly program, build the chip, look at the layout.
Two tracks live here. *Simulation* takes minutes and needs three tools.
*Physical design* takes about half an hour per run, needs roughly 5 GB of disk,
and pulls in a much larger toolchain. If you only want to run programs on the
CPU, you can stop at the end of Part I.

**[Part II](#part-ii-how-it-was-built) is how it works and how it was built.**
Architecture, the cache, the coherency protocol, the verification strategy, all
three physical design phases, the development history, the complete bug record,
the known limitations, and every measured number.

Everything below is measured from this repository and from OpenLane's own
signoff metrics. Nothing is estimated.

---

## Contents

**Part I: Using it**

- [Prerequisites](#prerequisites)
- [Quick start](#quick-start)
- [Writing and running your own program](#writing-and-running-your-own-program)
- [How the pieces fit together](#how-the-pieces-fit-together)
- [Repository layout](#repository-layout)
- [Building the chip](#building-the-chip)
- [Looking at the layout](#looking-at-the-layout)
- [Troubleshooting](#troubleshooting)

**Part II: How it was built**

- [Architecture](#architecture)
- [The data cache](#the-data-cache)
- [Cache coherency](#cache-coherency)
- [Verification](#verification)
- [Physical design](#physical-design)
- [Development process](#development-process)
- [Known limitations](#known-limitations)
- [Measured data](#measured-data)
- [References and attribution](#references-and-attribution)

---

# Part I: Using it

---

## Prerequisites

### To run the tests

| tool | version used | what it does |
|---|---|---|
| [Verilator](https://verilator.org) | 5.048 | compiles the SystemVerilog into a fast simulator |
| Python | 3.12 | runs the assembler, the reference model, and the tests |
| [cocotb](https://cocotb.org) | 2.0.1 | drives the simulation from Python |
| GNU Make | 4.3 | ties it together |

Verilator is **not** included in this repository and must be installed
separately. Version matters: Verilator 4.x will reject this SystemVerilog, and
cocotb 1.x uses a different API that these tests do not target. Install the
Python side with:

```bash
pip install -r requirements.txt
```

### To build the chip

Only needed for the physical design track.

| tool | what it does |
|---|---|
| [Nix](https://nixos.org/download) | package manager that installs the whole EDA toolchain reproducibly |
| [OpenLane 2](https://github.com/efabless/openlane2) | the flow that drives synthesis through to final layout |
| sky130 PDK | SkyWater's manufacturing rules and standard cell library, installed via `volare` |
| KLayout | views the finished layout. Already inside the OpenLane environment, so usually no separate install |

Nix **flakes are not required**. Plain `nix-shell` works, and avoids the
"experimental Nix feature 'nix-command' is disabled" error.

---

## Quick start

```bash
git clone <your-repo-url> lc3b
cd lc3b
pip install -r requirements.txt
make
```

That compiles the design and runs the full regression. Success looks like this:

```
** tests                                      STATUS  SIM TIME (ns)  REAL TIME (s) **
** verification.test_golden.test_test30         PASS         120.00           0.01 **
** verification.test_golden.test_test41         PASS         710.00           0.01 **
** verification.test_multicore.test_row6_shared_write_upgrades
                                                PASS         880.00           0.02 **
** TESTS=30 PASS=30 FAIL=0 SKIP=0                         11610.03           0.46 **
```

The last line is the one that matters. The bus protocol tests are a separate
run, because they exercise one module on its own rather than the whole chip:

```bash
make TOPLEVEL=coherence_bus MODULE=verification.test_bus
```

That should report `TESTS=6 PASS=6`.

Clean up build artefacts with `make clean`.

---

## Writing and running your own program

This is the main workflow. Everything the CPU executes lives under `programs/`,
which is split in two: `test_inventory/` holds the programs that ship with the
project, and `user_tests/` is where yours go. Both are searched by name, so it
doesn't matter which one a program sits in once it's registered.

### 1. Write the assembly

Create a `.asm` file in `programs/user_tests/`. The syntax:

| | |
|---|---|
| `.ORIG x3000` | where the program loads in memory. First line |
| `.END` | end of file. Last line |
| `; text` | comment, runs to end of line |
| `#42` | a decimal number |
| `x1F` | a hexadecimal number |
| `LABEL` | written at the start of a line to name that address, max 12 characters |
| `HALT` | stops the machine |

`HALT` is not optional. Without a reachable `HALT` the CPU runs until the
harness gives up at 5,000 cycles, and you get a timeout rather than a useful
answer.

A complete example, `programs/test_inventory/test30.asm`:

```asm
; test30 - ALU reg-reg and reg-imm ops, sign extension, wraparound, CC
.ORIG x3000
AND R0, R0, #0        ; R0 = 0x0000  CC=Z
ADD R1, R0, #15       ; R1 = 0x000F  CC=P   (max positive imm5)
ADD R2, R0, #-16      ; R2 = 0xFFF0  CC=N   (min negative imm5)
ADD R3, R1, R2        ; R3 = 0xFFFF  CC=N   (reg-reg, crosses zero)
NOT R6, R3            ; R6 = 0x0000  CC=Z
HALT
.END
```

### 2. Assemble it

```bash
python3 assembler.py programs/user_tests/myprogram.asm
```

Two things to know about the assembler:

- It takes exactly one argument, the input path. There is no output flag.
- It **always writes `./output.hex` into the current directory**, so run it
  from the repository root. The test harness does this and copies the result
  into `sim/` per program.

### 3. Get the expected answer

`ref_sim.py` is a second, independent LC-3b implementation, written from the
instruction set specification rather than from the hardware. Give it one or
more program names and it prints the expected final state as JSON:

```bash
python3 ref_sim.py myprogram
```

```json
{
  "myprogram": {
    "desc": "",
    "registers": ["0x0000", "0x000F", "0xFFF0", "..."],
    "cc": "Z",
    "pc": "0x3010",
    "memory": { "0x3100": "0x00FF" },
    "_cycles": 12
  }
}
```

The point of a separate implementation is that a misunderstanding baked into
the hardware does not also get baked into the thing checking it. If the two
disagree, one of them is wrong and neither gets the benefit of the doubt.

### 4. Register it as a test

Paste that JSON block into `golden.json`, and fill in `desc` with a sentence
about what the program is meant to prove.

### 5. Run it

```bash
make
```

The harness reads `golden.json` and creates one test per entry automatically, so
there's no test code to write. Adding a test is a data change.

### What gets checked

For every program: all eight registers, the program counter, the condition
code, and any memory addresses listed in the `memory` block.

Some programs also assert on **cache hit and miss counts**. This is deliberate.
A cache with a broken replacement policy still returns the *right answers*, it
just misses more often. Final state can't tell a good cache from a bad one, so
the counters are what make it testable.

### When something fails

A failure names the exact mismatch rather than just reporting red:

```
test30 (ALU reg-reg and reg-imm ops), halted after 12 cycles
  R3: expected 0xFFFF, got 0x0000
  CC: expected N (0b100), got Z (0b010)
```

---

## How the pieces fit together

```
  programs/*.asm
        |
        +-- assembler.py --> output.hex --> memory model --> RTL (Verilator)
        |                                                          |
        +-- ref_sim.py ----> golden.json -------- compare ---------+
                                                       |
                                                  pass / fail
```

| directory | role |
|---|---|
| `rtl/` | the hardware. The only thing that gets synthesized into a chip. |
| `tb/` | simulation-only scaffolding: the memory model and top-level wrapper. Never enters a synthesis file list. |
| `verification/` | the cocotb drivers. These *check* the CPU. |
| `programs/` | LC-3b assembly. These *run on* the CPU. |
| `pd/` | physical design configuration. |
| `viz/` | layout overlays for KLayout. |

The `rtl` / `tb` split is a rule, not an accident. `tb/main_memory.sv` models
64 KB of memory in behavioural code that would be meaningless to a chip
fabricator, so it's kept strictly out of every synthesis file list.

---

## Repository layout

```
rtl/                  synthesizable SystemVerilog. The design itself
  fetch.sv decode.sv register_file.sv addr_alu.sv alu.sv
  execute.sv mem_access.sv cache.sv cache_control.sv core.sv
  coherence_bus.sv multicore.sv

tb/                   simulation only. Never in a synthesis file list
  main_memory.sv      64 KB, parameterised latency, dual fetch ports
  tb_top.sv

verification/         cocotb drivers. The things that CHECK the CPU
  test_golden.py      golden-reference regression driver
  test_multicore.py   coherency and MESI state assertions
  test_bus.py         standalone bus protocol unit tests
  test_core.py        reset behaviour

programs/
  test_inventory/     the assembly programs that ship with the project
  user_tests/         put your own programs here
assembler.py          LC-3b assembler
ref_sim.py            independent ISA model, not derived from the RTL
golden.json           expected final state per test

config.json           OpenLane config, flat two-core
pd/
  core/               core-as-macro hardening (config + pin_order.cfg)
  top/                hierarchical top level (config with MACROS block)
  macros/core/        hardened views: GDS, LEF, netlist, SPEF, LIB

viz/                  KLayout module-map overlays and the script that builds them
```

---

## Building the chip

Optional, and heavier. All commands run inside the Nix shell, so enter it once
and stay there:

```bash
cd ~/openlane2 && nix-shell
```

### Flat build

Both cores placed and routed as a single problem. One command:

```bash
cd ~/lc3b && openlane config.json
```

### Hierarchical build

The CPU is hardened into a reusable block first, then two copies are assembled.
**These steps must run in order.** `pd/macros/` is not tracked in git, so a
fresh clone doesn't have it, and going straight to the top level will fail on
missing files.

```bash
# 1. harden the core on its own
cd ~/lc3b/pd/core && openlane config.json

# 2. copy its outputs where the top level expects them
cd ~/lc3b/pd
R=$(ls -dt core/runs/*/ | head -1)
mkdir -p macros/core
cp $R/final/gds/core.gds   macros/core/
cp $R/final/lef/core.lef   macros/core/
cp $R/final/nl/core.nl.v   macros/core/
cp $R/final/pnl/core.pnl.v macros/core/
cp -r $R/final/spef macros/core/
cp -r $R/final/lib  macros/core/

# 3. assemble the top level
cd ~/lc3b/pd/top && openlane config.json
```

### Reading the results

Each run writes to `runs/RUN_<timestamp>/`. The numbers that matter are in
`final/metrics.json`:

| metric | meaning | want |
|---|---|---|
| `timing__setup__ws` | worst setup slack | positive |
| `timing__hold__ws` | worst hold slack | positive |
| `magic__drc_error__count` | design rule violations | 0 |
| `design__lvs_error__count` | layout-vs-schematic mismatches | 0 |

A run that ends without an `error.log` and produces a `final/` directory
completed successfully, but check the metrics anyway. The flow's own pass/fail
gate only looks at typical process corners while signoff analyses all nine, so a
violation at a fast or slow corner won't stop the run.

---

## Looking at the layout

```bash
klayout -l viz/module_map_hier.lyp pd/top/runs/RUN_*/final/gds/multicore.gds
```

Two controls do most of the work:

- The **Cells panel** shows the design hierarchy. In the hierarchical build,
  `core` appears as a child of `multicore`, instantiated twice.
- Setting **Levels** to `0 .. 0` collapses each core into a solid block. That's
  the recognizable die-photo view: two CPUs with the coherence bus between and
  below them.

### The module map

The flat build has no hierarchy to browse. Synthesis dissolves module
boundaries, so `multicore.gds` holds 39,362 loose standard cells named
`_21976_` and nothing that says which of them are cache. `viz/module_map.py`
reconstructs that and writes a colour-coded overlay:

```bash
python3 viz/module_map.py runs/RUN_2026-08-20_15-59-17           # flat
python3 viz/module_map.py pd/top/runs/RUN_2026-08-21_12-22-54 --hier
```

It prints an area breakdown and finishes by cross-checking its own totals
against OpenLane's `metrics.json`. If those disagree the picture is wrong, and
it says so rather than drawing it anyway.

| layer | region | | layer | region |
|---|---|---|---|---|
| 200/0 | Core A D-cache | | 205/0 | Fill and decap |
| 201/0 | Core B D-cache | | 206/0 | Well taps |
| 202/0 | Core A datapath | | 207/0 | Antenna diodes |
| 203/0 | Core B datapath | | 209/0 | Unattributed |
| 204/0 | Coherence bus | | | |

Layers 205 and up load hidden, since a third of the die is fill. Tick them on
to see how much of a chip is overhead rather than logic.

**How cells are attributed.** The cells lose their module names during
flattening, but the *nets* keep full paths: `c_a.c1.data[0][0]` survives into
the DEF, which directly names 7,819 of the 17,501 logic cells. The rest are
resolved by propagating ownership across the netlist, ignoring any net with
more than 24 connections so the clock tree can't spread one label across the
whole die. It converges in five rounds.

These overlays are an **annotation layer**, not fabricated geometry: the boxes
mark where cells sit, they aren't the cells themselves. To view one on top of
the real layout, open `multicore.gds` first, then open the overlay with **Add
to current view** rather than Replace, and load the `.lyp`. The boxes are
opaque, so use `View > Transparency` to blend them over the geometry
underneath. `viz/module_map_hier.gds` also opens on its own, so the floorplan
is visible without running the flow first.

---

## Troubleshooting

| symptom | cause |
|---|---|
| `verilator: command not found` | Verilator not installed, or not on `PATH` |
| cocotb import errors or missing attributes | wrong cocotb major version. This targets 2.x |
| `output.hex` not found | the assembler was run from somewhere other than the repository root |
| a test times out at 5,000 cycles | the program has no reachable `HALT` |
| `experimental Nix feature 'nix-command' is disabled` | use `nix-shell`, not `nix develop` |
| OpenLane cannot find the macro views | the core hardening step hasn't been run. See the hierarchical build above |
| KLayout not found outside the Nix shell | it lives in the Nix store. Enter the shell, or install KLayout from your distribution |

---

# Part II: How it was built

---

## Architecture

### The ISA

LC-3b is a 16-bit, byte-addressable teaching ISA designed by **Yale N. Patt**
and **Sanjay J. Patel**, specified in *Introduction to Computing Systems: From
Bits and Gates to C and Beyond*, 2nd edition, McGraw-Hill, 2004. It has 8
general-purpose registers, three condition codes (N/Z/P), and a compact
instruction set covering ALU ops, shifts, loads and stores at word and byte
granularity, conditional branches, and three flavours of jump-and-link.

This project implements that ISA, it doesn't define it. 13 of the 14 defined
opcodes are present. `RTI` is out of scope, and with it interrupt processing, the
PSR, privilege modes and memory-mapped I/O, and `TRAP` is only exercised through
`x25` (`HALT`). The reference microarchitecture in Appendix C of the same text is
a microprogrammed design with 31 states and a control store. The implementation
here is single-cycle and shares none of that structure. See
[References and attribution](#references-and-attribution) for the full list of
deviations.

Byte addressability matters more than it looks. Word accesses are word-aligned,
so instruction fetch and `LDW`/`STW` use `addr[15:1]`, while `LDB`/`STB` select a
byte lane with `addr[0]`. That single bit is responsible for a large share of the
design's edge cases, and several tests exist just to pin it down.

### Microarchitecture

Single-cycle. One instruction is fetched, decoded, executed and retired per
clock, with no pipeline and so no hazards, forwarding or branch prediction to get
wrong. That was a scope decision. The interesting engineering here is the memory
system and the physical implementation, and a single-cycle core keeps the control
logic small enough that cache and coherency bugs are unambiguous when they show
up.

The one thing that breaks the single-cycle property is a cache miss, which
asserts `stall` and freezes architectural state until the fill completes.

### Module breakdown

| module | responsibility |
|---|---|
| `fetch.sv` | PC → instruction memory address, instruction in |
| `decode.sv` | opcode → control signals, immediate extraction and sign extension |
| `register_file.sv` | 8 x 16-bit registers, two read ports, one write port |
| `addr_alu.sv` | effective address: base + scaled offset |
| `alu.sv` | ADD / AND / XOR / passthrough |
| `execute.sv` | shifts, result muxing, condition code generation |
| `mem_access.sv` | byte-lane steering, load sign extension |
| `cache.sv` | 2-way set-associative write-back D-cache with MESI state |
| `cache_control.sv` | 4-state miss/writeback/upgrade FSM |
| `core.sv` | assembles one CPU; owns PC, CC, and stall gating |
| `coherence_bus.sv` | snooping bus, arbitration, transaction sequencing |
| `multicore.sv` | two cores + one bus |

`tb/main_memory.sv` models 64 KB of memory with a parameterised access latency,
and is simulation-only. It's deliberately excluded from every synthesis file
list.

---

## The data cache

```
128 bytes total
  2 ways x 4 sets x 16-byte lines

address decomposition (16-bit):
  [15:6]  tag        10 bits
  [5:4]   set index   2 bits
  [3:1]   word select 3 bits   (8 words per line)
  [0]     byte select 1 bit
```

- **Write-back, write-allocate.** A store to a missing line fetches the line
  first, then merges the store into it. Dirty lines are written back only on
  eviction.
- **LRU replacement**, one bit per set, which is exactly enough for two ways.
- **State per line** is the MESI state (2 bits), which covers the usual valid and
  dirty bits too: `I` means invalid, `M` means dirty.

Storage arrays:

```systemverilog
logic [127:0] data  [0:1][0:3];   // 2 ways x 4 sets x 128 bits
logic   [9:0] tag   [0:1][0:3];
logic   [1:0] state [0:1][0:3];
logic   [3:0] lru;                // one bit per set
```

### Cache controller

A four-state FSM: `IDLE`, `WB`, `ALLOCATE`, `UPGRADE`.

| state | purpose |
|---|---|
| `IDLE` | serve hits combinationally; decide what a miss needs |
| `WB` | write a dirty victim back to memory before reusing its way |
| `ALLOCATE` | fetch the requested line, install it in the correct MESI state |
| `UPGRADE` | write hit on a `S` line: acquire exclusivity without refetching data |

`UPGRADE` is the state that makes coherency efficient. A write to a line already
present in shared state needs permission, not data, so the controller issues a
`BusUpgr` and, once it completes, performs the write with no memory traffic at
all.

The key predicate is `hit_writable = hit_any & state[hit_way][index][1]`. Bit 1
of the state encoding is set for exactly `E` and `M`, which is the encoding's
whole point: **`state[1]` means "writable without a bus transaction."**

---

## Cache coherency

Two cores with private write-back caches can disagree about memory. MESI is the
protocol that stops them.

### States

| state | encoding | meaning |
|---|---|---|
| `I` Invalid | `2'b00` | not present |
| `S` Shared | `2'b01` | present, clean, other caches may also hold it |
| `E` Exclusive | `2'b10` | present, clean, **only** this cache holds it |
| `M` Modified | `2'b11` | present, dirty, only this cache holds it |

`E` is what makes the protocol worth implementing. A core that reads a line
nobody else has gets it in `E`, and a later write to that line is free: no bus
transaction, silent promotion to `M`. Without `E`, every first write costs a bus
round trip.

### Bus transactions

| transaction | encoding | issued when |
|---|---|---|
| `BusRd` | `2'b00` | read miss: fetch line, shareable |
| `BusRdX` | `2'b01` | write miss: fetch line with exclusive intent |
| `BusUpgr` | `2'b10` | write hit on `S`: permission only, no data |
| `BusWB` | `2'b11` | dirty eviction: write line back to memory |

### The snoop path

Every cache watches every transaction it did not issue. On a snoop hit it
reports two signals back to the bus:

- `snoop_hit`: this cache holds the line
- `snoop_m`: it holds it in `M`, so its copy is the only correct one

The bus aggregates `snoop_hit` into a `shared` signal returned to the
requester, which is how a filling core decides between `E` and `S`. It uses
`snoop_m` to decide whether the data must come from the other cache rather than
from memory.

The snooping cache then transitions: to `S` on a `BusRd` (someone else wants to
read it too), or to `I` on anything with write intent.

### The coherence bus

`coherence_bus.sv` is a four-state FSM (`IDLE`, `SNOOP`, `FLUSH`, `ACCESS`) with
fixed-priority arbitration between the two cores. It latches the winning
request, broadcasts the snoop, collects responses, sources data from a
modified cache if one exists and from memory otherwise, and returns `done`
with the `shared` verdict.

It also maintains four counters, one per transaction type, which exist purely
so the tests can assert on protocol behaviour rather than only on final values.
That distinction matters: architectural state alone cannot tell a correct
protocol from a wasteful one, because both produce the same answers.

---

## Verification

### Strategy

Three independent layers, because a test suite written from the same mental
model as the design will share that design's blind spots.

**1. An independent ISA model.** `ref_sim.py` is a separate LC-3b interpreter
written from the specification, not from the RTL. It executes the same
assembled programs and produces the expected register file, PC, condition code
and memory contents. When the RTL and the model disagree, at least one of them is
wrong, and neither one gets assumed correct.

**2. A golden regression.** `golden.json` holds expected final state for every
test program. `verification/test_golden.py` assembles each program, loads it into the
memory model, runs to `halted`, and compares.

**3. Behavioural assertions.** Final state can't distinguish a correct LRU policy
from a broken one, since both return the same values and one just misses more. So
the cache exposes hit and miss counters, the bus exposes transaction counters,
and tests assert on those directly.

### Reading memory correctly

`read_word()` in the test harness checks the cache before main memory. That isn't
a convenience. With a write-back cache, a store that hasn't been evicted yet
lives only in a dirty cache line, and main memory still holds the stale value. A
harness that only inspected `MEMORY` would report failures for every store the
program made.

### Mutation testing

The suite was validated by deliberately breaking the design and confirming that
tests failed. That is how the eviction tests came to exist: earlier versions of
the suite passed against a cache with a broken writeback address, because no test
had ever evicted a dirty line and read it back.

Every defect found during development, what it would have cost, and which check
caught it are recorded in [BUGS.md](BUGS.md).

---

## Physical design

### Toolchain

| stage | tool |
|---|---|
| simulation | Verilator + cocotb |
| synthesis | Yosys |
| floorplan, place, CTS, route | OpenROAD, via OpenLane 2 |
| timing signoff | OpenSTA (9 corners) |
| DRC and device extraction | Magic |
| LVS | Netgen |
| layout viewing | KLayout |
| PDK | SkyWater sky130A |

Target clock: **36 ns (27.8 MHz)**, closed at every stage.

### Phase 1: single core

The first tapeout-quality result. 381 x 381 µm, 9,364 cells, +1.194 ns setup
slack with zero TNS, hold met, DRC and LVS clean.

One note on expectations. Synthesis-level timing suggested a much higher
achievable frequency than place-and-route actually delivered, because buffering
gains predicted before layout were largely cancelled out by real wire parasitics.
That gap between pre-layout estimate and post-layout reality is exactly why
signoff STA runs on extracted parasitics instead of estimates.

### Phase 2: flat two-core

Both cores and the coherence bus placed and routed as one flat problem:
591 x 591 µm, 22,574 cells, 2,831 flip-flops, +4.344 ns setup slack, zero TNS,
DRC / LVS / XOR all clean.

Area scaled 2.40x for 2x the cores. The coherence bus and the extra clock tree
are the difference.

**What the layout showed.** Synthesis flattens module boundaries, so the
resulting GDS contains no `core` object at all, just 39,362 loose cells. To find
out where anything actually was, module ownership had to be reconstructed. The
DEF's *net* names survive flattening (`c_a.c1.data[0][0]` is still in there),
which directly identifies 7,819 of 17,501 logic cells. The remaining 9,682 were
labelled by propagating ownership across the netlist graph, skipping any net
with more than 24 connections so the clock tree could not smear one label
across the die. It converged in five passes.

Summing cell footprints from the sky130 LEF independently reproduced OpenLane's
own metrics exactly: 213,273 µm² of standard-cell area, 2,831 sequential cells,
329,740 µm² of core area. That's what makes the breakdown trustworthy.

| region | cells | area | % die |
|---|---:|---:|---:|
| Core A D-cache | 6,884 | 83,500 µm² | 23.9% |
| Core B D-cache | 6,362 | 79,290 µm² | 22.7% |
| Core B datapath | 1,604 | 15,720 µm² | 4.5% |
| Core A datapath | 1,452 | 14,455 µm² | 4.1% |
| Coherence bus | 1,195 | 13,462 µm² | 3.9% |
| Fill / decap / tap / diodes | 23,861 | 123,298 µm² | 35.3% |

**The two caches occupy 46.6% of the die; both CPU datapaths together occupy
8.6%.** 128 bytes of storage per core, with tags and MESI state, costs 5.4x the
logic that reads it, and 2,297 of the 2,831 flip-flops on the die are cache.

The coherence bus is only 3.9% of area but spans x = 76 → 575 µm, nearly the
full die width, because it must physically reach both cores.

### Phase 3: hierarchical, from a hardened macro

The flat flow works at 22,574 cells but it doesn't scale, and nobody runs flat
place-and-route on a billion-gate SoC. Phase 3 rebuilds the same chip the way
real designs are built: harden the CPU as a standalone block, then assemble two
copies of it.

**Making the core reusable.** `c_a` and `c_b` were instantiated with different
compile-time parameters (`CORE_ID`, `RESET_PC`), so they synthesised to
different netlists, and a hardened macro is fixed silicon that can't be both.
Both parameters were converted to **input ports** and tied to constants at the
top level, so one macro serves both instances. Six lines of RTL, re-verified
against the full 30-test suite.

**Pin planning.** The core presents 479 signal pins, 427 of which talk to the
coherence bus. Because a hardened macro obstructs every routing layer
(`met1`-`met5`), any pin on the wrong edge forces the top level to detour
around the entire block. Getting this right took two attempts:

- *All 427 bus pins on one edge.* Block-level global routing failed with
  congestion, because every cache and bus net inside the core had to funnel into
  a single edge.
- *Split across two edges.* `bus_rdata` + `bus_wdata` (256 pins) on South,
  `snoop_wdata` + addresses + control (171 pins) on East, everything else North.
  Roughly 27% edge occupancy each. This one routed.

**Floorplan.** Two 440 x 440 µm macros on a 1080 x 620 µm die, with a 120 µm
channel between them and a 140 µm strip below. `c_b` is placed `FN`, mirrored
about the vertical axis, so its East pins land on its West edge facing the
channel. Both cores' South pins face the strip. The bus logic lives in the
resulting T-shaped region.

**Result:** DRC / LVS / XOR clean, +8.640 ns setup slack, and `core` present in
the GDS as a real structure instantiated twice.

### Flat versus hierarchical

| | flat 2-core | hierarchical |
|---|---:|---:|
| cells at top level | 22,574 | **6,056** |
| setup worst slack | +4.344 ns | **+8.640 ns** |
| top-level wirelength | 791,033 µm | 324,458 µm |
| die area | 349,518 µm² | 669,600 µm² (**1.92x**) |
| hold worst slack | +0.111 ns | −0.057 ns (fast corner) |

The top-level problem shrank **3.7x** and its timing margin doubled, because the
hard part, 11,380 cells of CPU, was already solved and sealed. That's divide and
conquer applied to timing closure, and it's why hierarchical flows scale where
flat ones stop.

It cost **1.92x the area**: fixed rectangular blocks, reserved routing channels,
macro halos, and a block hardened at 55% utilization instead of 65%. Real design
teams accept that cost on purpose, in exchange for scalability, block reuse, and
being able to have separate teams own separate blocks in parallel.

---

## Development process

**1. Baseline and audit.** A custom test suite was written against the existing
single-cycle core before any new features were added, on the principle that
building a cache on top of an unverified core makes every later bug ambiguous.
It found a TRAP handling defect.

**2. Memory externalisation.** Memory was moved out of the core and into the
testbench as a separate module with a parameterised latency. Verified as
behaviour-neutral: byte-identical cycle counts across the whole suite before
and after. Latency was then set to 8 cycles so cache benefit would be
measurable rather than theoretical.

**3. D-cache.** Designed and implemented as `cache.sv` + `cache_control.sv`,
with `core.sv` gaining stall gating on every architectural state update.
Tests `test39`-`test43` were written specifically to exercise eviction paths
that the existing suite could not reach.

**4. Single-core physical design.** Yosys → OpenLane → signoff, from no prior
tooling experience. Closed at 36 ns.

**5. Multicore and MESI.** The protocol was specified in writing before any RTL
existed: every MESI state transition, the four bus transactions, and what each
cache does when it snoops a request it did not issue. Revising that until it was
self-consistent caught two protocol bugs before a line of hardware was written.
`coherence_bus.sv` was then tested standalone with Python driving both cache
ports, before it was ever connected to a real cache.

**6. Flat two-core physical design.** Same flow, same clock target, 2.40x area.

**7. Layout analysis.** Module ownership reconstructed from surviving net
names, validated against OpenLane's metrics, and rendered as a colour-coded
overlay (`viz/`) loadable directly into KLayout.

**8. Hierarchical rebuild.** RTL made reusable, core hardened as a macro, pins
planned, floorplan designed, top level assembled. Described above.

### Method notes

A few practices that shaped the outcome more than any individual design
decision:

- **The protocol was specified before the RTL was written.** Working the state
  transitions out on paper first is what surfaced two protocol bugs before any
  hardware existed to debug.
- **Sub-blocks were tested standalone.** The bus was verified with Python
  playing both caches, which meant that when the full system misbehaved, the
  bus was already off the suspect list.
- **Every RTL change was re-verified**, including changes made purely for
  physical reasons. The parameter-to-port conversion in Phase 3 was a six-line
  edit that still went through the full 30-test suite.
- **Behaviour was tested, not just results.** Transaction counters exist so that
  "gets the right answer inefficiently" fails as loudly as "gets the wrong
  answer."

---


---

## Known limitations

**Hold violation at the fast corner (hierarchical build only).**
−0.057 ns worst slack, −0.450 ns TNS, at `*_ff_n40C_1v95`, which is fast silicon,
−40 °C, 1.95 V. Typical and slow corners pass at +0.12 to +0.68 ns.

The cause is structural rather than incidental. Each hardened macro carries its
own internal clock tree, whose ~0.65 ns insertion delay was fixed when the
block was hardened. Top-level clock-tree synthesis treats the macro's `clk`
pin as a sink and cannot see, or balance against, what happens after it. So
every one of the **277 paths** crossing from the bus into a core sees its capture
clock arrive later than its launch clock, measured as −0.744 ns of skew, and
loses hold margin. At the fast corner, 57 ps of it goes negative.

The resizer inserted 277 hold buffers and legitimately reported zero violations,
because it works on global-route *estimated* parasitics; signoff STA works on
*extracted* parasitics from the completed routing, and the difference is the
residual. Increasing hold margin does not converge, because the problem is a
population of marginal paths rather than a few outliers, and buffering one
perturbs its neighbours.

**The correct fix belongs at block level, not top level.** Re-harden the core
with a constrained clock tree so its insertion delay is smaller and known, which
gives top-level CTS something it can balance to. That's the real lesson of
hierarchical design, and it's why block-level clock planning is treated as a
first-class concern in industry.

Worth noting separately: the flow reported success despite this, because
`TIMING_VIOLATION_CORNERS` gates only on typical corners while `STA_CORNERS`
analyses all nine. The violation was found by reading signoff metrics, not by
trusting the exit code.

**Other open items**

- 45-46 antenna violations (flat and hierarchical). Not fixed; would need
  diode insertion tuning.
- The 1.92x area cost of the hierarchical build is partly just a deliberately
  loose floorplan (120 µm channel, 140 µm strip, 40 µm margins, 55% block
  utilization) and could be tightened a lot now that it's known to route.
- Single-cycle design. No pipeline, so IPC is 1, but the clock period is set by
  the full instruction path.
- No instruction cache. Instruction fetch goes to memory directly.

---

## Measured data

Every number here is read from OpenLane's `final/metrics.json` for the run in
question, or from the cocotb regression log. Nothing is extrapolated.

### Setup slack by corner (ns, at a 36 ns clock)

| corner | flat 2-core | core macro | hierarchical |
|---|---:|---:|---:|
| `nom_tt_025C_1v80` | +16.882 | +12.615 | +19.075 |
| `nom_ss_100C_1v60` | +4.969 | +4.198 | +9.106 |
| `nom_ff_n40C_1v95` | +21.479 | +15.792 | +22.769 |
| `min_tt_025C_1v80` | +17.262 | +12.924 | +19.320 |
| `min_ss_100C_1v60` | +5.550 | +4.679 | +9.544 |
| `min_ff_n40C_1v95` | +21.735 | +15.993 | +22.940 |
| `max_tt_025C_1v80` | +16.549 | +12.309 | +18.842 |
| **`max_ss_100C_1v60`** | **+4.344** | **+3.726** | **+8.640** |
| `max_ff_n40C_1v95` | +21.246 | +15.592 | +22.601 |

The bolded row is the signoff corner: slow silicon, 100 °C, 1.60 V. It sets the
reported worst slack in every table above.

### Hold slack by corner (ns)

| corner | flat 2-core | core macro | hierarchical |
|---|---:|---:|---:|
| `nom_tt_025C_1v80` | +0.321 | +0.359 | +0.127 |
| `nom_ss_100C_1v60` | +0.892 | +0.966 | +0.656 |
| `nom_ff_n40C_1v95` | +0.114 | +0.129 | **−0.040** |
| `min_tt_025C_1v80` | +0.317 | +0.351 | +0.134 |
| `min_ss_100C_1v60` | +0.886 | +0.956 | +0.652 |
| `min_ff_n40C_1v95` | +0.111 | +0.124 | **−0.034** |
| `max_tt_025C_1v80` | +0.325 | +0.366 | +0.109 |
| `max_ss_100C_1v60` | +0.900 | +0.976 | +0.639 |
| `max_ff_n40C_1v95` | +0.117 | +0.133 | **−0.057** |

Hold is worst at `ff`, fast silicon at −40 °C and 1.95 V, because data races
through the logic fastest exactly when the clock has the least to slow it down.
All three fast corners fail in the hierarchical build. All six others pass.

### Critical path and achievable frequency

Derived as `36 ns − setup slack` for the worst path analysed at each corner.

| build | at `max_ss` (signoff) | at `nom_tt` (typical) |
|---|---|---|
| single core | 34.81 ns → 28.7 MHz |, |
| flat 2-core | 31.66 ns → 31.6 MHz | 19.12 ns → 52.3 MHz |
| core macro | 32.27 ns → 31.0 MHz | 23.38 ns → 42.8 MHz |
| hierarchical | 27.36 ns → 36.5 MHz | 16.93 ns → 59.1 MHz |

The design is signed off at 36 ns for consistency across all four builds, not
because that is the ceiling. At the signoff corner the flat two-core chip's
longest path measures 31.66 ns, so it would close at roughly 31.6 MHz. The
hierarchical build's longest path is 27.36 ns, or 36.5 MHz. At typical
conditions both are considerably faster, which is exactly why signoff is done
at the slow corner and not the typical one.

### Flat two-core: where the die went

Reconstructed module ownership, with footprints summed from the sky130 LEF.
Validated against OpenLane's own metrics: the standard-cell areas below total
**213,273 µm²** and **2,831 sequential cells**, matching
`design__instance__area__stdcell` and `design__instance__count__class:sequential_cell`
exactly.

| region | cells | flip-flops | area | % die |
|---|---:|---:|---:|---:|
| Core A D-cache | 6,884 | 1,158 | 83,500 µm² | 23.9% |
| Core B D-cache | 6,362 | 1,139 | 79,290 µm² | 22.7% |
| Core B datapath | 1,604 | 139 | 15,720 µm² | 4.5% |
| Core A datapath | 1,452 | 133 | 14,455 µm² | 4.1% |
| Coherence bus | 1,195 | 262 | 13,462 µm² | 3.9% |
| Fill and decap | 16,788 | 0 | 116,467 µm² | 33.3% |
| Well taps | 4,686 | 0 | 5,863 µm² | 1.7% |
| Antenna diodes | 387 | 0 | 968 µm² | 0.3% |
| Unattributed | 4 | 0 | 15 µm² | 0.0% |
| **total** | **39,362** | **2,831** | **329,740 µm²** | **94.3%** |

Derived ratios:

- both caches: **162,790 µm², 46.6% of die**
- both datapaths: **30,175 µm², 8.6% of die**
- **cache-to-datapath area ratio: 5.39x**
- cache share of all flip-flops: **2,297 / 2,831 = 81.1%**
- coherence bus x-extent: **76 → 575 µm** of a 586 µm die

Attribution method: 7,819 of 17,501 logic cells were named directly by
surviving hierarchical net names in the DEF; the remaining 9,682 were resolved
by label propagation across the netlist graph, ignoring nets with more than 24
connections, converging in five passes.

### Hierarchical build: composition

| region | objects | area | % die |
|---|---:|---:|---:|
| Core A (macro `c_a`) | 1 | 193,600 µm² | 28.9% |
| Core B (macro `c_b`) | 1 | 193,600 µm² | 28.9% |
| Bus + top-level clock tree | 1,684 | 19,108 µm² | 2.9% |
| Fill and decap | 17,382 | 178,136 µm² | 26.6% |
| Well taps | 2,900 | 3,628 µm² | 0.5% |
| Antenna diodes | 1,472 | 3,684 µm² | 0.6% |
| **total placed** | **23,440** |, |, |

Floorplan: macros at `(40, 140)` orientation `N` and `(600, 140)` orientation
`FN`, on a 1080 x 620 µm die, with a 120 µm channel between them, a 140 µm strip
below, and 40 µm margins on all four sides.

### Core macro interface

479 signal pins plus `VPWR` and `VGND`. Final placement after pin planning:

| edge | pins | contents | routing layer | pitch | slots | occupancy |
|---|---:|---|---|---:|---:|---:|
| South | 256 | `bus_rdata` 128, `bus_wdata` 128 | met2 (vertical) | 0.46 µm | ~870 | 29% |
| East | 171 | `snoop_wdata` 128, `bus_addr` 16, `snoop_addr` 16, control 11 | met3 (horizontal) | 0.68 µm | ~590 | 29% |
| North | 52 | `ifetch_addr` 16, `ifetch_data` 16, `RESET_PC` 16, `clk`, `reset`, `halted`, `CORE_ID` | met2 | 0.46 µm | ~870 | 6% |
| West | 0 | intentionally empty, faces the die edge |, |, |, |, |

The first attempt placed all 427 bus-facing pins on South (49% occupancy by
slot count, but a single funnel for every internal net) and global routing
aborted. The default, unconstrained placement scattered them
N 125 / E 118 / S 125 / W 111, which routes at block level but forces
detours at top level because the macro obstructs `met1`-`met5` entirely.

---

## References and attribution

The LC-3b instruction set was designed by **Yale N. Patt** and **Sanjay J. Patel**.
It is documented in *Introduction to Computing Systems: From Bits and Gates to C
and Beyond*, 2nd edition, McGraw-Hill, 2004, and in the course material
distributed with it. This project implements that ISA, it doesn't define it.

Four documents were used as the specification:

| document | what it provided |
|---|---|
| Appendix A, *The LC-3b ISA* | instruction encodings, addressing modes, condition-code behaviour, the memory map |
| Appendix C, *The Microarchitecture of the LC-3b, Basic Machine* | a reference implementation and data path |
| Figure C.2, *A state machine for the LC-3b* | the instruction cycle, state by state |
| Chapter 7, *Assembly Language* | assembly syntax, pseudo-ops, and the two-pass assembly process |

**These documents are not redistributed here.** They are copyrighted material
belonging to their authors and publisher. Obtain them from the textbook or from
the course pages that host them.

### Where this implementation differs from the reference

The two are not the same design, so it's worth being clear about this.

**The microarchitecture is different.** Appendix C describes a *microprogrammed*
implementation: 31 states, a 2⁶ x 35-bit control store, a microsequencer, and
explicit MAR / MDR / IR staging, with each instruction taking many cycles. This
project is **single-cycle**, with no control store, no microsequencer, and one
instruction per clock. Same ISA, independently structured hardware. The only
thing that stalls it is a cache miss.

**The ISA is implemented in part.** 13 of the 14 defined opcodes are present:
`ADD`, `AND`, `XOR`/`NOT`, `SHF`, `BR`, `JMP`/`RET`, `JSR`/`JSRR`, `LDB`, `LDW`,
`LEA`, `STB`, `STW`, and `TRAP`. Not implemented:

- **`RTI`**, and with it interrupt processing, the Processor Status Register,
  privilege modes, and the supervisor and user stacks.
- **Memory-mapped I/O.** No keyboard or display device registers.
- **`TRAP` service routines.** The opcode decodes and computes a target, but the
  only vector exercised is `x25` (`HALT`), which the core detects directly and
  uses to stop. There is no trap vector table and no operating system.

**The assembler is a subset.** It supports `.ORIG`, `.END` and `.FILL`; it does
not support `.BLKW` or `.STRINGZ`. Numeric literals use `#` for decimal and `x`
for hexadecimal, and the `b` binary prefix isn't accepted. Labels are limited to
12 characters instead of the 20 the specification allows.

