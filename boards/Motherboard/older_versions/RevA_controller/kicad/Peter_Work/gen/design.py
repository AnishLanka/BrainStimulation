"""Motherboard Rev A - single source of truth for parts, nets and placement.

Everything else (schematic, PCB, BOM, netlist JSON) is generated from this file.
Coordinates are millimetres on the board, origin at the top-left board corner.
All through-hole pads sit on a 0.635 mm grid so the router can reach them.
"""
import collections
import uuid

PROJECT = "Motherboard_RevA"
LIB = "Motherboard"
REV = "A"
DATE = "2026-11-11"
W, H = 203.2, 78.74          # board outline
OX, OY = 30.48, 30.48         # board origin on the PCB page
_NS = uuid.UUID("6f9a2d1e-5b7c-4c0e-9d6a-3a1b2c4d5e6f")


def uid(*key):
    return str(uuid.uuid5(_NS, "/".join(str(k) for k in key)))


ROOT_UUID = uid("root-sheet")

# ---------------------------------------------------------------- footprints
FP = {
    "R": "R_0805_2012Metric_Pad1.20x1.40mm_HandSolder",
    "C": "C_0805_2012Metric_Pad1.18x1.45mm_HandSolder",
    "C1206": "C_1206_3216Metric_Pad1.33x1.80mm_HandSolder",
    "LED": "LED_0805_2012Metric_Pad1.15x1.40mm_HandSolder",
    "SMA": "D_SMA",
    "F1812": "Fuse_1812_4532Metric_Pad1.30x3.40mm_HandSolder",
    "VH2": "JST_VH_B2P-VH_1x02_P3.96mm_Vertical",
    "SW6": "SW_PUSH_6mm",
    "SJ2O": "SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
    "SJ2B": "SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm",
    "SJ3": "SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm",
    "TP": "TestPoint_Pad_D1.5mm",
    "MH": "MountingHole_3.2mm_M3",
    "PICO": "RaspberryPi_Pico_Common_THT",
    "ESP": "ESP32-S3-DevKitC-1_Socket",        # generated, see gen_pcb.py
}
for n in (2, 3, 4, 6, 7, 8):
    FP["H1x%d" % n] = "PinHeader_1x%02d_P2.54mm_Vertical" % n
for n in (4, 7):
    FP["H2x%d" % n] = "PinHeader_2x%02d_P2.54mm_Vertical" % n

# Standard-library footprints copied into the project library: name -> source lib
FP_SOURCE = {
    FP["R"]: "Resistor_SMD", FP["C"]: "Capacitor_SMD", FP["C1206"]: "Capacitor_SMD",
    FP["LED"]: "LED_SMD", FP["SMA"]: "Diode_SMD", FP["F1812"]: "Fuse",
    FP["VH2"]: "Connector_JST", FP["SW6"]: "Button_Switch_THT",
    FP["SJ2O"]: "Jumper", FP["SJ2B"]: "Jumper", FP["SJ3"]: "Jumper",
    FP["TP"]: "TestPoint", FP["MH"]: "MountingHole", FP["PICO"]: "Module",
}
for k, v in FP.items():
    if k.startswith("H1x") or k.startswith("H2x"):
        FP_SOURCE[v] = "Connector_PinHeader_2.54mm"

# Standard-library symbols copied into the project library: name -> source lib
STD_SYM = {
    "R": "Device", "C": "Device", "LED": "Device", "D_Schottky": "Device",
    "Polyfuse": "Device", "SW_Push": "Switch", "SolderJumper_2_Open": "Jumper",
    "SolderJumper_2_Bridged": "Jumper", "SolderJumper_3_Bridged12": "Jumper",
    "TestPoint": "Connector", "MountingHole": "Mechanical",
}

# ------------------------------------------------------------ box symbols
# name -> (left pins, right pins); each pin is (number, name), top to bottom
ESP_L = ["3V3", "3V3", "RST", "IO4", "IO5", "IO6", "IO7", "IO15", "IO16", "IO17", "IO18",
         "IO8", "IO3", "IO46", "IO9", "IO10", "IO11", "IO12", "IO13", "IO14", "5V", "GND"]
