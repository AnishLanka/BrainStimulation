"""Check that every motherboard mounting hole lines up with the module boards as they will be MANUFACTURED.

For each module it reads the order ZIP (Gerber board outline + Excellon drill files) and compares
hole positions and sizes with the matching mounting footprint in the motherboard's library.

  python3 tools/kicad_gen/fit_check.py        (run from the repository root; exits 1 on any mismatch)
"""
import glob
import io
import json
import math
import re
import sys
import zipfile

LIB = "boards/Motherboard/kicad/Peter_Work/MotherboardRevC.pretty/"
MODULES = [
    ("Buck-Boost RevB", "MOD_BuckBoost_RevB", "boards/Buck_Boost/BuckBoost_RevB_fabrication.zip"),
    ("Boost 79.7 V", "MOD_Boost_79V7", "boards/Boost/Boost_79V7_Prototype_JLCPCB.zip"),
    ("Rail Splitter", "MOD_RailSplitter", "boards/Rail_Splitter/RailSplitter_Prototype_JLCPCB.zip"),
    ("Howland Pump Rev B", "MOD_HowlandPump_RevB", "boards/Howland_Pump/HowlandPump_RevB_JLCPCB.zip"),
    ("Signal Generator Rev C", "MOD_SignalGen_RevC", "boards/Signal_Generator/SignalGen_Prototype_RevC_JLCPCB.zip"),
]
TOL = 0.05      # mm, position
PIN = {1.0: 0.64 * math.sqrt(2), 1.2: 0.8, 1.3: 1.2, 1.4: 1.2, 1.5: 1.2}   # largest pin that must pass, by hole size


def outline(text):
    """Extents of the Edge.Cuts Gerber, in mm."""
    m = re.search(r"%FSLAX(\d)(\d)Y\d\d\*%", text)
    scale = 10 ** int(m.group(2))
    unit = 25.4 if "%MOIN*%" in text else 1.0
    xs, ys, x, y = [], [], 0, 0
    for mm_ in re.finditer(r"(?:X(-?\d+))?(?:Y(-?\d+))?(?:I-?\d+)?(?:J-?\d+)?D0[123]\*", text):
        if mm_.group(1) is None and mm_.group(2) is None:
            continue
        x = int(mm_.group(1)) if mm_.group(1) is not None else x
        y = int(mm_.group(2)) if mm_.group(2) is not None else y
        xs.append(x / scale * unit)
        ys.append(y / scale * unit)
    return min(xs), max(xs), min(ys), max(ys)


def drills(text):
    """(x, y, diameter) in mm for every hit in an Excellon file."""
    unit, tools, tool, hits = 1.0, {}, None, []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("INCH"):
            unit = 25.4
        elif line.startswith("METRIC"):
            unit = 1.0
        m = re.match(r"T(\d+)C([\d.]+)", line)
        if m:
            tools[int(m.group(1))] = float(m.group(2)) * unit
            continue
        m = re.match(r"T(\d+)$", line)
        if m:
            tool = int(m.group(1))
            continue
        m = re.match(r"X(-?[\d.]+)Y(-?[\d.]+)", line)
        if m and tool:
            assert "." in m.group(1), "drill file without decimal coordinates"
            hits.append((float(m.group(1)) * unit, float(m.group(2)) * unit, tools[tool]))
    return hits


def footprint(name):
    t = open(LIB + name + ".kicad_mod").read()
    fab = re.findall(r'\(fp_line \(start ([-\d.]+) ([-\d.]+)\) \(end ([-\d.]+) ([-\d.]+)\).*?"F.Fab"', t)
    w = max(float(v) for c in fab for v in (c[0], c[2]))
    h = max(float(v) for c in fab for v in (c[1], c[3]))
    pads = [(m.group(1) or "mount", float(m.group(2)), float(m.group(3)), float(m.group(4)))
            for m in re.finditer(r'\(pad "([^"]*)" \w+ \w+ \(at ([-\d.]+) ([-\d.]+)\) \(size [\d.]+ [\d.]+\) \(drill ([\d.]+)\)', t)]
    return w, h, pads


def main():
    bad, report = 0, []
    for title, fp, zpath in MODULES:
        z = zipfile.ZipFile(zpath)
        names = z.namelist()
        edge = [n for n in names if re.search(r"Edge_Cuts|\.gm1$|\.gko$", n, re.I)][0]
        x0, x1, y0, y1 = outline(z.read(edge).decode("latin-1"))
        hits = []
        for n in names:
            if n.lower().endswith(".drl"):
                hits += drills(z.read(n).decode("latin-1"))
        local = [(x - x0, y1 - y, dia) for x, y, dia in hits]        # Gerber Y is up; footprint Y is down
        w, h, pads = footprint(fp)
        rows, worst = [], 0.0
        size_ok = abs((x1 - x0) - w) < TOL and abs((y1 - y0) - h) < TOL
        for name, px, py, drill in pads:
            dist, hole = min((math.hypot(px - lx, py - ly), dia) for lx, ly, dia in local)
            worst = max(worst, dist)
            ok = dist <= TOL and abs(hole - drill) <= 0.06 and (name == "mount" or PIN.get(round(drill, 1), 9) < min(hole, drill))
            rows.append(dict(pin=name, offset_mm=round(dist, 3), module_hole_mm=round(hole, 2), motherboard_hole_mm=drill, ok=ok))
            bad += not ok
        bad += not size_ok
        report.append(dict(module=title, order_zip=zpath, outline_gerber_mm=[round(x1 - x0, 3), round(y1 - y0, 3)],
                           outline_motherboard_mm=[w, h], outline_ok=size_ok, worst_offset_mm=round(worst, 3), pins=rows))
        print("%-24s outline %7.3f x %7.3f (motherboard %7.3f x %7.3f) %s | %2d holes, worst offset %.3f mm, %s"
              % (title, x1 - x0, y1 - y0, w, h, "ok" if size_ok else "MISMATCH", len(rows), worst,
                 "all ok" if all(r["ok"] for r in rows) else "PROBLEM: " + ", ".join(r["pin"] for r in rows if not r["ok"])))
    json.dump(report, open("boards/Motherboard/Motherboard_RevC_FitCheck.json", "w"), indent=1)
    print("RESULT:", "every hole lines up" if not bad else "%d problem(s)" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
