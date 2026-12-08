"""Build one consolidated parts order for the complete 4-channel system from each board's parts list.

  python3 tools/parts_order.py      (from the repository root) -> releases/Parts_Lists/Parts_Order_4_channels.csv

System: 2 Motherboard Rev C, 4 Howland Rev B, 6 Buck-Boost, 4 Boost, 4 Rail Splitter, 2 Signal Generator.
Connectors that are replaced by mounting pins when a board sits on the motherboard are left out.
"""
import collections
import csv
import json
import math
import re

BOARDS = collections.OrderedDict([("Motherboard", 2), ("Howland", 4), ("BuckBoost", 6), ("Boost", 4), ("RailSplitter", 4), ("SignalGen", 2)])
rows = collections.OrderedDict()      # key -> dict


def add(board, qty, value, mpn, maker="", note=""):
    mpn = "" if mpn.upper().startswith("TBD") else mpn.strip()
    key = mpn or value.strip().lower()
    r = rows.setdefault(key, dict(value=value.strip(), mpn=mpn, maker=maker.strip(), per=collections.OrderedDict(), note=note))
    r["per"][board] = r["per"].get(board, 0) + qty
    if note and note not in r["note"]:
        r["note"] = (r["note"] + "; " + note).strip("; ")


# Motherboard and Howland: generated lists (Qty, References, Value, Footprint, MPN, Notes)
for board, path in (("Motherboard", "boards/Motherboard/Motherboard_RevC_BOM.csv"), ("Howland", "boards/Howland_Pump/HowlandPump_RevB_BOM.csv")):
    for q, refs, value, fp, mpn, note in list(csv.reader(open(path)))[1:]:
        if fp.startswith("MOD_") or not q.isdigit() or "DNP" in value or refs.startswith("("):
            continue
        value = value.split(" / ")[-1]
        if fp.startswith("PinHeader"):
            add(board, int(q), "2.54 mm male header, %s pins" % re.search(r"1x(\d+)", fp).group(1).lstrip("0"), "", note="cut from strip")
        elif fp.startswith("TerminalBlock"):
            add(board, int(q), "5.08 mm 2-position screw terminal", mpn, note="battery and electrode terminals")
        else:
            add(board, int(q), value + (" 1206" if "1206" in fp and board == "Howland" else " 0805" if "0805" in fp else ""), mpn, note=note)
add("Motherboard", 3, "0R 0805 link", "", note="address links; only 1 is fitted, on the second motherboard")
add("Motherboard", 2, "1x20 2.54 mm female header", "", note="socket for the Pico 2 W")
add("Howland", 1, "2.54 mm jumper cap", "", note="output-disable jumper")
add("Howland", 4, "M3 x 5 mm nylon standoff with 2 screws", "", note="Howland onto motherboard")

for ref, value, fp, maker, mpn in (r.split(",")[1:2] + [r.split(",")[3], r.split(",")[4], r.split(",")[5], r.split(",")[6]] for r in open("boards/Boost/Boost_FINAL_ASSEMBLY_BOM.csv", encoding="utf-8-sig").read().splitlines()[1:]):
    add("Boost", 1, value if not ref.startswith("J") else "2-pin 2.54 mm header (mounting pins)", mpn, maker)
for r in csv.reader(open("boards/Rail_Splitter/RailSplitter_FINAL_ASSEMBLY_BOM.csv", encoding="utf-8-sig")):
    if r[1] == "Reference" or r[1].startswith("J"):
        continue                      # screw terminals are replaced by mounting pins
    add("RailSplitter", 1, r[3], r[6], r[5])
for r in csv.reader(open("boards/Buck_Boost/kicad/Pyth_Work/BOM.csv", encoding="utf-8-sig")):
    if r[0] == "Reference" or r[0].startswith("J"):
        continue
    add("BuckBoost", int(r[1]), r[2] + (" 0402" if "0402" in r[5] else ""), r[4], r[3])
