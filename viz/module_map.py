#!/usr/bin/env python3
"""Build a KLayout module map from an OpenLane run.

Synthesis flattens the module hierarchy, so the finished GDS has no `core` or
`cache` object in it at all -- just a few tens of thousands of standard cells
with names like `_21976_`. This script works out which module each of those
cells came from and writes an overlay that colours the die by module.

The trick is that the *nets* keep their full hierarchical paths even after the
cells lose theirs. `c_a.c1.data[0][0]` is still sitting in the DEF, and every
cell connected to it belongs to core A's cache. That names roughly half the
cells outright; the rest are resolved by propagating ownership across the
netlist until it converges.

Two outputs, both loadable straight into KLayout:

    module_map.gds      one box per cell, on a layer chosen by module
    module_map.lyp      layer colours and names

Usage:

    python3 viz/module_map.py runs/RUN_2026-08-20_15-59-17
    python3 viz/module_map.py pd/top/runs/RUN_2026-08-21_12-22-54 --hier
"""
import argparse
import collections
import pathlib
import re
import struct
import sys

# sky130 rows are 2.72 um tall; only used as a fallback if the LEF is missing
DEFAULT_CELL = (1.38, 2.72)

# ef-library decap does not live in the fd standard cell LEF, so size it by hand
EXTRA_SIZES = {"sky130_ef_sc_hd__decap_12": (5.52, 2.72)}

# nets with more fanout than this are skipped during propagation. the clock tree
# touches every flop in the design, so letting it vote would smear one label
# across the whole die.
MAX_NET_DEGREE = 24

# layer number, display name, colour, visible by default
LAYERS = [
    ("a_cache", 200, "Core A - D-cache",           "#22c8e0", True),
    ("b_cache", 201, "Core B - D-cache",           "#ffc24d", True),
    ("a_core",  202, "Core A - datapath",          "#4c7dff", True),
    ("b_core",  203, "Core B - datapath",          "#ff7a45", True),
    ("bus",     204, "Coherence bus",              "#a97bff", True),
    ("fill",    205, "Fill and decap",             "#2c3547", False),
    ("tap",     206, "Well taps",                  "#5a6478", False),
    ("antenna", 207, "Antenna diodes",             "#8a6fb0", False),
    ("glue",    209, "Unattributed",               "#909aab", False),
]

# hierarchical build: the cores are real macros, so there is nothing to infer
HIER_LAYERS = [
    ("core_a",  200, "Core A (macro)",             "#22c8e0", True),
    ("core_b",  201, "Core B (macro)",             "#ffc24d", True),
    ("bus",     204, "Bus + top-level clock tree", "#a97bff", True),
    ("fill",    205, "Fill and decap",             "#2c3547", False),
    ("tap",     206, "Well taps",                  "#5a6478", False),
    ("antenna", 207, "Antenna diodes",             "#8a6fb0", False),
]

# net name prefix -> module bucket, longest prefix first
PREFIXES = [
    ("c_a.c1.",    "a_cache"),
    ("c_a.",       "a_core"),
    ("c_b.c1.",    "b_cache"),
    ("c_b.",       "b_core"),
    ("coherence.", "bus"),
]


# ---------------------------------------------------------------- LEF / DEF --

def read_lef_sizes(lef_path):
    """macro name -> (width, height) in microns, straight out of the LEF.

    Real footprints matter: the whole point of the area breakdown is that it can
    be checked against OpenLane's own numbers, and that only works with true
    cell dimensions rather than a nominal box per cell.
    """
    sizes = dict(EXTRA_SIZES)
    name = None
    for line in open(lef_path):
        s = line.strip()
        if s.startswith("MACRO "):
            name = s.split()[1]
        elif s.startswith("SIZE ") and name:
            parts = s.split()
            sizes[name] = (float(parts[1]), float(parts[3]))
    return sizes


