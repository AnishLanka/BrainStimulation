#!/bin/sh
# Write the release files from the checked project: Gerbers + drill ZIP, schematic and
# assembly PDFs, renders, and copies of the ERC/DRC reports.
# Usage (from kicad/Peter_Work, after gen/build.sh):  sh gen/export.sh [report-directory]
set -e
cd "$(dirname "$0")/.."
KC=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
OUT=${1:-/tmp/motherboard_checks}
BOARD=../..
q() { grep -v -i 'fontconfig' || true; }
rm -rf fabrication preview
mkdir -p fabrication preview
"$KC" pcb export gerbers -o fabrication/ --subtract-soldermask \
    --layers F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts Motherboard_RevA.kicad_pcb 2>&1 | q > /dev/null
"$KC" pcb export drill -o fabrication/ --format excellon --excellon-units mm --excellon-separate-th \
    --generate-map --map-format svg Motherboard_RevA.kicad_pcb 2>&1 | q > /dev/null
rm -f "$BOARD/Motherboard_RevA_JLCPCB.zip"
(cd fabrication && zip -q -X "../$BOARD/Motherboard_RevA_JLCPCB.zip" *.g* *.drl)
"$KC" sch export pdf -o "$BOARD/Motherboard_RevA_Schematic.pdf" Motherboard_RevA.kicad_sch 2>&1 | q > /dev/null
"$KC" pcb export pdf -o "$BOARD/Motherboard_RevA_Assembly.pdf" --layers F.Fab,F.SilkS,Edge.Cuts \
    --mode-single --black-and-white Motherboard_RevA.kicad_pcb 2>&1 | q > /dev/null
for side in top bottom; do
    "$KC" pcb render --side $side --width 3600 --height 1500 --zoom 1.9 \
        -o preview/Motherboard_RevA_$side.png Motherboard_RevA.kicad_pcb 2>&1 | grep -i 'error' || true
done
cp "$OUT/DRC.json" "$BOARD/Release_DRC.json"
cp "$OUT/ERC.json" "$BOARD/Release_ERC.json"
ls -1 "$BOARD"