ESP_R = ["GND", "TX_IO43", "RX_IO44", "IO1", "IO2", "IO42", "IO41", "IO40", "IO39", "IO38",
         "IO37", "IO36", "IO35", "IO0", "IO45", "IO48", "IO47", "IO21", "IO20", "IO19",
         "GND", "GND"]
PICO = ["GP0", "GP1", "GND", "GP2", "GP3", "GP4", "GP5", "GND", "GP6", "GP7", "GP8", "GP9",
        "GND", "GP10", "GP11", "GP12", "GP13", "GND", "GP14", "GP15", "GP16", "GP17", "GND",
        "GP18", "GP19", "GP20", "GP21", "GND", "GP22", "RUN", "GP26", "GP27", "AGND", "GP28",
        "ADC_VREF", "3V3_OUT", "3V3_EN", "GND", "VSYS", "VBUS"]


def _col(names, start=1):
    return [(str(i + start), n) for i, n in enumerate(names)]


BOX = {
    "ESP32-S3-DevKitC-1": (_col(ESP_L), _col(ESP_R, 23)),
    "Pico_2_W": (_col(PICO[:20]), [(str(n), PICO[n - 1]) for n in range(40, 20, -1)]),
    "SG_PORT_J1": (_col(["NC_VBUS", "SG_3V3", "GND", "SCLK", "MOSI", "CS", "FLT"]), []),
    "SG_PORT_J2": (_col(["NC_VBUS", "SG_3V3", "GND", "NC", "NC", "CS", "FLT"]), []),
    "ADC_HOST_PORT": (_col(["HOST_3V3", "HOST_GND", "RUN", "ARM", "HEARTBEAT", "FAULT_OK",
                            "UART_TX", "UART_RX"]), []),
    "PWR_2PIN": (_col(["+", "GND"]), []),
    "HDR_PWR_SW": (_col(["IN", "OUT"]), []),
    "HDR_OLED": (_col(["P1", "P2", "SCL", "SDA"]), []),
    "HDR_SOFT_STOP": (_col(["STOP_N", "GND"]), []),
    "HDR_VBAT": (_col(["VBAT", "GND"]), []),
    "HDR_SENSE_SEL": (_col(["5V", "SENSE", "VBAT"]), []),
    "HDR_HV_EN": ([("1", "HV1"), ("3", "HV2"), ("5", "HV3"), ("7", "HV4")],
                  [("2", "GND"), ("4", "GND"), ("6", "GND"), ("8", "GND")]),
    "HDR_LV_EN": (_col(["3V3", "LV1", "LV2", "LV3", "LV4", "GND"]), []),
    "HDR_I2C": (_col(["3V3", "GND", "SCL", "SDA"]), []),
    "HDR_DBG": (_col(["GP0_TX", "GP1_RX", "GND"]), []),
    "HDR_EXP": ([(str(n), s) for n, s in zip(range(1, 14, 2),
                 ["3V3", "IO2", "IO21", "IO39", "IO41", "IO47", "5V"])],
                [(str(n), s) for n, s in zip(range(2, 15, 2),
                 ["GND", "IO15", "IO38", "IO40", "IO42", "IO48", "GND"])]),
}

# ------------------------------------------------------------------ parts
Part = collections.namedtuple("Part", "ref sym fp value mpn note pos block")
PARTS = collections.OrderedDict()
NETS = collections.OrderedDict()
NC = []          # (ref, pin) intentionally not connected


def P(ref, sym, fp, value, pos, block, mpn="", note=""):
    assert ref not in PARTS, ref
    x, y = pos[0], pos[1]
    rot = pos[2] if len(pos) > 2 else 0
    PARTS[ref] = Part(ref, sym, FP[fp], value, mpn, note, (x, y, rot), block)


def N(net, *pins):
    for p in pins:
        ref, pin = p.split(".")
        assert ref in PARTS, p
        NETS.setdefault(net, []).append((ref, pin))


