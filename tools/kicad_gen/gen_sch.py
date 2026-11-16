"""Generate the symbol library, schematic, netlist JSON and BOM for one design.

  python3 gen_sch.py <path/to/gen/design.py>

The schematic style is deliberately simple: every pin gets a short wire stub and a net
label, so connectivity is carried by label names on one sheet.
"""
import csv
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

d, OUT, BOARD_DIR = common.load(sys.argv[1])
KSYM = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/"
STUB = 2.54
CH = 1.05          # estimated label width per character, mm
FONT = "(effects (font (size 1.27 1.27))%s)"
HIDE = "(hide yes) (effects (font (size 1.27 1.27)))"
NOT_IN_BOM = ("mech", "tp", "link")


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def extract(libtext, name):
    i = libtext.find('\n\t(symbol "%s"' % name)
    assert i >= 0, name
    i += 1
    depth, j, inq = 0, i, False
    while True:
        c = libtext[j]
        if inq:
            if c == "\\":
                j += 1
            elif c == '"':
                inq = False
        elif c == '"':
            inq = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                break
        j += 1
    return libtext[i:j + 1]


def box_symbol(name, left, right):
    n = max(len(left), len(right))
    wl = max([len(s) for _, s in left] or [0])
    wr = max([len(s) for _, s in right] or [0])
    half = max(2, int(math.ceil(((wl + wr) * 1.15 + 5) / 2 / 2.54))) * 2.54
    top = (n // 2) * 2.54
    prefix = d.BOX_PREFIX.get(name, "J")
    o = ['(symbol %s (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)' % q(name)]
    o.append('(property "Reference" %s (at %.2f %.2f 0) %s)' % (q(prefix), -half, top + 4.4, FONT % " (justify left)"))
    o.append('(property "Value" %s (at %.2f %.2f 0) %s)' % (q(name), -half, top - n * 2.54 - 1.9, FONT % " (justify left)"))
    for prop in ("Footprint", "Datasheet", "Description"):
        o.append('(property %s "" (at 0 0 0) %s)' % (q(prop), HIDE))
    o.append('(symbol %s (rectangle (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.254) (type default)) (fill (type background))))'
             % (q(name + "_0_1"), -half, top + 2.54, half, top - n * 2.54))
    o.append('(symbol %s' % q(name + "_1_1"))
    for side, pins in ((0, left), (1, right)):
        for k, (num, pname) in enumerate(pins):
            x = -(half + 2.54) if side == 0 else (half + 2.54)
            o.append('(pin passive line (at %.2f %.2f %d) (length 2.54) (name %s (effects (font (size 1.27 1.27)))) (number %s (effects (font (size 1.27 1.27)))))'
                     % (x, top - k * 2.54, 0 if side == 0 else 180, q(pname), q(num)))
    o.append('))')
    return "\n".join(o)


def parse_pins(symtext):
    pins = {}
    for m in re.finditer(r'\(pin\s+\S+\s+\S+\s+\(at\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(\d+)\)\s+\(length\s+-?[\d.]+\)(?:.|\n)*?\(number\s+"([^"]*)"', symtext):
        pins[m.group(4)] = (float(m.group(1)), float(m.group(2)), int(m.group(3)))
    return pins


def build_symbols():
    libs, syms = {}, {}
    for name, lib in d.STD_SYM.items():
        if lib not in libs:
            libs[lib] = open(KSYM + lib + ".kicad_sym").read()
        txt = extract(libs[lib], name)
        assert "(extends" not in txt, name
        syms[name] = txt
    for name, (l, r) in d.BOX.items():
        syms[name] = box_symbol(name, l, r)
    return syms


def grid(v):
    return round(round(v / 1.27) * 1.27, 2)


def main():
    syms = build_symbols()
    pins = {name: parse_pins(t) for name, t in syms.items()}
    used = []
    for p in d.PARTS.values():
        if p.sym not in used:
            used.append(p.sym)

    with open(os.path.join(OUT, d.LIB + ".kicad_sym"), "w") as f:
        f.write('(kicad_symbol_lib (version 20251024) (generator "kicad_symbol_editor") (generator_version "10.0")\n')
        for name in used:
            f.write(syms[name] + "\n")
        f.write(")\n")
    with open(os.path.join(OUT, "sym-lib-table"), "w") as f:
        f.write('(sym_lib_table (version 7) (lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/%s.kicad_sym") (options "") (descr "%s project symbols")))\n' % (d.LIB, d.LIB, d.LIB))
    with open(os.path.join(OUT, "fp-lib-table"), "w") as f:
        f.write('(fp_lib_table (version 7) (lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/%s.pretty") (options "") (descr "%s project footprints")))\n' % (d.LIB, d.LIB, d.LIB))

    # ---- measure every part's cell
    cells = {}
    for ref, p in d.PARTS.items():
        pp = pins[p.sym]
        ext = {"l": 6.0, "r": 6.0, "u": 4.0, "d": 4.0}
        info = []
        for num, (px, py, ang) in pp.items():
            net = d.PINNET.get((ref, num))
            ox, oy = -round(math.cos(math.radians(ang))), round(math.sin(math.radians(ang)))
            sx, sy = px, -py
            ln = STUB + (len(net) * CH + 1.5 if net else 1.5)
            if ox < 0:
                ext["l"] = max(ext["l"], -sx + ln)
            elif ox > 0:
                ext["r"] = max(ext["r"], sx + ln)
            elif oy < 0:
                ext["u"] = max(ext["u"], -sy + ln)
            else:
                ext["d"] = max(ext["d"], sy + ln)
            if ox:
                ext["u"] = max(ext["u"], -sy + 3.5)
                ext["d"] = max(ext["d"], sy + 3.5)
            else:
                ext["l"] = max(ext["l"], 4.0)
                ext["r"] = max(ext["r"], 9.0)
            info.append((num, sx, sy, ox, oy, net))
        if p.sym in d.BOX:
            ext["u"] += 5.0
            ext["d"] += 5.0
            ext["r"] = max(ext["r"], len(p.value) * 1.1 - ext["l"] + 8)
        if not pp:
            ext = {"l": 6.0, "r": 12.0, "u": 6.0, "d": 6.0}
        cells[ref] = (ext, info)

    # ---- flow layout, block by block; use the smallest page that fits
    M = 20.0
    notes_h = 10 + 5.0 * (d.SCH_NOTES.count("\n") + 1)

    def layout(page_w, page_h):
        pos, texts = {}, []
        x0, y, col_w = M, M + 12, 0.0
        for block in d.BLOCK_ORDER:
            refs = [r for r, p in d.PARTS.items() if p.block == block]
            if not refs:
                continue
            rows, row, roww = [], [], 0.0
            for r in refs:
                e = cells[r][0]
                w = e["l"] + e["r"] + 4
                if row and roww + w > 0.46 * page_w:
                    rows.append(row)
                    row, roww = [], 0.0
                row.append(r)
                roww += w
            rows.append(row)
            height = sum(max(cells[r][0]["u"] + cells[r][0]["d"] for r in rw) + 6 for rw in rows) + 10
            if y + height > page_h - M - notes_h and y > M + 12:
                x0 += col_w + 25
                y, col_w = M + 12, 0.0
            texts.append((block.upper(), x0, y - 4))
            for rw in rows:
                rh_u = max(cells[r][0]["u"] for r in rw)
                rh_d = max(cells[r][0]["d"] for r in rw)
                x = x0
                for r in rw:
                    e = cells[r][0]
                    pos[r] = (grid(x + e["l"] + 2), grid(y + rh_u + 3))
                    x += e["l"] + e["r"] + 4
                col_w = max(col_w, x - x0)
                y += rh_u + rh_d + 6
            y += 14
        bottom = max(py + cells[r][0]["d"] for r, (px, py) in pos.items())
        return pos, texts, x0 + col_w, bottom

    for PAPER, PAGE_W, PAGE_H in (("A3", 420.0, 297.0), ("A2", 594.0, 420.0), ("A1", 841.0, 594.0), ("A0", 1189.0, 841.0)):
        pos, texts, right, bottom = layout(PAGE_W, PAGE_H)
        if right < PAGE_W - M and bottom < PAGE_H - M - notes_h:
            break
    else:
        raise SystemExit("schematic does not fit any page")

    # ---- write the schematic
    root = d.D.uid("root-sheet")
    o = ['(kicad_sch (version 20260306) (generator "eeschema") (generator_version "10.0") (uuid %s) (paper %s)' % (q(root), q(PAPER))]
    o.append('(title_block (title %s) (date %s) (rev %s) (company "BrainStimulation") (comment 1 %s) (comment 2 "Generated from gen/design.py - edit that file, then rerun tools/kicad_gen/build.sh"))'
             % (q(d.TITLE), q(d.DATE), q(d.REV), q(d.SUBTITLE)))
    o.append("(lib_symbols")
    for name in used:
        o.append(syms[name].replace('(symbol %s' % q(name), '(symbol %s' % q(d.LIB + ":" + name), 1))
    o.append(")")
    for t, tx, ty in texts:
        o.append('(text %s (exclude_from_sim no) (at %.2f %.2f 0) (effects (font (size 2.5 2.5) (thickness 0.4) (bold yes)) (justify left bottom)) (uuid %s))' % (q(t), tx, ty, q(d.D.uid("txt", t))))
    o.append('(text %s (exclude_from_sim no) (at %.2f %.2f 0) (effects (font (size 1.8 1.8)) (justify left top)) (uuid %s))' % (q(d.SCH_NOTES), M, PAGE_H - M - notes_h + 6, q(d.D.uid("notes"))))

    for ref, p in d.PARTS.items():
        x, y = pos[ref]
        ext, info = cells[ref]
        box = p.sym in d.BOX
        horiz = any(ox for _, _, _, ox, _, _ in info)
        if box:
            rx, ry, vx, vy, just = x - ext["l"] + STUB + 2, y - ext["u"] + 2.0, x - ext["l"] + STUB + 2, y + ext["d"] - 1.0, " (justify left)"
        elif horiz:
            rx, ry, vx, vy, just = x, y - 5.2, x, y + 4.4, ""
        else:
            rx, ry, vx, vy, just = x + 2.6, y - 1.3, x + 2.6, y + 1.3, " (justify left)"
        o.append('(symbol (lib_id %s) (at %.2f %.2f 0) (unit 1) (exclude_from_sim no) (in_bom %s) (on_board yes) (dnp no) (uuid %s)'
                 % (q(d.LIB + ":" + p.sym), x, y, "no" if p.kind in NOT_IN_BOM else "yes", q(d.D.uid("sym", ref))))
        o.append('(property "Reference" %s (at %.2f %.2f 0) %s)' % (q(ref), rx, ry, FONT % just))
        o.append('(property "Value" %s (at %.2f %.2f 0) %s)' % (q(p.value), vx, vy, FONT % just))
        o.append('(property "Footprint" %s (at %.2f %.2f 0) %s)' % (q(d.LIB + ":" + p.fp), x, y, HIDE))
        o.append('(property "Datasheet" "" (at %.2f %.2f 0) %s)' % (x, y, HIDE))
        o.append('(property "Description" %s (at %.2f %.2f 0) %s)' % (q(p.note), x, y, HIDE))
        if p.mpn:
            o.append('(property "MPN" %s (at %.2f %.2f 0) %s)' % (q(p.mpn), x, y, HIDE))
        for num, sx, sy, ox, oy, net in info:
            o.append('(pin %s (uuid %s))' % (q(num), q(d.D.uid("pin", ref, num))))
        o.append('(instances (project %s (path %s (reference %s) (unit 1)))))' % (q(d.PROJECT), q("/" + root), q(ref)))
        for num, sx, sy, ox, oy, net in info:
            ax, ay = round(x + sx, 2), round(y + sy, 2)
            if net is None:
                o.append('(no_connect (at %.2f %.2f) (uuid %s))' % (ax, ay, q(d.D.uid("nc", ref, num))))
                continue
            bx, by = round(ax + ox * STUB, 2), round(ay + oy * STUB, 2)
            o.append('(wire (pts (xy %.2f %.2f) (xy %.2f %.2f)) (stroke (width 0) (type default)) (uuid %s))' % (ax, ay, bx, by, q(d.D.uid("w", ref, num))))
            ang, just = {(-1, 0): (180, "right bottom"), (1, 0): (0, "left bottom"), (0, -1): (90, "left bottom"), (0, 1): (270, "right bottom")}[(ox, oy)]
            o.append('(label %s (at %.2f %.2f %d) (effects (font (size 1.27 1.27)) (justify %s)) (uuid %s))' % (q(net), bx, by, ang, just, q(d.D.uid("l", ref, num))))
    o.append('(sheet_instances (path "/" (page "1"))) (embedded_fonts no))')
    with open(os.path.join(OUT, d.PROJECT + ".kicad_sch"), "w") as f:
        f.write("\n".join(o) + "\n")

    # ---- netlist JSON and BOM
    netlist = {
        "title": "%s Rev %s - netlist" % (d.TITLE, d.REV),
        "date": d.DATE,
        "source": "gen/design.py",
        "board_outline_mm": [d.W, d.H],
        "parts": {r: {"value": p.value, "footprint": p.fp, "mpn": p.mpn, "block": p.block, "kind": p.kind,
                      "position_mm": [p.pos[0], p.pos[1]], "rotation_deg": p.pos[2], "note": p.note}
                  for r, p in d.PARTS.items()},
        "nets": {n: ["%s.%s" % rp for rp in pp] for n, pp in d.NETS.items()},
        "not_connected": ["%s.%s" % rp for rp in d.NC],
    }
    with open(os.path.join(BOARD_DIR, d.PROJECT + "_Netlist.json"), "w") as f:
        json.dump(netlist, f, indent=1)
    groups = {}
    for r, p in d.PARTS.items():
        if p.kind in NOT_IN_BOM:
            continue
        key = (p.kind, p.value if p.sym in ("R", "C") or p.kind == "module" else p.sym + " / " + p.value, p.fp, p.mpn,
               p.note if p.kind == "module" else d.BOM_NOTES.get(p.sym, ""))
        groups.setdefault(key, []).append(r)
    with open(os.path.join(BOARD_DIR, d.PROJECT + "_BOM.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Qty", "References", "Value", "Footprint", "MPN (example - verify before ordering)", "Notes"])
        for kind in ("module", "part"):
            for (k, val, fp, mpn, note), refs in groups.items():
                if k == kind:
                    w.writerow([len(refs), " ".join(refs), val, fp, mpn, note])
        for row in d.BOM_EXTRA:
            w.writerow(row)
    print("schematic: %d symbols on %s (used %.0f x %.0f mm)" % (len(d.PARTS), PAPER, right, bottom))


if __name__ == "__main__":
    main()
