# Howland Pump Rev B

Same circuit, outline (56 × 70 mm) and J1 / J2 positions as Anish's board. Rev B adds
the balance trimmer, an output connector and the fixes below so the board can mount on
Motherboard Rev C. Anish's files in `kicad/Anish_Work/` are untouched; Rev B is in
`kicad/Peter_Work/`.

Status: **designed and file-checked, not ordered, not built.** KiCad 10.0.8 reports
0 ERC findings, 0 DRC violations, 0 unconnected items, 0 schematic-parity issues.

![Top view](kicad/Peter_Work/preview/HowlandPump_RevB_top.png)

## Why Rev A misbehaved on the bench

For a constant current, the feedback chain from the output back to the + input
(R2, R7–R12) must equal R1 minus the sense resistance: 100 kΩ − 500 Ω = 99.5 kΩ.
Rev A's chain is 95.5 kΩ. Being 4 kΩ short gives the stage a negative output resistance
of about −24 kΩ. Into a 2 kΩ load that is stable, which is why the simulation works.
With no load, or anything above about 24 kΩ, it latches and flips rail to rail like a
Schmitt trigger. The demo photo shows the output taken from the unpopulated load-resistor
pads, so a rail-to-rail swing is what this predicts if only a scope probe was connected.

To confirm on the existing board: put 2 kΩ across the output and retest.

Also check under U1 on the Rev A board. Its footprint runs the pin pads to within
0.15 mm of the thermal pad, which is tied to −40 V, so a hidden solder bridge is possible.
With power off, measure resistance from each pin to −40 V.

## Changes from Rev A

| Change | Parts | Reason |
|--------|-------|--------|
| Balance trimmer | RV1 10 kΩ 25-turn added, R11 20 k → 18 k | Chain now adjusts 93.5–103.5 kΩ, so it can be set exactly, with 1 % parts |
| Output connector | J3 (pin 1 OUT, pin 2 MID) | Rev A had none; the output was only reachable at the load-resistor pads |
| 5 mA full scale | R4 200 → 330 Ω, R13 300 → 330 Ω | ±3.3 V command now gives ±5.0 mA instead of ±6.6 mA, so 5 mA is the hardware ceiling |
| Feedback compensation | C4 10 pF across R5 | Rev A had nothing stabilising the feedback loop (C1 is on the enable pin) |
| Enable header | J4 (pin 1 E/D, pin 2 MID) | Jumper fitted = output off. Open = on. Use it while wiring |
| Local bypass | C5, C6 1 µF 100 V at the op amp | Rev A's only bypass capacitors were 30 mm from the chip |
| Op-amp footprint | TI's standard PowerPAD land pattern | 0.62 mm between pin pads and thermal pad instead of 0.15 mm |
| Mounting holes | 4 × M3 at the corners | Standoffs onto the motherboard |
| Precision parts | R1, R5, R6 specified 0.1 % | These three set the balance and the gain |

Unchanged: OPA462, ±40 V rails, R1 / R5 / R6 100 kΩ, R12 30 kΩ, the five 9.1 kΩ
resistors, C1–C3, the DNP test load Rload1, and the positions of J1 and J2.

**As built (decided 2026-11-29): R4 = R13 = 300 Ω**, because the lab kit has no 330 Ω.
Full command then gives ±5.5 mA, so 5 mA is no longer the hardware ceiling. The Pico
firmware is set for this (`HOWLAND_SENSE_OHM 600` in `firmware/RP2040_DDS_FW/dds_state.h`)
and scales the command so the delivered current still matches the request and stops at
5 mA. If a board is built with 330 Ω, set that constant to 660 and rebuild; the
resistors and the constant must agree on every board one Pico drives.

**R11 may be 20 kΩ instead of 18 kΩ** (the kit has no 18 kΩ). The chain then adjusts
95.5–105.5 kΩ and the 99.4 kΩ target sits at about 3.9 kΩ on RV1, roughly 10 turns from
the low end. Do not use 15 kΩ or 22 kΩ: the target falls too close to an end of travel.

To keep the Rev A scale (2.0 mA/V, 6.6 mA at full command), fit R13 = 300 Ω and
R4 = 200 Ω. The trimmer range covers both.

## Setting the trimmer (once per board)

1. Fit the J4 jumper, connect ±40 V, MID and the command input, then remove the jumper.
2. Connect a 2 kΩ load to J3. Command a steady current, about 2 mA, and measure it.
3. Swap to a 5 kΩ load without changing the command. Measure again.
4. Turn RV1 and repeat until both readings match. If the current rises with the larger
   load, the chain resistance is too low.

Expect the correct setting near the middle of RV1's travel (about 99.3 kΩ for the chain).

## Connectors

| Ref | Pins | Notes |
|-----|------|-------|
| J1 | 1 +40 V, 2 MID, 3 −40 V | Same position as Rev A |
| J2 | 1 CMD (±3.3 V), 2 MID | Same position as Rev A |
| J3 | 1 OUT, 2 MID | New. Electrode output |
| J4 | 1 E/D, 2 MID | New. On the bench: jumper fitted = output off. On the motherboard: fitted as pins and driven by the motherboard's enable circuit |

For the motherboard, fit J1–J4 as pins pointing down. The motherboard holds E/D low
(output off) until the Pico enables it, and its J7 / J8 take the jumper instead. The
Howland board itself did not change for this.

## Files

`HowlandPump_RevB_JLCPCB.zip` (upload to JLCPCB: 2 layers, 56 × 70 mm, 1.6 mm, 1 oz),
`HowlandPump_RevB_Schematic.pdf`, `HowlandPump_RevB_Assembly.pdf`,
`HowlandPump_RevB_BOM.csv`, `HowlandPump_RevB_Netlist.json`, and the ERC / DRC reports.
The design source is `kicad/Peter_Work/gen/design.py`; rebuild with
`sh tools/kicad_gen/build.sh boards/Howland_Pump/kicad/Peter_Work/gen/design.py`.

## Not verified

No powered test. The compensation value (C4) and the enable behaviour of J4 are taken
from the OPA462 datasheet, not from measurement. Check stability on a scope at 30 kHz
into 2 kΩ and 5 kΩ, and try 4.7–22 pF for C4 if it rings.
