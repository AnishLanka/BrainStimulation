#!/bin/sh
# Regenerate one board from its design file and run KiCad's checks.
#   sh tools/kicad_gen/build.sh <path/to/gen/design.py> [report-directory]
set -e
TOOLS=$(cd "$(dirname "$0")" && pwd)
DESIGN=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
KC=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
NAME=$(python3 "$TOOLS/common.py" "$DESIGN" PROJECT)
cd "$(python3 "$TOOLS/common.py" "$DESIGN" PROJECT_DIR)"
OUT=${2:-/tmp/kicad_gen_$NAME}
mkdir -p "$OUT"
: > "$OUT/solid_pads.txt"
q() { grep -v -i 'fontconfig\|wxApp\|Debug: ' || true; }

python3 "$TOOLS/gen_sch.py" "$DESIGN"
"$KC" sch upgrade --force "$NAME.kicad_sch" 2>&1 | q
"$KC" sch export netlist --format kicadxml -o "$OUT/netlist.xml" "$NAME.kicad_sch" 2>&1 | q

pcb() {
    "$PY" "$TOOLS/gen_pcb.py" "$DESIGN" "$OUT/netlist.xml" "$OUT/solid_pads.txt" > "$OUT/pcb.log" 2>&1 || true
    q < "$OUT/pcb.log"
    "$KC" pcb drc --refill-zones --save-board --schematic-parity --severity-all --format json \
        -o "$OUT/DRC.json" "$NAME.kicad_pcb" 2>&1 | q
}
pcb
# Pour pins whose thermal spokes are blocked get a solid pour connection, then rebuild once.
python3 "$TOOLS/report.py" "$OUT" starved > "$OUT/solid_pads.txt"
if [ -s "$OUT/solid_pads.txt" ]; then
    echo "solid pour connection for: $(tr '\n' ' ' < "$OUT/solid_pads.txt")"
    pcb
fi
"$KC" sch erc --severity-all --format json -o "$OUT/ERC.json" "$NAME.kicad_sch" 2>&1 | q
python3 "$TOOLS/report.py" "$OUT"
