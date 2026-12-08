# Motherboard Rev C — 2-channel integrator

The motherboard is the board everything else mounts on. The power boards, the Howland
boards and the Signal Generator are still separate PCBs; they are soldered onto this
board on pins, and its copper replaces the wires between them. It implements the
"How the hardware fits together" diagram from Prototype Demo 2 for two channels.

**Rev C (2026-11-16)** is Rev B with three changes: a driven output enable per channel,
the isolated 12 V module's footprint corrected, and the voltage-sense amplifier changed
from AMC1350 to AMC0330R. Do not build from any Gerbers named Rev B: the first set
(13 Nov, 253,720-byte ZIP) has the 12 V module colliding with a capacitor and no output
hold-off, and the later sets need the AMC1350, which cannot be bought until 2027.

Status: **designed and file-checked, not built, not powered.**
KiCad 10.0.8 reports 0 ERC findings, 0 DRC violations, 0 unconnected items and
0 schematic-parity issues (`Motherboard_RevC_ERC.json`, `Motherboard_RevC_DRC.json`).
Placement and routing were done by a script, so look the layout over in KiCad before ordering.

![Top view](kicad/Peter_Work/preview/Motherboard_RevC_top.png)

```
PRIMARY (battery ground)          | CHANNEL 1 (isolated)
 Battery -> fuse -> Buck-Boost CH1 -> [isolated 12 V] -> Boost -> Rail Splitter -> Howland -> electrodes
                 -> Buck-Boost CH2 -> [isolated 12 V] -> Boost -> Rail Splitter -> Howland -> electrodes
                 -> Buck-Boost LOGIC -> Signal Generator (primary side) and Pico 2 W
 Pico 2 W --SPI--> Signal Generator ==isolated==> command CH1 / CH2 -> Howland
 Pico 2 W --I2C--> 3-pin header -> ESP32-S3 dev kit (off the board)
                                  | CHANNEL 2 (isolated)
```

## What goes on it

One motherboard is two channels. Build a second identical board for channels 3 and 4.

| Position | Board or part | Qty | Notes |
|----------|---------------|-----|-------|
| M1, M2 | Buck-Boost RevB | 2 | One per channel, feeding only that channel's isolated 12 V module |
| M3 | Buck-Boost RevB | 1 | Logic supply: Signal Generator and Pico |
| U2, U3 | GAPTEC 2S7BE_0312S3U | 2 | Isolated 3.3 V → 12 V. Soldered directly to the motherboard; this part is each channel's isolation barrier |
| M4, M5 | Boost 79.7 V | 2 | |
| M6, M7 | Rail Splitter | 2 | |
| M10, M11 | **Howland Pump Rev B** | 2 | Rev B only (it has the output connector). See `boards/Howland_Pump/HowlandPump_RevB_README.md` |
| M9 | Signal Generator Rev C | 1 | J1/J2 on the primary side, J3 = channel 1, J4 = channel 2 |
| U1 | Raspberry Pi Pico 2 W | 1 | On two 1×20 sockets, USB at the left board edge |

It also carries the battery terminal, a fuse, two electrode terminals, the 200 Ω preload
on each 12 V output (kept from the existing design), bulk capacitors, the I2C header,
address links and test points, and per channel one isolated voltage-sense circuit
(see "Electrode voltage sense") and one output-enable circuit (see "Output enable"),
both added 2026-11-13. No ESP32, no monitor or ADC boards.

Three buck-boost boards are needed, not one, because each isolated 12 V module can draw
up to 0.75 A at 3.3 V, which is close to what one TPS63001 can deliver from a low battery.
Their 3.3 V outputs are separate nets on this board and must never be joined.

## Files

| File | Use |
|------|-----|
| `Motherboard_RevC_JLCPCB.zip` | Gerbers and drill files. Upload this to JLCPCB. |
| `Motherboard_RevC_Schematic.pdf` | Schematic (one sheet; nets are joined by label name). |
| `Motherboard_RevC_Assembly.pdf` | Top-side drawing at 1:1. Print at 100 % to check module fit. |
| `Motherboard_RevC_BOM.csv` | Parts list. MPNs are examples; verify before ordering. |
| `Motherboard_RevC_Netlist.json` | Every net and pin, machine-readable. |
| `kicad/Peter_Work/` | KiCad project, local libraries, `gen/design.py`, renders. |
| `older_versions/RevA_controller/` | The earlier controller-only board (ESP32 + two Picos). Superseded. |