# a component line looks like:
#   - _21976_ sky130_fd_sc_hd__dfxtp_1 + PLACED ( 293940 141440 ) FN ;
# filler and buffers add "+ SOURCE DIST" or "+ SOURCE TIMING" before PLACED,
# so anything between the master name and PLACED has to be tolerated.
COMPONENT_RE = re.compile(
    r"^\s*-\s+(\S+)\s+(\S+)(?:[^\n]*?)\+\s*(?:PLACED|FIXED)\s*\(\s*(-?\d+)\s+(-?\d+)\s*\)",
    re.M,
)
CONNECTION_RE = re.compile(r"\(\s*([A-Za-z_\\][^\s)]*)\s+([^\s)]+)\s*\)")
DIEAREA_RE = re.compile(
    r"DIEAREA\s*\(\s*(-?\d+)\s+(-?\d+)\s*\)\s*\(\s*(-?\d+)\s+(-?\d+)\s*\)"
)


def read_def(def_path):
    """Positions (in DEF units, normally nm) plus the die box and the netlist."""
    text = pathlib.Path(def_path).read_text()

    components = text[text.index("COMPONENTS"):text.index("END COMPONENTS")]
    pos, master = {}, {}
    for m in COMPONENT_RE.finditer(components):
        pos[m.group(1)] = (int(m.group(3)), int(m.group(4)))
        master[m.group(1)] = m.group(2)

    d = DIEAREA_RE.search(text)
    die = (int(d.group(3)) / 1000.0, int(d.group(4)) / 1000.0)

    # each net entry runs from "- name" up to the first " + ", after which the
    # routing geometry starts and the pin list is over
    nets = text[text.index("\nNETS"):text.index("END NETS")]
    entries = []
    for entry in re.split(r"\n\s*-\s+", nets)[1:]:
        name = entry.split(None, 1)[0]
        pins = [i for i, _ in CONNECTION_RE.findall(entry.split(" + ")[0]) if i in pos]
        entries.append((name, pins))

    return pos, master, die, entries


# ------------------------------------------------------------- attribution --

def classify_master(m):
    """Cells that belong to no module: physical-only fill, taps and diodes."""
    if "fill" in m or "decap" in m:
        return "fill"
    if "tapvpwrvgnd" in m:
        return "tap"
    if "diode" in m:
        return "antenna"
    return None


def attribute(pos, master, nets):
    """cell -> module bucket.

    Two stages. Seed from nets whose names survived flattening, then propagate:
    an unlabelled cell takes whichever label is most common among the cells it
    shares a net with, repeated until nothing changes.
    """
    label = {}
    graph = []
    for name, pins in nets:
        bucket = next((v for p, v in PREFIXES if name.startswith(p)), None)
        if bucket:
            for inst in pins:
                label[inst] = bucket
        if 1 < len(pins) <= MAX_NET_DEGREE:
            graph.append(pins)

    seeded = len(label)

    cell_nets = collections.defaultdict(list)
    for idx, pins in enumerate(graph):
        for inst in pins:
            cell_nets[inst].append(idx)

    logic = [i for i in pos if classify_master(master[i]) is None]
    rounds = 0
    while True:
        new = {}
        for inst in logic:
            if inst in label:
                continue
            votes = collections.Counter()
            for idx in cell_nets[inst]:
                for peer in graph[idx]:
                    if peer in label:
                        votes[label[peer]] += 1
            if votes:
                new[inst] = votes.most_common(1)[0][0]
        if not new:
            break
        label.update(new)
        rounds += 1

    return label, seeded, len(logic), rounds


# ------------------------------------------------------------------- GDSII --

def _record(rtype, dtype, payload=b""):
    return struct.pack(">HBB", 4 + len(payload), rtype, dtype) + payload


def _real8(v):
    """GDSII 8-byte excess-64 base-16 float, used only by the UNITS record."""
    if v == 0:
        return b"\x00" * 8
    sign = 0x80 if v < 0 else 0
    v = abs(v)
    exp = 0
    while v >= 1:
        v /= 16.0
        exp += 1
    while v < 1 / 16.0:
        v *= 16.0
        exp -= 1
    mant = int(v * (1 << 56) + 0.5)
    if mant >= (1 << 56):
        mant >>= 4
        exp += 1
    return bytes([sign | (exp + 64)]) + mant.to_bytes(7, "big")


