# Bug record

Every defect found while building the LC-3b, what it would have cost if it had
shipped, and which check actually caught it. Kept separate from the README
because it's a development record rather than a description of the project.

A test suite is only worth what it catches. Here's the record.

| bug | consequence if shipped | what caught it |
|---|---|---|
| TRAP handling defect | incorrect service routine behaviour | custom pre-cache audit suite |
| `bus_cmd = 1` in the `WB` state | `BUS_RDX` issued instead of `BUS_WB`, so writebacks became reads and **stores were silently lost** | `test41` (dirty eviction), the only detector |
| `ALLOCATE` always issuing `BusRd` | correct single-core, coherence violation the moment a second core existed | latent; caught by design review before Phase 5 |
| `stall` missing `needs_upgrade` | silent lost store on a write hit to a shared line | coherency spec review |
| `RESET_PC` written `4'h3000` | 4-bit literal truncates to `0`, so **both cores reset to address 0** | Verilator lint (hard error) |
| Counters incremented in `always_comb` | combinational loop, simulation `DIDNOTCONVERGE` | Verilator |
| Blocking `=` inside `always_ff` | race-prone, non-synthesisable intent | Verilator `BLKSEQ` |
| One unassigned signal in an `always_comb` | 14 spurious latch warnings masking real issues | Verilator; confirmed by patching a scratch copy, 14 → 0 |
| Signal read before assignment in `always_comb` | `ALWCOMBORDER`, evaluation-order dependent | Verilator |
| Repeated width mismatches (1-bit declarations for 2-, 10-, and 128-bit signals) | silent truncation | Verilator |
| 427 macro pins on a single edge | block-level routing congestion, flow abort | OpenROAD global routing |
| Scattered macro pins across four edges | top-level detour routing around an obstructing macro | LEF pin analysis before committing to a run |
| Hold violation at the fast corner | see below | multi-corner signoff STA |

Two of these stand out. The `BUS_WB` encoding bug would have produced a chip
that passed every test in the suite as it existed at the time and then silently
lost stores in real use. It was only found because a test was written
specifically to evict a *dirty* line and read it back. And the `4'h3000`
truncation would have booted both cores from address zero. That one was a
single-character mistake inside a six-line change.