def X(*pins):
    for p in pins:
        ref, pin = p.split(".")
        assert ref in PARTS, p
        NC.append((ref, pin))


R_MPN = "RC0805FR-07%sL"
C100N = ("100n", "C0805C104K5RACTU")
C22U = ("22u 16V", "GRM31CR61C226KE15L")

# ---- mechanical
for i, (x, y) in enumerate([(5.08, 5.08), (W - 5.08, 5.08), (5.08, H - 5.08), (W - 5.08, H - 5.08)]):
    P("H%d" % (i + 1), "MountingHole", "MH", "M3", (x, y), "Mechanical")

# ---- power entry
P("J1", "PWR_2PIN", "VH2", "5V IN", (12.7, 69.85), "Power", "B2P-VH",
  "Regulated 5 V only, 4.5-5.25 V. Same source as the Shared Power Adapter.")
P("F1", "Polyfuse", "F1812", "1.1A PTC", (14.605, 61.595), "Power", "1812L110/16MR")
P("J2", "HDR_PWR_SW", "H1x2", "PWR SW", (22.86, 62.23), "Power", "",
  "Fit a jumper cap, or wire a switch here. Switches the motherboard only.")
P("C1", "C", "C1206", C22U[0], (29.21, 61.595), "Power", C22U[1])
P("C2", "C", "C", C100N[0], (29.21, 64.77), "Power", C100N[1])
P("R1", "R", "R", "1k", (29.21, 71.755), "Power", R_MPN % "1K")
P("D4", "LED", "LED", "GREEN PWR", (29.21, 68.58), "Power", "150080VS75000")
P("TP1", "TestPoint", "TP", "+5V", (35.56, 71.12), "Power")
P("TP3", "TestPoint", "TP", "GND", (35.56, 74.93), "Power")
P("TP4", "TestPoint", "TP", "GND", (140.97, 74.93), "Power")
N("+5V_IN", "J1.1", "F1.1")
N("5V_FUSED", "F1.2", "J2.1")
N("PWR_LED", "R1.2", "D4.2")

# ---- ESP32-S3-DevKitC-1 controller
P("U1", "ESP32-S3-DevKitC-1", "ESP", "ESP32-S3-DevKitC-1-N8R8", (48.26, 12.7), "Controller",
  "ESP32-S3-DevKitC-1-N8R8",
  "Socketed on 2x 1x22 female headers. Right row is doubled: 22.86 mm (Espressif) and 25.40 mm (clones).")
P("D1", "D_Schottky", "SMA", "SS14", (40.64, 63.5, 180), "Controller", "SS14")
P("C3", "C", "C1206", C22U[0], (40.64, 67.31), "Controller", C22U[1])
P("C6", "C", "C", C100N[0], (27.94, 12.7), "Controller", C100N[1])
P("C7", "C", "C1206", C22U[0], (34.29, 12.7), "Controller", C22U[1])
P("TP2", "TestPoint", "TP", "+3V3", (28.575, 7.62), "Controller")
N("VESP_5V", "D1.1", "U1.21", "C3.1")
X("U1.3", "U1.13", "U1.14", "U1.24", "U1.25", "U1.33", "U1.34", "U1.35", "U1.36", "U1.37",
  "U1.41", "U1.42")

# ---- DDS I2C bus (ESP32 master, Pico slaves)
P("R2", "R", "R", "2.2k", (42.545, 40.64), "DDS I2C", R_MPN % "2K2")
P("R3", "R", "R", "2.2k", (42.545, 38.1), "DDS I2C", R_MPN % "2K2")
P("J19", "HDR_I2C", "H1x4", "DDS I2C EXT", (35.56, 36.83), "DDS I2C")
P("TP7", "TestPoint", "TP", "SDA", (30.48, 30.48), "DDS I2C")
P("TP8", "TestPoint", "TP", "SCL", (30.48, 26.67), "DDS I2C")
P("R19", "R", "R", "10k", (35.56, 47.625), "DDS I2C", R_MPN % "10K")