def _ascii(s):
    b = s.encode()
    return b + (b"\x00" if len(b) % 2 else b"")


def write_gds(path, boxes, top="MODULE_MAP"):
    """One BOUNDARY per cell. Coordinates are DEF units, so 1 nm per unit,
    which matches the database unit the layout GDS already uses."""
    stamp = (2026, 1, 1, 0, 0, 0) * 2
    out = [
        _record(0x00, 0x02, struct.pack(">h", 600)),
        _record(0x01, 0x02, struct.pack(">12h", *stamp)),
        _record(0x02, 0x06, _ascii(top)),
        _record(0x03, 0x05, _real8(0.001) + _real8(1e-9)),
        _record(0x05, 0x02, struct.pack(">12h", *stamp)),
        _record(0x06, 0x06, _ascii(top)),
    ]
    count = 0
    for layer in sorted(boxes):
        for x0, y0, x1, y1 in boxes[layer]:
            out += [
                _record(0x08, 0x00),
                _record(0x0D, 0x02, struct.pack(">h", layer)),
                _record(0x0E, 0x02, struct.pack(">h", 0)),
                _record(0x10, 0x03,
                        struct.pack(">10i", x0, y0, x1, y0, x1, y1, x0, y1, x0, y0)),
                _record(0x11, 0x00),
            ]
            count += 1
    out += [_record(0x07, 0x00), _record(0x04, 0x00)]
    pathlib.Path(path).write_bytes(b"".join(out))
    return count


def write_lyp(path, layers, used):
    entries = []
    for key, num, name, colour, visible in layers:
        if key not in used:
            continue
        entries.append(
            f" <properties>\n"
            f"  <frame-color>{colour}</frame-color>\n"
            f"  <fill-color>{colour}</fill-color>\n"
            f"  <frame-brightness>0</frame-brightness>\n"
            f"  <fill-brightness>0</fill-brightness>\n"
            f"  <dither-pattern>I0</dither-pattern>\n"
            f"  <valid>true</valid>\n"
            f"  <visible>{'true' if visible else 'false'}</visible>\n"
            f"  <transparent>false</transparent>\n"
            f"  <width>1</width>\n"
            f"  <marked>false</marked>\n"
            f"  <xfill>false</xfill>\n"
            f"  <animation>0</animation>\n"
            f"  <name>{name}  ({num}/0)</name>\n"
            f"  <source>{num}/0@*</source>\n"
            f" </properties>\n"
        )
    pathlib.Path(path).write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<layer-properties>\n'
        + "".join(entries) + "</layer-properties>\n"
    )