for c in json.load(open("boards/Signal_Generator/kicad/Peter_Work/component_manifest_DRAFT.json")):
    ref, p = c["reference"], c.get("properties", {})
    if ref.startswith(("J", "TP")):
        continue                      # connectors -> mounting pins; test points are optional
    value = c["value"].split(" ")[0]
    size = " 0603" if "1608" in c["footprint"] or "0603" in c["footprint"] else " 0402" if "0402" in c["footprint"] else " 1206" if "1206" in c["footprint"] else ""
    add("SignalGen", 1, value + (size if ref[0] in "RC" else ""), p.get("MANUFACTURER_PART_NUMBER", "") or (value if ref[0] in "UP" else ""), p.get("MANUFACTURER_NAME", ""))

# bought-in modules and hardware that are on no board's list
EXTRA = [
    ("ESP32-S3-DevKitC-1-N8R8", "ESP32-S3-DevKitC-1-N8R8", 1, "one for the whole system"),
    ("1.0-1.2 mm solid tinned wire, or single pins", "", 1, "1 reel: mounting pins for the 1.3-1.5 mm holes"),
    ("2.54 mm male header strip, 40 pins", "", 6, "mounting pins for the 1.0 mm holes (Signal Generator, Howland, Boost)"),
    ("Battery: single-cell Li-ion pack, 3.7 V, 6 Ah or more, built-in protection", "e.g. SparkFun PRT-13856 or Adafruit 353", 2,
     "one per motherboard; MUST be 1S (4.2 V max) and rated 3 A continuous or more - confirm the discharge rating before buying"),
    ("Charger: single-cell Li-ion, 4.2 V, 1 A", "", 1, "match the charge current to the pack; do not use a multi-cell charger"),
    ("Dummy load resistor 2k 1% 0.5 W through-hole", "", 8, "bench testing and trimming"),
    ("Dummy load resistor 5k (4.99k) 1% 0.5 W through-hole", "", 8, "bench testing and trimming"),
]
SPARE_ICS = {"OPA462IDDA": 3, "OPA455IDDA": 3}
ONE_SPARE = {"SRR1280-102K", "XFL4020-222MEC", "EEUEE2C101S", "3296W-1-103LF", "2S7BE_0312S3U", "SC1634"}   # costly or bulky: one spare only

out = [["Part", "Manufacturer part number (example - check stock)", "Manufacturer", "Needed", "Suggested order", "Used on (per board x boards)", "Notes"]]
def order_qty(value, mpn, need):
    if mpn in SPARE_ICS:
        return need + SPARE_ICS[mpn]
    passive = mpn not in ONE_SPARE and re.match(r"^[\d.]+\s?(k|M|R|u|n|p|uF|nF|pF|K)\b|^\d+R|^0R|^0$|^\d+$", value) is not None and "module" not in value
    if passive:
        return int(math.ceil(need * 1.3 / 5.0) * 5)       # cheap parts: 30 % spare, rounded up to 5
    return need + (1 if need >= 2 else 0)                  # chips, inductors, connectors: one spare
for key, r in rows.items():
    need = sum(q * BOARDS[b] for b, q in r["per"].items())
    used = ", ".join("%s %dx%d" % (b, q, BOARDS[b]) for b, q in r["per"].items())
    out.append([r["value"], r["mpn"], r["maker"], need, order_qty(r["value"], r["mpn"], need), used, r["note"]])
for value, mpn, qty, note in EXTRA:
    out.append([value, mpn, "", qty, qty, "system", note])
body = sorted(out[1:], key=lambda r: (0 if r[5] == "system" else 1 if not re.match(r"^[\d.]", r[0]) else 2, r[0].lower()))
csv.writer(open("releases/Parts_Lists/Parts_Order_4_channels.csv", "w", newline="")).writerows([out[0]] + body)
print(len(body), "lines")
for r in body:
    if r[5] == "system" or not re.match(r"^[\d.]", r[0]):
        print("%3d (order %3d)  %-46s %-24s %s" % (r[3], r[4], r[0][:46], r[1][:24], r[5][:60]))