# ---- OLED
P("J13", "HDR_OLED", "H1x4", "OLED", (13.97, 7.62, 90), "OLED", "",
  "SSD1306 I2C module. Default order GND,VCC,SCL,SDA; JP2/JP3 swap pins 1 and 2.")
P("JP2", "SolderJumper_3_Bridged12", "SJ3", "OLED P1", (15.24, 12.7), "OLED")
P("JP3", "SolderJumper_3_Bridged12", "SJ3", "OLED P2", (21.59, 12.7), "OLED")
N("OLED_P1", "J13.1", "JP2.2")
N("OLED_P2", "J13.2", "JP3.2")

# ---- soft stop
P("R4", "R", "R", "10k", (42.545, 46.99), "Soft stop", R_MPN % "10K")
P("C12", "C", "C", C100N[0], (42.545, 43.815), "Soft stop", C100N[1])
P("J14", "HDR_SOFT_STOP", "H1x2", "SOFT STOP", (29.21, 36.83), "Soft stop", "",
  "External normally-open button to GND, in parallel with SW1.")
P("SW1", "SW_Push", "SW6", "SOFT STOP", (19.05, 37.465), "Soft stop", "B3F-1000")

# ---- battery / supply sense
P("R5", "R", "R", "33k", (80.645, 11.43), "Supply sense", R_MPN % "33K")
P("R6", "R", "R", "10k", (80.645, 14.605), "Supply sense", R_MPN % "10K")
P("C13", "C", "C", C100N[0], (80.645, 17.78), "Supply sense", C100N[1])
P("J18", "HDR_VBAT", "H1x2", "VBAT SENSE", (78.74, 44.45), "Supply sense", "",
  "Battery + sense wire, 13 V max. Only reaches the divider when the J22 cap is on 2-3.")
P("J22", "HDR_SENSE_SEL", "H1x3", "SENSE SEL", (78.74, 52.07), "Supply sense", "",
  "Jumper cap 1-2: measure the 5 V rail. Cap 2-3: measure VBAT from J18. The cap cannot join 5 V to VBAT.")
N("V_BAT_MEAS", "U1.26", "R5.2", "R6.1", "C13.1")
N("VSENSE", "R5.1", "J22.2")
N("VBAT_SENSE", "J18.1", "J22.3")

# ---- HV enable drives (energise to enable)
P("J15", "HDR_HV_EN", "H2x4", "HV EN", (15.24, 49.53), "HV enable", "",
  "Each odd pin sources about 6 mA into an opto LED when that channel's HV is enabled.")
for i in range(4):
    y = 50.8 + 2.54 * i
    P("R%d" % (7 + i), "R", "R", "10k", (42.545, y), "HV enable", R_MPN % "10K")
    P("R%d" % (11 + i), "R", "R", "330", (36.195, y), "HV enable", R_MPN % "330R")
    P("R%d" % (15 + i), "R", "R", "1k", (29.845, y), "HV enable", R_MPN % "1K")
    P("D%d" % (5 + i), "LED", "LED", "RED HV%d" % (i + 1), (23.495, y), "HV enable", "150080RS75000")
    n = "CH%d_HV_EN" % (i + 1)
    N(n, "U1.%d" % (16 + i), "R%d.1" % (7 + i), "R%d.1" % (11 + i), "R%d.1" % (15 + i))
    N("HV%d_DRV" % (i + 1), "R%d.2" % (11 + i), "J15.%d" % (2 * i + 1))
    N("HV%d_LED" % (i + 1), "R%d.2" % (15 + i), "D%d.2" % (5 + i))

# ---- LV enable breakout and expansion
P("J16", "HDR_LV_EN", "H1x6", "LV EN", (8.89, 36.83), "Expansion")
P("J17", "HDR_EXP", "H2x7", "EXPANSION", (78.74, 22.86), "Expansion", "",
  "Spare ESP32 GPIO. IO38 also drives the DevKitC RGB LED on v1.1 boards.")
