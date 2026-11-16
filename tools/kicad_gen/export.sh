#!/bin/sh
# Write the release files for one board from its checked project: Gerber + drill ZIP,
# schematic and assembly PDFs, 1:1 drill template, renders, and the ERC/DRC reports.
#   sh tools/kicad_gen/export.sh <path/to/gen/design.py> [report-directory]   (after build.sh)
set -e
TOOLS=$(cd "$(dirname "$0")" && pwd)
DESIGN=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
KC=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
NAME=$(python3 "$TOOLS/common.py" "$DESIGN" PROJECT)
BOARD=$(python3 "$TOOLS/common.py" "$DESIGN" BOARD_DIR)
cd "$(python3 "$TOOLS/common.py" "$DESIGN" PROJECT_DIR)"
OUT=${2:-/tmp/kicad_gen_$NAME}
q() { grep -v -i 'fontconfig' || true; }
rm -rf fabrication preview
mkdir -p fabrication preview
"$KC" pcb export gerbers -o fabrication/ --subtract-soldermask \
    --layers F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts "$NAME.kicad_pcb" 2>&1 | q > /dev/null
"$KC" pcb export drill -o fabrication/ --format excellon --excellon-units mm --excellon-separate-th \
    --generate-map --map-format svg "$NAME.kicad_pcb" 2>&1 | q > /dev/null
rm -f "$BOARD/${NAME}_JLCPCB.zip"
(cd fabrication && zip -q -X "$BOARD/${NAME}_JLCPCB.zip" *.g* *.drl)
"$KC" sch export pdf -o "$BOARD/${NAME}_Schematic.pdf" "$NAME.kicad_sch" 2>&1 | q > /dev/null
"$KC" pcb export pdf -o "$BOARD/${NAME}_Assembly.pdf" --layers F.Fab,F.SilkS,Edge.Cuts \
    --mode-single --black-and-white "$NAME.kicad_pcb" 2>&1 | q > /dev/null
W=$(python3 "$TOOLS/common.py" "$DESIGN" W); H=$(python3 "$TOOLS/common.py" "$DESIGN" H)
PXW=3600; PXH=$(python3 -c "print(int(3600*$H/$W)+160)")
for side in top bottom; do
    "$KC" pcb render --side $side --width $PXW --height $PXH --zoom 0.95 \
        -o preview/${NAME}_$side.png "$NAME.kicad_pcb" 2>&1 | grep -i 'error' || true
done
cp "$OUT/DRC.json" "$BOARD/${NAME}_DRC.json"
cp "$OUT/ERC.json" "$BOARD/${NAME}_ERC.json"
ls -1 "$BOARD"
