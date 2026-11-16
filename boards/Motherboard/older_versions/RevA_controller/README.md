# Motherboard Rev A (controller-only) — superseded

> **Superseded by Motherboard Rev B** (`boards/Motherboard/README.md`), which carries the power
> boards, Howland boards and Signal Generator. Rev A only carried the ESP32 and two Picos and
> was never ordered. Kept for reference; paths below are relative to this folder.

The controller board: it carries the ESP32-S3 and two Raspberry Pi Pico 2 W waveform
(DDS) cards, and replaces the hand-wired jumpers between them, the Signal Generator
boards and the ADC boards with keyed, labelled connectors.

Status: **designed and file-checked, not ordered, not built, not powered.**
KiCad 10.0.8 reports 0 ERC findings, 0 DRC violations, 0 unconnected items and
0 schematic-parity issues (`Release_ERC.json`, `Release_DRC.json`). The layout was
placed and routed by a script, so open it in KiCad and look it over before ordering.

![Top view](kicad/Peter_Work/preview/Motherboard_RevA_top.png)

## What it does and does not do

```
 Phone ──BLE──► ESP32-S3 ──I2C──► Pico A ──SPI──► SignalGen A (J1 = CH1, J2 = CH2)
                DevKitC            0x50   └─────► ADC board CH1, ADC board CH2
                   │
                   ├──I2C───────► Pico B ──SPI──► SignalGen B (J1 = CH3, J2 = CH4)
                   │               0x52   └─────► ADC board CH3, ADC board CH4
                   ├── OLED, soft-stop button, supply sense
                   └── HV enable drives x4, LV enable x4, spare GPIO
```

- Every net on this board is on the **primary side** (ground = SYS_GND = HOST_GND).
  The isolation barriers stay where they are: the ISOW7741 on the Signal Generator
  and the isolators on the ADC board. Never connect a channel MID or HV net here.
- It does **not** carry channel power or analog signals. Boost → Rail Splitter →
  Howland → Channel Monitor are still cabled per `docs/RevC_Release/Wiring_Map.json`.
- It passes the two 3.3 V banks from the Shared Power Adapter through to the two
  Signal Generator boards, so each Signal Generator needs only its 7-wire cables.

## Files

| File | Use |
|------|-----|
| `Motherboard_RevA_JLCPCB.zip` | Gerbers and drill files. Upload this to JLCPCB. |
| `Motherboard_RevA_Schematic.pdf` | Schematic (one A1 sheet; nets are joined by label name). |
| `Motherboard_RevA_Assembly.pdf` | Assembly drawing with every reference designator. |
| `Motherboard_BOM.csv` | Parts list. MPNs are examples; verify before ordering. |
| `Motherboard_Netlist.json` | Every net and pin, machine-readable. |
| `kicad/Peter_Work/` | KiCad project, local libraries, `gen/` scripts, renders. |

**Order settings:** 2 layers, 203.2 × 78.74 mm, **1.6 mm** FR4, 1 oz copper, tented
vias. This is deliberately not the 0.4 mm used by the other Rev C boards: the sockets
and connectors need a stiff board. Minimum track 0.25 mm, clearance 0.2 mm, drill 0.4 mm.

## Connectors

All cables to other boards are straight 1:1 (pin 1 to pin 1). Pin 1 is the square pad
and has a `1` on the silkscreen; power inputs have a `+`. Check both before plugging in.