for pin, net in [(27, "IO2"), (8, "IO15"), (40, "IO21"), (32, "IO38"), (31, "IO39"),
                 (30, "IO40"), (29, "IO41"), (28, "IO42"), (39, "IO47"), (38, "IO48")]:
    hdr = {"IO2": 3, "IO15": 4, "IO21": 5, "IO38": 6, "IO39": 7, "IO40": 8, "IO41": 9,
           "IO42": 10, "IO47": 11, "IO48": 12}[net]
    N("EXP_" + net, "U1.%d" % pin, "J17.%d" % hdr)
N("CH2_LV_EN", "U1.5", "J16.3")
N("CH4_LV_EN", "U1.7", "J16.5")
N("OLED_SDA", "U1.9", "J13.4")
N("OLED_SCL", "U1.10", "J13.3")
N("SOFT_STOP_N", "U1.15", "R4.2", "C12.1", "J14.1", "SW1.1")

# ---- two DDS slots
SLOTS = [("A", 0.0, 2, (1, 2), "CH1_LV_EN", 4), ("B", 55.88, 3, (3, 4), "CH3_LV_EN", 6)]
for s, dx, un, chans, lven, lvpin in SLOTS:
    b = "DDS slot %s" % s
    k = 0 if s == "A" else 1
    U = "U%d" % un
    jsg1, jsg2, jad1, jad2 = ["J%d" % (5 + 4 * k + i) for i in range(4)]
    jdbg, jbank = "J%d" % (20 + k), "J%d" % (3 + k)
    r0 = 20 + 10 * k                     # R20.. / R30..
    jp0 = 4 + 4 * k                      # JP4.. / JP8..
    dn, cv, c3, cb, sw, tp = "D%d" % (2 + k), "C%d" % (4 + k), "C%d" % (8 + k), "C%d" % (10 + k), "SW%d" % (2 + k), "TP%d" % (5 + k)
    P(U, "Pico_2_W", "PICO", "Pico 2 W", (116.84 + dx, 63.5, 180), b, "SC1634",
      "Raspberry Pi Pico 2 W with headers, socketed on 2x 1x20 female headers. USB end faces the bottom edge.")
    P(jsg1, "SG_PORT_J1", "H1x7", "SG %s J1 CH%d" % (s, chans[0]), (127.0 + dx, 63.5, 180), b, "",
      "1:1 cable to SignalGen %s J1. Pin 1 is not connected." % s)
    P(jsg2, "SG_PORT_J2", "H1x7", "SG %s J2 CH%d" % (s, chans[1]), (134.62 + dx, 60.96, 180), b, "",
      "1:1 cable to SignalGen %s J2. SCLK/MOSI reach J2 through the SignalGen board." % s)
    P(jad1, "ADC_HOST_PORT", "H1x8", "ADC CH%d" % chans[0], (127.0 + dx, 30.48, 180), b, "",
      "1:1 cable to channel %d ADC board J201." % chans[0])
    P(jad2, "ADC_HOST_PORT", "H1x8", "ADC CH%d" % chans[1], (91.44 + dx, 12.7), b, "",
      "1:1 cable to channel %d ADC board J201." % chans[1])
    P(jdbg, "HDR_DBG", "H1x3", "DBG %s" % s, (116.84 + dx, 68.58, 90), b)
    P(jbank, "PWR_2PIN", "VH2", "3V3 BANK %s IN" % s, (128.905 + dx, 72.39), b, "B2P-VH",
      "From Shared Power Adapter 3.3 V bank %s. Feeds SignalGen %s only." % (s, s))
    P(cb, "C", "C1206", C22U[0], (139.7 + dx, 66.675), b, C22U[1])
    P(tp, "TestPoint", "TP", "SG3V3 %s" % s, (139.7 + dx, 62.23), b)
    for i, (sig, y) in enumerate([("SCLK", 55.88), ("MOSI", 53.34), ("CS1", 50.8), ("CS2", 48.26)]):
        P("R%d" % (r0 + i), "R", "R", "33", (122.555 + dx, y), b, R_MPN % "33R")
        N("%s_%s" % (s, sig), "%s.%d" % (U, 4 + i), "R%d.1" % (r0 + i))
        N("SG%s_%s" % (s, sig), "R%d.2" % (r0 + i), ("%s.%d" % (jsg1, 4 + i)) if i < 3 else jsg2 + ".6")
    P(sw, "SW_Push", "SW6", "RUN %s" % s, (86.36 + dx, 34.29), b, "B3F-1000")
    for i, (y, upin) in enumerate([(43.815, 31), (48.26, 32), (52.705, 34)]):
        closed = (s == "B" and i == 1)
        P("JP%d" % (jp0 + i), "SolderJumper_2_Bridged" if closed else "SolderJumper_2_Open",
          "SJ2B" if closed else "SJ2O", "ADDR%d" % i, (90.79 + dx, y), b)
        P("R%d" % (r0 + 4 + i), "R", "R", "4.7k", (95.25 + dx, y - 1.0, 90), b, R_MPN % "4K7")
        N("%s_ADDR%d" % (s, i), "%s.%d" % (U, upin), "R%d.1" % (r0 + 4 + i), "JP%d.2" % (jp0 + i))
    P("R%d" % (r0 + 7), "R", "R", "220", (86.995 + dx, 45.72, 90), b, R_MPN % "220R")
    P("R%d" % (r0 + 8), "R", "R", "1k", (86.995 + dx, 50.8, 90), b, R_MPN % "1K")
    P("JP%d" % (jp0 + 3), "SolderJumper_2_Open", "SJ2O", "LV>RUN", (86.36 + dx, 55.245), b)
    P(c3, "C", "C", C100N[0], (93.98 + dx, 56.515), b, C100N[1])
    P(dn, "D_Schottky", "SMA", "SS14", (91.44 + dx, 60.96, 180), b, "SS14")
    P(cv, "C", "C1206", C22U[0], (91.44 + dx, 65.405), b, C22U[1])
    N("VSYS_" + s, dn + ".1", U + ".39", cv + ".1")
    N("+3V3_P" + s, U + ".36", c3 + ".1", "R%d.1" % (r0 + 7), jad1 + ".1", jad2 + ".1")
    N("SG_3V3_" + s, jbank + ".1", cb + ".1", jsg1 + ".2", jsg2 + ".2", tp + ".1")
    N(s + "_ADDR_PU", "R%d.2" % (r0 + 7), *["JP%d.1" % (jp0 + i) for i in range(3)])
    N(s + "_RUN", U + ".30", sw + ".1", "JP%d.2" % (jp0 + 3))
    N(s + "_LVRUN", "R%d.2" % (r0 + 8), "JP%d.1" % (jp0 + 3))
    N(lven, "U1.%d" % lvpin, "J16.%d" % (lvpin - 2), "R%d.1" % (r0 + 8))
    N(s + "_FLT1", U + ".11", jsg1 + ".7")
    N(s + "_FLT2", U + ".12", jsg2 + ".7")
    N(s + "_DBG_TX", U + ".1", jdbg + ".1")
    N(s + "_DBG_RX", U + ".2", jdbg + ".2")
    for sig, upin, jpin in [("RUN", 14, 3), ("ARM", 15, 4), ("UTX", 16, 7), ("URX", 17, 8),
                            ("HB", 19, 5), ("FOK", 20, 6)]:
        N("CH%d_%s" % (chans[0], sig), "%s.%d" % (U, upin), "%s.%d" % (jad1, jpin))
    for sig, upin, jpin in [("RUN", 21, 3), ("ARM", 22, 4), ("HB", 24, 5), ("FOK", 25, 6),
                            ("UTX", 26, 7), ("URX", 27, 8)]:
        N("CH%d_%s" % (chans[1], sig), "%s.%d" % (U, upin), "%s.%d" % (jad2, jpin))
    X(U + ".35", U + ".37", U + ".40", jsg1 + ".1", jsg2 + ".1", jsg2 + ".4", jsg2 + ".5")