# --------------------------------------------------------------------- main --

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run", help="an OpenLane run directory (the one holding final/)")
    ap.add_argument("--lef", help="sky130 standard cell LEF; found via PDK_ROOT if omitted")
    ap.add_argument("--hier", action="store_true",
                    help="hierarchical build: cores are macros, not inferred")
    ap.add_argument("-o", "--out", default=None, help="output basename")
    args = ap.parse_args()

    run = pathlib.Path(args.run)
    def_path = next(iter((run / "final" / "def").glob("*.def")), None)
    if def_path is None:
        sys.exit(f"no DEF under {run}/final/def")

    lef = args.lef or find_lef()
    if lef is None:
        sys.exit("could not find sky130_fd_sc_hd.lef; pass --lef")
    sizes = read_lef_sizes(lef)

    pos, master, die, nets = read_def(def_path)
    print(f"{def_path.name}: {len(pos):,} components, die {die[0]:.1f} x {die[1]:.1f} um")

    layers = HIER_LAYERS if args.hier else LAYERS
    layer_num = {k: n for k, n, _, _, _ in layers}

    if args.hier:
        label = {}
    else:
        label, seeded, total, rounds = attribute(pos, master, nets)
        print(f"attribution: {seeded:,} of {total:,} cells named by net, "
              f"rest propagated in {rounds} rounds")

    boxes = collections.defaultdict(list)
    area = collections.Counter()
    counts = collections.Counter()
    missing = set()
    for inst, (x, y) in pos.items():
        m = master[inst]
        if args.hier and m == "core":
            bucket = "core_a" if inst == "c_a" else "core_b"
            w, h = macro_size(run, m)
        else:
            bucket = classify_master(m) or label.get(inst, "glue")
            if m not in sizes:
                missing.add(m)
            w, h = sizes.get(m, DEFAULT_CELL)
        if bucket not in layer_num:
            bucket = "bus" if args.hier else "glue"
        boxes[layer_num[bucket]].append(
            (x, y, x + int(round(w * 1000)), y + int(round(h * 1000)))
        )
        area[bucket] += w * h
        counts[bucket] += 1

    if missing:
        print(f"  warning: no LEF size for {len(missing)} master(s), "
              f"using {DEFAULT_CELL}: {sorted(missing)[:3]}")

    base = args.out or ("module_map_hier" if args.hier else "module_map")
    out_dir = pathlib.Path(__file__).resolve().parent
    n = write_gds(out_dir / f"{base}.gds", boxes)
    write_lyp(out_dir / f"{base}.lyp", layers, set(counts))
    print(f"wrote {base}.gds ({n:,} boxes) and {base}.lyp")

    die_area = die[0] * die[1]
    print(f"\n{'region':28}{'cells':>8}{'area um2':>11}{'% die':>8}")
    for key, num, name, _, _ in layers:
        if counts[key]:
            print(f"{name:28}{counts[key]:8,}{area[key]:11,.0f}"
                  f"{100 * area[key] / die_area:7.1f}%")

    check_against_metrics(run, area, counts,
                          skip=("core_a", "core_b") if args.hier else ())


def find_lef():
    """Locate the standard cell LEF inside a volare-managed PDK."""
    import os
    roots = [os.environ.get("PDK_ROOT"), os.path.expanduser("~/.volare/volare/sky130/versions")]
    for root in filter(None, roots):
        for p in pathlib.Path(root).rglob("sky130_fd_sc_hd.lef"):
            if "sky130A" in str(p):
                return p
    return None


def macro_size(run, name):
    """Read a hardened macro's SIZE out of the LEF the top-level run consumed."""
    for parent in run.resolve().parents:
        macros = parent / "macros"
        if macros.is_dir():
            break
    else:
        return DEFAULT_CELL
    for lef in macros.rglob("*.lef"):
        m = re.search(r"MACRO\s+" + re.escape(name) + r".*?SIZE\s+([\d.]+)\s+BY\s+([\d.]+)",
                      lef.read_text(), re.S)
        if m:
            return float(m.group(1)), float(m.group(2))
    return DEFAULT_CELL


def check_against_metrics(run, area, counts, skip=()):
    """Cross-check the summed areas against OpenLane's own numbers.

    This is what makes the breakdown worth quoting. If these disagree, the
    attribution or the cell sizes are wrong and the table above is fiction.
    """
    import json
    metrics = run / "final" / "metrics.json"
    if not metrics.exists():
        return
    m = json.loads(metrics.read_text())
    theirs = m.get("design__instance__area__stdcell")
    if theirs is None:
        return
    # OpenLane's stdcell area counts neither fill nor hardened macros, so
    # neither do we
    ours = sum(v for k, v in area.items() if k != "fill" and k not in skip)
    delta = abs(ours - theirs)
    ok = "OK" if delta < 1.0 else "MISMATCH"
    print(f"\ncross-check vs metrics.json: ours {ours:,.0f} um2, "
          f"OpenLane {theirs:,.0f} um2  [{ok}]")


if __name__ == "__main__":
    main()