| Ref | Silk label | Goes to | Pins |
|-----|-----------|---------|------|
| J1 | 5V IN | Regulated 5 V bench source (same one as the Shared Power Adapter) | 1 +5 V, 2 GND |
| J2 | PWR SW | Jumper cap, or a switch | In series with J1 after the fuse |
| J3 / J4 | 3V3 BANK A / B IN | Shared Power Adapter J2 / J3 | 1 +3.3 V, 2 GND |
| J5 / J9 | SG A / B J1 | SignalGen A / B header J1 | 1 n/c, 2 3.3 V bank, 3 GND, 4 SCLK, 5 MOSI, 6 CS, 7 FLT |
| J6 / J10 | SG A / B J2 | SignalGen A / B header J2 | 1 n/c, 2 3.3 V bank, 3 GND, 4 n/c, 5 n/c, 6 CS, 7 FLT |
| J7, J8, J11, J12 | ADC CH1 – CH4 | That channel's ADC board J201 | 1 3.3 V, 2 GND, 3 RUN, 4 ARM, 5 HEARTBEAT, 6 FAULT_OK, 7 UART TX, 8 UART RX |
| J13 | OLED | SSD1306 I2C display | GND, VCC, SCL, SDA (JP2/JP3 swap pins 1 and 2) |
| J14 | SOFT STOP | External button to GND, in parallel with SW1 | 1 signal, 2 GND |
| J15 | HV EN | Future per-channel HV switch (opto LED) | Odd pins: channel 1–4 drive. Even pins: GND |
| J16 | LV EN | Breakout of the four LV-enable GPIOs | 1 3.3 V, 2–5 LV1–LV4, 6 GND |
| J17 | EXPANSION | Spare ESP32 GPIO | 3.3 V, GND, IO2, 15, 21, 38, 39, 40, 41, 42, 47, 48, 5 V, GND |
| J18 | VBAT SENSE | Battery + sense wire, 13 V max | 1 VBAT, 2 GND |
| J19 | DDS I2C EXT | I2C bus for a scope or an extra card | 3.3 V, GND, SCL, SDA |
| J20 / J21 | DBG A / B | Pico debug UART | 1 GP0 (TX), 2 GP1 (RX), 3 GND |
| J22 | SENSE SEL | Jumper cap | 1-2: measure the 5 V rail. 2-3: measure VBAT |

SCLK and MOSI are not wired on the J2 ports because the Signal Generator joins J1 and
J2 on its own copper. The Signal Generator's pin 1 (legacy VBUS) is left open on both.

## Pin assignments

**ESP32-S3-DevKitC-1** (socket U1). Existing firmware pins are unchanged.

| GPIO | Function | GPIO | Function |
|------|----------|------|----------|
| 4, 5, 6, 7 | LV enable CH1–4 | 10, 11, 12, 13 | **HV enable CH1–4 (new)** |
| 8 / 18 | DDS I2C SDA / SCL (2.2 kΩ pull-ups fitted) | 14 | DDS alert, active low (new, reserved) |
| 16 / 17 | OLED SDA / SCL | 9 | Soft stop (10 kΩ pull-up, 100 nF) |
| 1 | Supply sense (33 kΩ / 10 kΩ divider) | others | J17 expansion, or not connected |

**Pico 2 W** (sockets U2 = slot A, U3 = slot B). GP2–GP9 and GP26–28 match
`firmware/RP2040_DDS_FW/dds_state.h`; the rest are new.