# ---- shared nets (declared last so slot parts exist)
N("+5V", "J2.2", "C1.1", "C2.1", "R1.1", "TP1.1", "D1.2", "D2.2", "D3.2", "J22.1", "J17.13")
N("+3V3_ESP", "U1.1", "U1.2", "C6.1", "C7.1", "TP2.1", "R2.1", "R3.1", "R4.1", "R19.1",
  "JP2.3", "JP3.1", "J16.1", "J19.1", "J17.1")
N("DDS_SDA", "U1.12", "R2.2", "J19.4", "TP7.1", "U2.9", "U3.9")
N("DDS_SCL", "U1.11", "R3.2", "J19.3", "TP8.1", "U2.10", "U3.10")
N("DDS_ALERT_N", "U1.20", "R19.2", "U2.29", "U3.29")
GND = ["J1.2", "C1.2", "C2.2", "D4.1", "TP3.1", "TP4.1", "U1.22", "U1.23", "U1.43", "U1.44",
       "C3.2", "C6.2", "C7.2", "J19.2", "JP2.1", "JP3.3", "C12.2", "J14.2", "SW1.2", "R6.2",
       "C13.2", "J18.2", "J16.6", "J17.2", "J17.14"]
GND += ["J15.%d" % n for n in (2, 4, 6, 8)]
GND += ["R%d.2" % n for n in (7, 8, 9, 10)] + ["D%d.1" % n for n in (5, 6, 7, 8)]
for s, dx, un, chans, lven, lvpin in SLOTS:
    k = 0 if s == "A" else 1
    GND += ["U%d.%d" % (un, n) for n in (3, 8, 13, 18, 23, 28, 33, 38)]
    GND += ["J%d.3" % (5 + 4 * k), "J%d.3" % (6 + 4 * k), "J%d.2" % (7 + 4 * k), "J%d.2" % (8 + 4 * k),
            "J%d.3" % (20 + k), "J%d.2" % (3 + k), "C%d.2" % (4 + k), "C%d.2" % (8 + k),
            "C%d.2" % (10 + k), "SW%d.2" % (2 + k)]
    GND += ["R%d.2" % (20 + 10 * k + 4 + i) for i in range(3)]