**Order settings:** 2 layers, 243.84 × 180.34 mm, **1.6 mm** FR4, 1 oz copper, tented vias.
Minimum track 0.4 mm, clearance 0.3 mm (0.6 mm in the channel areas), smallest drill 0.4 mm.

## How the modules mount

- Each mounting position has the module's outline on the silkscreen and a plated hole
  under every module connector pin. The hole positions are read from each module's own
  KiCad PCB file when the board is generated.
- **Build the modules without their screw terminals and sockets.** Fit pins instead,
  pointing down, and solder them into the motherboard:
  - 1.0 mm holes (Boost, Howland, Signal Generator J1/J2): ordinary 0.64 mm square header pins.
  - 1.3–1.5 mm holes (Buck-Boost, Rail Splitter, Signal Generator J3/J4): single pins or
    1.0–1.2 mm solid wire.
- **Howland J4 (enable) is fitted as pins pointing down too**, like J1–J3. The motherboard
  drives it; the jumper position has moved to J7/J8 on the motherboard.
- Modules sit **component side up**. The hatched corner of each outline is the module's
  top-left corner as drawn in its own KiCad file. Every pin is labelled on the
  motherboard under the module (BAT+, 3V3, HV+, +40, MID, CMD …).
- Keep each module 2–3 mm above the motherboard (the header's plastic spacer does this).
- The Howland boards also sit on four M3 standoffs. Use nylon hardware: the holes are
  inside the isolated channel area.
- The Boost board is only held by pins on one edge. Two extra holes line up with the
  leads of its big capacitor C5: leave those leads long and solder them through the
  motherboard, or put a foam pad under the far end.
- The existing soldered boards have terminals and headers on the top side, so they need
  those removed before they can mount. New bare boards are easier.
- The module boards were ordered 0.4 mm thick. For boards that stand on pins, 1.6 mm is
  much sturdier; nothing in the design files requires 0.4 mm.

## Isolation

The board has three copper areas with a 5 mm copper-free gap between them, marked
"ISOLATION GAP" on the silkscreen:

- **Primary:** battery, the three 3.3 V rails, Pico, Signal Generator J1/J2.
- **Channel 1** and **Channel 2:** everything after each isolated 12 V module. These carry
  about 80 V between HV+ and HV−.

No net crosses a gap. The only parts that bridge it are the two GAPTEC modules, the
Signal Generator, the two AMC0330R amplifiers and the two enable optocouplers, which all
have their own isolation. A DRC rule in the project
(`Motherboard_RevC.kicad_dru`) fails the check if any copper of one area comes within
4 mm of another; the closest in this layout is 5.85 mm. Under the Signal Generator the
motherboard has no copper except around its own connectors.

`CHn_MID` is the channel's reference: Rail Splitter MID = Howland MID = Signal Generator
isolated ground = electrode return. Never connect it to another channel or to battery ground.

## Connectors and settings

| Ref | Label | Use |
|-----|-------|-----|
| J1 | BATTERY 2.8-4.2V | One protected Li-ion cell. Pin 1 (square pad, marked +) is positive. Put the power switch in the battery lead. |
| J5 / J6 | ELECTRODES CH1 / CH2 | Pin 1 = OUT (current output), pin 2 = MID (return). |
| J3 | I2C TO ESP32 | 1 GND, 2 SDA (ESP32 GPIO 8), 3 SCL (ESP32 GPIO 18). 4.7 kΩ pull-ups are on this board. |
| J4 | 3V3 AUX | Optional 3.3 V for the ESP32 dev kit. Use it from one motherboard only. |
| J7 / J8 | OUTPUT OFF CH1 / CH2 | Jumper cap fitted = that channel's output is off whatever the firmware does. Fit both while wiring. |
| R1–R3 | A0, A1, A2 | I2C address links on GP16–GP18, not fitted = 0. Each board takes two addresses, one per channel: all open = 0x50 and 0x51; fit R2 (A1) on the second board = 0x52 and 0x53. A0 is not used. |
| TP | VBAT, GND, 3V3 LOGIC, MID1, MID2, ISO 3V3 CH1/CH2 | Test points. ISO 3V3 is the Signal Generator's isolated DAC reference rail. |

Pico 2 W pins, matching `firmware/RP2040_DDS_FW/dds_state.h` (address pins moved there on 2026-11-13):

| GPIO | Function | GPIO | Function |
|------|----------|------|----------|
| 2, 3 | SPI SCLK, MOSI → Signal Generator | 6, 7 and 20, 21 | I2C SDA, SCL → J3. Two slaves on the same bus: GP6/7 is channel 1, GP20/21 is channel 2 |
| 4, 5 | CS channel 1 (J1), CS channel 2 (J2) | 16, 17, 18 | Address links A0–A2 (4.7 kΩ pull-downs) |
| 8, 9 | Fault from channel 1, channel 2 | 26, 27 | Electrode voltage sense, channel 1 and 2 (ADC0, ADC1) |
| 0, 14 | **Output enable, channel 1 and 2** (high = on) | 1, 15, 28 | Not connected (1 and 15 are the firmware's DUMMY_EN placeholders) |

The Pico is powered from the logic 3.3 V rail through a Schottky diode (D1) into VSYS.
The diode stops USB 5 V reaching the 3.3 V rail when the Pico is plugged into a computer.

## Electrode voltage sense

Each channel has a divider across its electrode terminals (1 MΩ / 30 kΩ, 0.1 %) feeding an
AMC0330R isolation amplifier (U4, U5) that bridges the isolation gap like the GAPTEC
modules do. Its output goes through a 1 kΩ / 1 nF filter to a Pico ADC pin:

    ADC volts = 1.65 + 0.03755 × electrode volts     (0 V → 1.65 V, ±30 V → 2.78 / 0.52 V)

The reading is linear to ±34 V at the electrodes and clips near ±44 V. Pin 6 of the
amplifier (REFIN) is tied to the Pico's 3.3 V, which is also the Pico's ADC reference,
so the reading does not move with that supply.

The Pico knows the current it commands, so voltage ÷ current gives impedance, and a
voltage far above what that current should produce means an electrode is off. The divider
draws about 29 µA at 30 V (0.6 % of 5 mA). The amplifier's channel-side supply comes from
the Signal Generator's isolated 3.3 V through a 4.7 Ω / 1 µF filter; that rail is also the
DAC reference, so check on the bench that the waveform noise has not increased.

**Changed 2026-11-16:** the board was first drawn for an AMC1350 (±5 V input, 150 kΩ
divider). That chip was out of stock at DigiKey, Mouser and TI until 2027, so U4 / U5 are
now AMC0330RDWVR: same package, but pin 6 is a reference input instead of an output, and
the input range is ±1 V. The firmware constant in `firmware/RP2040_DDS_FW/vsense.h`
changed with it. One loss: if a channel's isolated supply is missing, the AMC0330R output
sits at 1.65 V, the same as 0 V at the electrodes, so the firmware can no longer tell a
dead channel supply from a quiet one. A board from the earlier Gerbers (before this date)
cannot take the AMC0330R without a wire from pin 6 to pin 8.

Figures are from the AMC0330R datasheet (SBASAS2, July 2025). Not built or measured.

## Output enable

The DAC on the Signal Generator powers up at zero code, which this circuit turns into a
full negative command. Without a hold-off, the Howland would drive up to −5 mA into the
electrodes from power-up until firmware writes mid-scale. Each channel therefore has:

```
Pico GP0 (CH1) / GP14 (CH2) -> 470 R -> optocoupler LED                     primary side
ISO 3V3 -> optocoupler transistor -> E/D pin of the OPA462 (Howland J4.1)    channel side
                                     E/D -> 10 k || 10 nF -> MID
```

- **Pin low or floating, Pico in reset, unplugged or unprogrammed:** LED off. The 10 kΩ
  holds E/D at MID (about 10 mV; the OPA462 disables below 0.35 V) and the output stage is off.
- **Pin high:** E/D sits about 3.1 V above MID (the OPA462 needs 2.5 V and allows 5.5 V)
  and the output is on.
- **J7 / J8 jumper fitted:** E/D is shorted to MID. Output off regardless of firmware.
- The firmware already sequences this with no change: it holds the pin low at start-up,
  raises it only after the DAC is confirmed at zero amplitude, and lowers it when a
  channel stops.

Limits:

- "Off" means the amplifier's output stage is disabled (about 160 kΩ). It is **not a
  disconnect**. The feedback resistors still link the command input to the electrodes, so
  with the DAC at full negative command roughly 15–25 µA can still flow (3.3 V through
  about 200 kΩ). Only a relay in series with the electrodes is a true disconnect, and
  there is none on this board.
- The enable needs the Signal Generator's isolated 3.3 V. Without that rail the output stays off.
- The thresholds come from the OPA462 datasheet, which gives two slightly different sets;
  the design meets the stricter one. Not measured.

## What this board does not solve

1. **Disabled is not disconnected.** See the limits under "Output enable".
2. **Disconnect alert and impedance are written but untested on hardware.** See "ELECTRODE
   SENSE" in `docs/Firmware.md`. Thresholds need tuning on the bench.
3. **No battery charger or protection**, and the battery is not selected. Two channels can
   draw about 2.4 A from a cell at 2.8 V.
4. **The 200 Ω preloads burn 0.72 W per channel.** Once the boost is running it probably
   provides enough load on its own; measure the 12 V rail with the preload removed
   before deciding.
5. **Size.** 244 × 180 mm for two channels. This is a bench build, not the phone-size device.
6. **Firmware is untested on hardware.** The Pico now streams both channels (written
   2026-11-13, host tests pass), but none of it has been compiled for the chip or run.

## Fit check

`python3 tools/kicad_gen/fit_check.py` compares every mounting hole on this board with
the module boards as they will be manufactured: it reads each module's order ZIP (Gerber
outline and drill files) and checks position (within 0.05 mm), hole size and outline size.
Result for this release: all 48 holes on the five module types line up
(`Motherboard_RevC_FitCheck.json`). Run it again whenever a module's order ZIP changes.

It cannot check parts that are not PCBs: the GAPTEC modules, the Pico and the screw
terminals use footprints drawn from their datasheets or KiCad's library.

## Check before ordering

- Print `Motherboard_RevC_Assembly.pdf` at 100 % and lay each module on its outline; the
  holes must line up with the module's connector holes.
- Order Howland Rev B at the same time. Rev A cannot mount: it has no output connector.
- GAPTEC modules: the footprint was compared with the datasheet (2S7BE_3U, Rev. 2023-1.2).
  Pins 1, 2, 5, 7 and the 2.54 mm pitch match, and the hole pattern is asymmetric, so the
  part cannot be inserted backwards. The first footprint drew the body on the wrong side
  of the pin row. It is corrected (body 4.75 mm towards the bottom of the board as drawn,
  printed face that way) and C6 / C8 were moved clear. 4.75 mm is kept free on both sides
  in case a real part differs; hold one against the board before soldering. Pin 1 (+IN)
  is the square pad; +IN / −IN have no silkscreen text.
- Pico: KiCad's library footprint; pin 1 and the USB end are at the left board edge and
  the pin rows are not mirrored (checked from the pad positions).
- Screw terminals J1, J5, J6: by the footprint's rotation the wire entry faces the nearest
  board edge. Glance at KiCad's 3D view to confirm.
- BOM part numbers are examples, not checked for stock.

## First power-up

1. Motherboard alone, no modules: check there is no continuity across either isolation gap.
2. Fit M3 (logic buck-boost) only. Power J1 from a bench supply at 3.7 V limited to 0.3 A.
   Check 3.3 V at TP "3V3 LOGIC".
3. Add the Pico, then the Signal Generator. Check its outputs sit at 0 V once firmware runs.
4. Add M1, U2 and the Boost for channel 1 (raise the limit to 1.5 A). Check about 12 V
   after U2 and about 80 V HV+ to HV−. Then the Rail Splitter: ±40 V about MID1.
5. Add the Howland with the J7 jumper fitted (output off) and a 2 kΩ load on J5. Remove
   the jumper with the Pico idle: E/D (J7 pin 1) must stay at MID and no current may flow.
   Then command a small current: E/D should rise to about 3.1 V. Trim RV1 as described in
   the Howland Rev B README.
6. Repeat for channel 2.

## Changing the design

`kicad/Peter_Work/gen/design.py` is the single source: parts, nets, positions and the
isolation areas. Edit it, then from the repository root run

```sh
sh tools/kicad_gen/build.sh  boards/Motherboard/kicad/Peter_Work/gen/design.py   # schematic, PCB, routing, ERC, DRC
sh tools/kicad_gen/export.sh boards/Motherboard/kicad/Peter_Work/gen/design.py   # Gerbers, PDFs, renders
```

If a module board's connectors move, rebuild: the mounting holes follow the module's
PCB file. Rebuild Howland Rev B first if it changed. The scripts expect KiCad 10 in
`/Applications/KiCad`. Hand edits made in KiCad are overwritten by the next build.
