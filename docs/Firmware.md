# BrainStimulation Firmware — Phase 1

Written by Peter Zhao. Source: [`firmware/`](../firmware/).
Detailed handoff and wire contract: [`firmware/ESP32_S3_Brainstim_FW/docs/phase1.md`](../firmware/ESP32_S3_Brainstim_FW/docs/phase1.md)
— that file is the source of truth; this page summarizes it.

**Status: nothing has been flashed, scoped or tested on the analog hardware.**
On 2026-10-30 the DDS card firmware was retargeted from AD5662 / XIAO RP2040 to
the **DAC8830 on a Raspberry Pi Pico 2 W**, matching the Signal Generator Rev C
board. That retarget is source-reviewed only: the machine it was done on had no
Pico SDK or wasm toolchain, so neither the target build nor the host simulations
have been re-run since. Stimulation is blocked in firmware until the HV control
pins are assigned (see [TODOs](#open-todos)).

## ARCHITECTURE

```
 Phone / Chrome ──BLE (Nordic UART, text)──► ESP32-S3 controller ──I2C0 100 kHz──► up to 4 × Pico 2 W DDS cards
 mobile/ app                                  firmware/ESP32_S3_Brainstim_FW        firmware/RP2040_DDS_FW (historical name)
 web/ble_test.html                            · BLE command parser                   addr 0x50–0x53
                                              · 4-channel FSM, soft stop             · DMA-paced SPI → DAC8830 (Rev C board)
                                              · LV/HV rail sequencing                · 312.5 kS/s waveform tables
                                              · OLED status (I2C1)                   · current ramp ≤ 95 µA/s
                                              · battery ADC                          · OUT/DUMMY PhotoMOS sequencing
```

One DDS card streams one stimulation channel (channel 1, J1/J3 of the Rev C
signal board; the board's second DAC on J2 is written to midpoint at boot and
otherwise idle). The ESP32 discovers cards at boot; missing slots are reported
`NOT_PRESENT`. Hot-plug is not supported.

| Project | Target | Toolchain | Main files |
|---|---|---|---|
| `ESP32_S3_Brainstim_FW` | ESP32-S3-DevKitC-1-N8R8 | ESP-IDF 5.4, NimBLE | `main/main.c`, `fsm.c`, `i2c_dds_master.c`, `gpio_pins.h` |
| `RP2040_DDS_FW` | Raspberry Pi Pico 2 W (RP2350, `PICO_BOARD pico2_w`) + DAC8830 | Pico SDK 2.2.0, Arm GNU 14.2 | `main.c`, `spi_dac.c`, `dac_sync.pio`, `i2c_slave.c`, `dds_state.h` |
| `mobile/` | Android (Capacitor 8) | Node ≥ 22, TypeScript | `src/`, `scripts/build.mjs` |
| `web/` | Chrome desktop (Web Bluetooth) | esbuild | `ble_test.html`, `controller.ts` |

## LIMITS

| Parameter | Value | Defined in |
|---|---|---|
| Frequency | 500 Hz – 30 kHz | `gpio_pins.h`, `dds_state.h` |
| Peak current | 0 – 5.000 mA | same |
| Ramp rate | ~94.9 µA/s (52.7 s to 5 mA), both directions | `dds_state.h` |
| Howland sense resistance | `HOWLAND_SENSE_OHM` 600 (R4 + R13 = 300 + 300 Ω as built; 660 for the 330 Ω design). Sets the DAC scale: 5 mA is 90.9 % of full DAC swing, and the 5 mA limit is enforced in firmware | `dds_state.h` |
| Sample rate | 312,500 S/s (10.4 samples per 30 kHz cycle) | `dds_state.h` |
| Waveforms | sine, square, triangle, sawtooth | |
| Command timeout | 3 s without a command or GET_STATUS → ramp down, latch fault | both |
| Shutdown confirm | 65 s, then FAULT latched (rails stay up, retries continue) | `gpio_pins.h` |

Limits are enforced by `_Static_assert`s at compile time and range-checked on
both the ESP32 (rejects) and RP2040 (clamps). Current values are computed
setpoints, **not measurements**.

## BLE COMMANDS

Device name `R2D2`, Nordic UART Service. Write text to RX, responses arrive as
TX notifications. Several `DDS …` commands may be sent in one packet.
Channels are numbered `0`–`3`; `ALL` broadcasts to every present card.

| Command | Example | Response |
|---|---|---|
| `DDS <ch> FREQ <Hz>` | `DDS 0 FREQ 1000` | `DDS OK S0 FREQ=1000.000` |
| `DDS <ch> WAVE <name>` | `DDS ALL WAVE SINE` | `DDS OK ALL WAVE=SINE` |
| `DDS <ch> AMP <mA>` | `DDS 1 AMP 2.5` | `DDS OK S1 AMP=2.500` |
| `DDS <ch> ON` | `DDS 0 ON` | `DDS OK S0 ON` |
| `DDS <ch> OFF` | `DDS 0 OFF` | `DDS OK S0 OFF` |
| `DDS <ch> STATUS` | `DDS 0 STATUS` | `DDS S0 FREQ=… WAVE=… AMP=… STATE=… CURRENT=… OUT=… DUMMY=…` |

Errors start with `DDS ERR`. After a soft stop, BLE disconnect, battery-critical
or channel fault, only `OFF` and `STATUS` are accepted until the device is
restarted. Anything without a `DDS ` prefix is echoed back (`ECHO: …`).

> `BLE_TEST_NO_SECURITY` is currently **1** in `main/main.c` (no pairing, for Chrome
> desktop testing). Set it to 0 for the Android build with encryption.

## ESP32 ↔ RP2040 I2C PROTOCOL (v2)

100 kHz, addresses `0x50`–`0x53` (the Pico reads its address from GPIO 16–18).

| ID | Command | Payload |
|---|---|---|
| `0x01` | SET_FREQ | frequency |
| `0x02` | SET_WAVEFORM | 0 sine, 1 square, 2 triangle, 3 sawtooth |
| `0x03` | SET_AMPLITUDE | peak µA |
| `0x04` | SET_ENABLE | 0/1 |
| `0x05` | SET_ALL | 9 bytes total incl. command |
| `0x06` | GET_STATUS | repeated START, read **19 bytes** (below) |
| `0xFF` | RESET | ramp down; clears latched fault once OFF |

GET_STATUS reply, little-endian:

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | frequency, mHz |
| 4 | 2 | requested amplitude, µA |
| 6 | 1 | waveform |
| 7 | 1 | enable intent |
| 8 | 1 | faults: 1 comm timeout, 2 stream, 4 watchdog reboot, 8 isolated supply EN/FLT, 16 electrode disconnected / over-voltage, 32 electrode-voltage sense has no signal (16 and 32 new 2026-11-13; the ESP32 treats any nonzero byte as a fault) |
| 9 | 1 | protocol version = 3 |
| 10 | 1 | state: 0 OFF, 1 PRECHARGE, 2 CONNECT, 3 RAMP_UP, 4 ACTIVE, 5 RAMP_DOWN, 6 DISCONNECT |
| 11 | 2 | applied amplitude, µA (rounded up) |
| 13 | 1 | bit 0 OUT_EN, bit 1 DUMMY_EN |
| 14 | 2 | electrode peak voltage, mV, streamed channel (`0xFFFF` = sense has no signal) |
| 16 | 2 | electrode peak voltage, mV, of the board's other channel |
| 18 | 1 | marker `0xA5` |

The ESP32 rejects other versions/markers. **Both firmwares must be updated together.**

## TWO CHANNELS PER PICO (added 2026-11-13)

One Signal Generator board has two DACs on one SPI bus, so one Pico drives both:

- **Stream.** The DMA buffer is interleaved (channel 0, channel 1, …) and the timer runs at
  625 kHz, so each channel still gets 312.5 kS/s. One PIO program frames each 16-bit word
  with the right chip-select (GP4, then GP5). The two channels' samples are 1.6 µs apart.
- **Independence.** Each channel has its own request, ramp, state machine, faults and
  electrode monitor (`channel_t` in `main.c`). They share only the SPI stream and watchdog:
  a stream failure or watchdog reset stops both.
- **Addressing.** The Pico is two I2C slaves on the same bus: channel 0 on I2C1 (GP6/7) at
  the board address, channel 1 on I2C0 (GP20/21) at the board address + 1. Boards sit at
  0x50 and 0x52, so the ESP32 sees four cards at 0x50–0x53 exactly as before and needed no
  change. Address link A0 is ignored.
- **Risk to check first on the bench.** If the PIO ever miscounts SCLK edges, the two
  channels' words swap chip-selects. Scope both CS lines against SCLK before connecting loads.

## ELECTRODE SENSE (added 2026-11-13, needs Motherboard Rev C)

The motherboard gives the Pico each channel's electrode voltage on ADC0 / ADC1
(`ADC volts = 1.65 + 0.03755 × electrode volts`; AMC0330R since 2026-11-16, was AMC1350 at 1.44 + 0.0236). `vsense_hw.c` captures 1024 samples per
channel at 250 kS/s (4.1 ms) by DMA; `vsense.c` turns a capture into a peak voltage.

- **Disconnect alert.** While the streamed channel is ramping up or active with at least
  0.1 mA applied, a peak above 31 V for 12 captures in a row (about 60 ms) latches fault
  bit 16. The card ramps down at the normal 0.095 mA/s and stays off until RESET. The
  ESP32 sends `ALERT S<n> ELECTRODE VPK=<volts> CODE=16` over BLE and the web/phone app
  shows "electrode disconnected". The same rule enforces the 30 V port limit: a load too
  large for the commanded current trips it as well.
- **Impedance.** The ESP32 reports `Z = peak voltage ÷ applied peak current` in each
  status line (`... VPK=12.35 Z=2469`), shown in the app as kΩ. `Z=0` means unknown
  (under 0.1 mA, or no sense signal). It is a magnitude only, and it trusts the Howland
  for the current, so it is only as good as the Howland's trim. No phase yet.
- **Dead sense circuit.** If the ADC input sits low (amplifier missing or its 3.3 V side
  unpowered) the Pico reports `0xFFFF` and, while driving, latches fault bit 32
  (`VSENSE_REQUIRED` in `dds_state.h` turns that off for a board without the amplifier).
  A missing isolated (channel-side) supply is not detected: the AMC0330R then outputs
  1.65 V, the same as 0 V at the electrodes.

Limits: thresholds (31 V, 60 ms, 0.1 mA) are first guesses to tune on the bench; the
check cannot see an open electrode below 0.1 mA.

## SAFETY SEQUENCING

**Power-up (ESP32, per channel):** LV on → 1 s card boot → valid OFF status
(≤ 5 s) → HV on → 500 ms settle → ready.

**Output enable (RP2040):** DUMMY on → ≥ 1 s precharge → OUT on at zero →
10 ms overlap → DUMMY off → ramp up to target.

**Output disable / reset / timeout:** ramp to zero → drain DMA + SPI pipeline →
DUMMY on → 10 ms → OUT off → 10 ms → DUMMY off → publish OFF.

**Shutdown (ESP32):** confirm each card OFF, then HV off before LV off.
No silent forced cutoff; after 65 s unconfirmed, FAULT is latched.

**Faults:** a missed DMA refill latches a stream fault and stops watchdog pets;
the 500 ms watchdog reboots the card with switches disconnected and DAC at midpoint.
The ISOW7741 EN/FLT line going low while the output is not OFF ramps down and
latches `FAULT_ISO_SUPPLY`; while OFF it only blocks enabling (the line may
still be settling at boot). The DAC8830 has no power-down mode, and it resets
to code 0 = −VREF, so the boot midpoint write is **not** a startup inhibit.

## PIN MAPS

Motherboard Rev C (`boards/Motherboard/README.md`, 2026-11-11) wires the Pico 2 W exactly as
in the table below (GP2–GP9, I2C on GP6/GP7, address on GP16–18) and brings I2C out on a
3-pin header for the ESP32 dev kit, which stays off the board. OUT_EN (GP0, and GP14 for
the second channel) drives the motherboard's enable optocoupler since 2026-11-13: high =
Howland amplifier on, low or floating = output stage off. DUMMY_EN (GP1 / GP15) is not connected. Board addresses are 0x50 and 0x52. No firmware change is needed for it.

**ESP32-S3-DevKitC-1-N8R8** (`main/gpio_pins.h`, `pin_map_final.txt`)

| Function | GPIO | Notes |
|---|---|---|
| DDS I2C SCL / SDA (I2C0) | 18 / 8 | needs 2.2 kΩ external pull-ups |
| OLED SCL / SDA (I2C1) | 17 / 16 | SSD1306 |
| CH1–CH4 LV enable | 4, 5, 6, 7 | |
| CH1–CH4 HV disable | **unassigned (-1)** | blocks stimulation until set |
| Soft stop button | 9 | |
| Battery voltage | 1 (ADC1_0) | divider R1 = 30 kΩ, R2 = 10 kΩ |
| Reserved | 0, 3, 45, 46 strap · 19–20 USB · 26–32 flash/PSRAM · 43–44 UART | |

**Raspberry Pi Pico 2 W → Signal Generator Rev C** (`dds_state.h`; Rev C keeps
MCU pins symbolic, so the harness wiring must follow this table)

| Function | GPIO | Rev C net | Notes |
|---|---|---|---|
| DAC SPI SCK / MOSI | 2 / 3 | J1.04+J2.04 / J1.05+J2.05 | shared bus, mode 0, 15.625 MHz actual |
| DAC CS, channel 1 | 4 | J1.06 `SPI_CS_SYS` | streamed; CS framed by PIO, 16 bits per sample |
| DAC CS, channel 2 | 5 | J2.06 `SPI_CS_SYS_2` | streamed, interleaved with channel 1; CS framed by the same PIO program |
| EN/FLT, channel 1 | 8 | J1.07 `FAULT_TO_PICO` | input only, 10 kΩ pull-up on board, low = fault |
| EN/FLT, channel 2 | 9 | J2.07 `FAULT_TO_PICO_2` | input only, low = fault |
| I2C SDA / SCL, channel 0 | 6 / 7 (I2C1) | — | slave to ESP32, 100 kHz, at the board address |
| I2C SDA / SCL, channel 1 | 20 / 21 (I2C0) | — | second slave on the same two wires, at the board address + 1 |
| Address select | 16, 17, 18 | — | → 0x50 + n. Moved from 26–28 on 2026-11-13 |
| Electrode voltage sense | 26, 27 (ADC0, ADC1) | — | From the motherboard's AMC0330Rs: ADC volts = 1.65 + 0.03755 × electrode volts. See ELECTRODE SENSE |
| OUT_EN / DUMMY_EN | 0 / 1 (channel 2: 14 / 15) | — | OUT_EN → motherboard enable optocoupler → OPA462 E/D (high = on). DUMMY_EN: **TODO**, nothing behind it |
| Reserved | 23, 24, 25, 29 | — | CYW43 radio; `_Static_assert` rejects them |

## BUILD AND TEST

```sh
# Pico 2 W DDS card (from firmware/RP2040_DDS_FW; set PICO_SDK_PATH, PICO_TOOLCHAIN_PATH)
cmake -S . -B build-pico2w -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build-pico2w            # add -DPICO_NO_PICOTOOL=1 if picotool is missing; output pico2w_dds.uf2

# ESP32-S3 (from firmware/ESP32_S3_Brainstim_FW, ESP-IDF 5.4 environment)
idf.py build flash monitor

# Host simulations (from firmware/ESP32_S3_Brainstim_FW; needs Node + Clang with wasm-ld)
node tests/run_phase1.mjs

# Android app (from firmware/ESP32_S3_Brainstim_FW/mobile)
npm install && npm run add:android && npm run open:android
```

Keep `ESP32_S3_Brainstim_FW` and `RP2040_DDS_FW` side by side — the host tests
load the RP2040 sources from `../RP2040_DDS_FW`. Build directories are git-ignored.

| Verified | Not yet verified |
|---|---|
| Pre-retarget (AD5662 / XIAO) Release build linked | **Pico 2 W / DAC8830 build** (Pico SDK absent on the retarget machine) |
| Pre-retarget host tests: shutdown, timeout, ramp, I2C framing, fault/retry, web UI | **Host tests after the retarget** (no Node / wasm clang on that machine) |
| Web scripts parse | ESP-IDF full build (toolchain absent on build machine) |
| | DMA timing, CS framing, 30 kHz output quality on a scope |
| | NimBLE/FreeRTOS integration, GPIO electrical behavior |
| | Any flashing, analog or load testing |

## OPEN TODOS

1. **Assign HV disable pins** and confirm polarity in `main/gpio_pins.h`, then set
   `CH_HV_CONTROL_CONFIRMED 1`. Stimulation is refused until this is done.
   **Motherboard Rev C has no HV switch**, so there are no pins to assign. For that
   board set `CH_HV_SWITCH_FITTED 0` in `main/gpio_pins.h` (added 2026-11-13, default 1).
   The firmware then treats the ±40 V rails as always live and stops gating them; the
   output is held off only by the Pico and the Howland J4 jumper. Dummy loads only.
2. **Output switching does not match Rev C hardware.** There is no PhotoMOS;
   per `docs/RevC_Release/Integration_Guide.html` the external load is
   disconnected by the monitor core's two-pole relay, controlled through the
   isolated ADC board's host header J201: RUN, ARM (fresh edge), HEARTBEAT as
   host outputs, FAULT_OK as host input, plus UART telemetry. The DDS card's
   DUMMY → OUT precharge sequence and `OUT_EN_PIN` / `DUMMY_EN_PIN` are
   placeholders with nothing behind them. Decide which controller (ESP32 or
   the Pico 2 W) owns RUN/ARM/HEARTBEAT per channel, then replace the switch
   FSM with that handshake. The guide says this GPIO selection is ours.
3. Confirm provisional timings: 1 s card boot, 500 ms HV settle, 3 s command
   timeout, 10 ms PhotoMOS release.
4. Review the 65 s fault policy against the system hazard analysis.
5. **DAC retarget follow-ups** (decided 2026-10-30: DAC8830 + Pico 2 W; see
   `boards/Signal_Generator/FIRMWARE_COMPATIBILITY.txt`):
   - Build with the Pico SDK for `pico2_w` and re-run `node tests/run_phase1.mjs`.
   - Scope CS/SCLK/MOSI at the DAC pins after the ISOW7741: 16 bits per CS-low,
     CS high ≥ 30 ns, data valid on rising SCLK.
   - Second channel: done 2026-11-13. One Pico 2 W streams both channels of a
     board; see "TWO CHANNELS PER PICO". Scope both chip-selects before loads.
   - Pin map: the guide states the controller's GPIO selection is ours, so the
     table above is the assignment; wire the harness to it. The ADC board's own
     Pico (GP0–GP9 fixed by that design) is a different device.
   - Calibrate `DAC_IOUT_MAX_UA` / the `correction[]` table against the actual
     ±5 % isolated rail (the DAC reference is the ISOW 3.3 V output, not a
     precision reference).
   - Hardware startup inhibit: both DACs power up at −VREF until firmware writes
     midpoint.
6. Set `BLE_TEST_NO_SECURITY 0` before any non-bench use.
7. Bench-verify everything in the "not yet verified" column on a 2–5 kΩ dummy load.

## OTHER FILES

| Path | Purpose |
|---|---|
| `ESP32_S3_Brainstim_FW/.phase1-baseline/` | Pre-Phase-1 copies of the changed sources, kept for comparison |
| `ESP32_S3_Brainstim_FW/docs/dds_upgrade.md` | Superseded notes; redirects to `phase1.md` |
| `ESP32_S3_Brainstim_FW/pin_map_final.txt` | ASCII DevKitC pin diagram |
| `ESP32_S3_Brainstim_FW/web/dist/` | Built web UI (regenerate with `npm run build:web` in `mobile/`) |
