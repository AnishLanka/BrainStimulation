#!/bin/sh
# Regenerate the Motherboard project from gen/design.py and run KiCad's checks.
# Usage (from kicad/Peter_Work):  sh gen/build.sh [report-directory]
set -e
cd "$(dirname "$0")/.."
KC=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
OUT=${1:-/tmp/motherboard_checks}
mkdir -p "$OUT"
: > "$OUT/solid_pads.txt"
q() { grep -v -i 'fontconfig\|wxApp' || true; }

python3 gen/gen_sch.py
"$KC" sch upgrade --force Motherboard_RevA.kicad_sch 2>&1 | q
"$KC" sch export netlist --format kicadxml -o "$OUT/netlist.xml" Motherboard_RevA.kicad_sch 2>&1 | q

pcb() {
    "$PY" gen/gen_pcb.py "$OUT/netlist.xml" "$OUT/solid_pads.txt" > "$OUT/pcb.log" 2>&1 || true
    q < "$OUT/pcb.log"
    "$KC" pcb drc --refill-zones --save-board --schematic-parity --severity-all --format json \
        -o "$OUT/DRC.json" Motherboard_RevA.kicad_pcb 2>&1 | q
}
pcb
# Ground pins whose thermal spokes are blocked get a solid pour connection, then rebuild once.
python3 gen/report.py "$OUT" starved > "$OUT/solid_pads.txt"
if [ -s "$OUT/solid_pads.txt" ]; then
    echo "solid pour connection for: $(tr '\n' ' ' < "$OUT/solid_pads.txt")"
    pcb
fi
"$KC" sch erc --severity-all --format json -o "$OUT/ERC.json" Motherboard_RevA.kicad_sch 2>&1 | q
python3 gen/report.py "$OUT"