N("GND", *GND)

PINNET = {}
for net, pins in NETS.items():
    for rp in pins:
        assert rp not in PINNET, "pin on two nets: %s (%s, %s)" % (rp, PINNET.get(rp), net)
        PINNET[rp] = net
for rp in NC:
    assert rp not in PINNET, "NC pin has a net: %s" % (rp,)

POWER_NETS = {"+5V_IN": 1.0, "5V_FUSED": 1.0, "+5V": 0.8, "VESP_5V": 0.8, "VSYS_A": 0.6,
              "VSYS_B": 0.6, "SG_3V3_A": 0.8, "SG_3V3_B": 0.8, "+3V3_ESP": 0.5,
              "+3V3_PA": 0.5, "+3V3_PB": 0.5}

BLOCK_ORDER = ["Power", "Controller", "DDS I2C", "OLED", "Soft stop", "Supply sense",
               "HV enable", "Expansion", "DDS slot A", "DDS slot B", "Mechanical"]


def pin_numbers(part):
    """All pin numbers of a part's symbol."""
    if part.sym in BOX:
        l, r = BOX[part.sym]
        return [n for n, _ in l + r]
    return {"MountingHole": [], "TestPoint": ["1"], "SolderJumper_3_Bridged12": ["1", "2", "3"]}.get(part.sym, ["1", "2"])


def check():
    for ref, part in PARTS.items():
        for pin in pin_numbers(part):
            assert (ref, pin) in PINNET or (ref, pin) in NC, "unassigned pin %s.%s" % (ref, pin)
    for (ref, pin) in list(PINNET) + NC:
        assert pin in pin_numbers(PARTS[ref]), "no such pin %s.%s" % (ref, pin)
    for net, pins in NETS.items():
        assert len(pins) >= 2, "single-pin net %s" % net


check()

if __name__ == "__main__":
    print(len(PARTS), "parts,", len(NETS), "nets,", len(NC), "NC pins")