| GPIO | Function | GPIO | Function |
|------|----------|------|----------|
| 0, 1 | Debug UART header | 10, 11 | RUN, ARM (first channel's ADC board) |
| 2, 3 | SPI SCLK, MOSI (33 Ω series) | 12, 13 | UART0 TX, RX (first channel) |
| 4, 5 | CS for J1, CS for J2 (33 Ω series) | 14, 15 | HEARTBEAT, FAULT_OK (first channel) |
| 6, 7 | I2C SDA, SCL to the ESP32 | 16, 17, 18, 19 | RUN, ARM, HEARTBEAT, FAULT_OK (second channel) |
| 8, 9 | FLT from J1, FLT from J2 | 20, 21 | UART1 TX, RX (second channel) |
| 26, 27, 28 | I2C address straps | 22 | DDS alert to the ESP32 (open drain) |

"First channel" is CH1 on slot A and CH3 on slot B; "second" is CH2 and CH4.

## Power

- J1 → F1 (1.1 A resettable fuse) → J2 → +5 V rail. Each module is fed through its
  own Schottky diode (D1–D3), so plugging USB into a module cannot back-feed the rail
  and you can flash with the motherboard powered. The diode costs about 0.4 V.
- The ESP32's own 3.3 V output powers the OLED and pull-ups. Each Pico's 3.3 V output
  powers the host side of its two ADC boards.
- `SG_3V3_A` and `SG_3V3_B` are separate supplies that only pass through. Do not join
  them to each other or to any other 3.3 V rail.

## Jumpers and defaults

| Jumper | Default | Meaning |
|--------|---------|---------|
| JP2, JP3 | OLED order GND, VCC, SCL, SDA | Cut and re-bridge both for a VCC, GND, SCL, SDA module |
| JP4–JP6 (slot A) | All open → address 0x50 | Bridge to set address bits 0, 1, 2 |
| JP8–JP10 (slot B) | JP9 bridged → address 0x52 | Same for slot B |
| JP7, JP11 | Open | Bridged: the ESP32's LV enable (CH1 / CH3) drives that Pico's RUN pin |
| J22 | Fit a cap on 1-2 | Supply sense measures the 5 V rail |

4.7 kΩ pull-downs are fitted on the address pins because the Pico 2's RP2350 (A2
stepping, erratum E9) cannot reliably hold a floating input low with its internal
pull-down, which is what the firmware's address read relies on.

Leave JP7 and JP11 open unless you have tested the consequence: a hard reset stops
the waveform instantly and leaves the DAC8830 at its last code until the Pico reboots.

## What is still missing

1. **Nothing receives the HV enable signals yet.** No Rev C board has an HV enable
   input. J15 is ready to drive an opto-isolated switch (about 6 mA into an LED;
   reset, power-off or an unplugged cable all mean HV off), but that switch has to be
   designed, for example a photorelay in series with each channel's isolated 12 V feed.
2. **Firmware changes** (none are made yet):
   - `main/gpio_pins.h`: `PIN_CHn_HV_DISABLE` = 10, 11, 12, 13 and `CH_HV_OFF_LEVEL` = 0
     (low = HV off). Leave `CH_HV_CONTROL_CONFIRMED` at 0 until measured on hardware.
   - `main/battery_monitor.c` still has the 3S thresholds (critical below 9.9 V). On a
     5 V supply the ESP32 will report a critical battery at boot until these change.
   - Four channels need the Pico to stream both of a board's channels, and a way to
     address two channels on one Pico. Today's firmware gives two channels: CH1 on
     slot A (0x50) and CH3 on slot B (0x52).
   - The RUN / ARM / HEARTBEAT handshake with the ADC boards belongs to the Pico (pins
     above). The ESP32 does not have enough free pins or UARTs for four channels.
3. **Battery, charger and protection** are still unselected. This board runs from the
   regulated 5 V bench source.

## Check before ordering and at first power-up

- **DevKitC row spacing.** U1's rows are 22.86 mm apart, taken from Espressif's own
  drawing for the ESP32-S3-DevKitC-1 v1.1. A second right-hand row at 25.40 mm is
  provided for clone boards. Measure your board and solder the socket in the matching row.
- **OLED pin order.** Compare your module with the silkscreen before plugging it in.
  The space below J13 fits a 0.96" module; use a cable for anything larger.
- **First power-up:** no modules fitted, 5 V current-limited to 0.2 A. Check +5 V at
  TP +5V, then about 4.6 V on each module supply pin. Fit the ESP32 and check 3.3 V at
  TP +3V3. Fit the Picos. Only then connect cables to other boards, one at a time.
- D7's reference is not on the silkscreen (no room); it is the third HV LED, labelled HV3.

## Changing the design

`kicad/Peter_Work/gen/design.py` is the single source: parts, nets and positions.
Edit it, then from `kicad/Peter_Work` run `sh gen/build.sh` (regenerates the schematic
and PCB, routes, and runs ERC and DRC) and `sh gen/export.sh` (rewrites the release
files). The scripts expect KiCad 10 in `/Applications/KiCad`. Hand edits made in KiCad
are overwritten by the next build, so either change `design.py` or stop using the scripts.
