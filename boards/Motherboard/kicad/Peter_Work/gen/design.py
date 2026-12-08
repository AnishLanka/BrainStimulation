"""Motherboard Rev C (integrator) - single source of truth for parts, nets and placement.

One board carries two stimulation channels. Every power board, Howland board and the
Signal Generator mounts on it, and its copper replaces the wires between them:

  battery -> buck-boost -> isolated 12 V -> boost -> rail splitter -> Howland -> electrodes
                 Pico 2 W -> Signal Generator ------------------------^ (command)

The hole pattern of each mounting position is read from that module's own KiCad PCB at
build time (see MODULE_FP), so it cannot drift from the module it has to fit.

Build:  sh tools/kicad_gen/build.sh boards/Motherboard/kicad/Peter_Work/gen/design.py
Coordinates are millimetres, origin at the top-left board corner.
"""
import collections

from common import Design, STD_PINS

PROJECT = "Motherboard_RevC"
LIB = "MotherboardRevC"
REV = "C"
DATE = "2026-11-16"
TITLE = "Brain Stimulator Motherboard (integrator, 2 channels)"
SUBTITLE = "Carries the power boards, Howland boards, Signal Generator and Pico 2 W for two channels"
W, H = 243.84, 180.34
OX, OY = 25.4, 12.7           # board origin on the A4 sheet, so the 1:1 assembly print fits
THICKNESS = 1.6

D = Design(PROJECT)
D.fp = {
    "R": "R_0805_2012Metric_Pad1.20x1.40mm_HandSolder", "C": "C_0805_2012Metric_Pad1.18x1.45mm_HandSolder",
    "C1206": "C_1206_3216Metric_Pad1.33x1.80mm_HandSolder", "R2512": "R_2512_6332Metric_Pad1.40x3.35mm_HandSolder",
    "SMA": "D_SMA", "F1812": "Fuse_1812_4532Metric_Pad1.30x3.40mm_HandSolder",
    "TERM": "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal", "TP": "TestPoint_Pad_D1.5mm",
    "MH": "MountingHole_3.2mm_M3", "PICO": "RaspberryPi_Pico_Common_THT",
    "OPTO": "DIP-4_W7.62mm",
    "H2": "PinHeader_1x02_P2.54mm_Vertical", "H3": "PinHeader_1x03_P2.54mm_Vertical",
    "ISO": "GAPTEC_2S7BE_SIP7_Single", "DWV": "SOIC-8_7.5x5.85mm_P1.27mm",
    "BB": "MOD_BuckBoost_RevB", "BOOST": "MOD_Boost_79V7", "SPLIT": "MOD_RailSplitter",
    "HOWL": "MOD_HowlandPump_RevB", "SG": "MOD_SignalGen_RevC",
}
FP_COPY = {
    D.fp["R"]: "Resistor_SMD", D.fp["C"]: "Capacitor_SMD", D.fp["C1206"]: "Capacitor_SMD", D.fp["R2512"]: "Resistor_SMD",
    D.fp["SMA"]: "Diode_SMD", D.fp["F1812"]: "Fuse", D.fp["TERM"]: "TerminalBlock_Phoenix", D.fp["TP"]: "TestPoint",
    D.fp["MH"]: "MountingHole", D.fp["PICO"]: "Module", D.fp["DWV"]: "Package_SO", D.fp["OPTO"]: "Package_DIP",
    D.fp["H2"]: "Connector_PinHeader_2.54mm", D.fp["H3"]: "Connector_PinHeader_2.54mm",
}
FP_EXTRACT = {}

# Each mounting position: which module PCB it mirrors and which of its through-hole parts reach this board.
MODULE_FP = collections.OrderedDict([
    (D.fp["BB"], dict(pcb="boards/Buck_Boost/kicad/Pyth_Work/BuckBoost_RevB.kicad_pcb", refs=["J1", "J2"], title="Buck-Boost RevB")),
    (D.fp["BOOST"], dict(pcb="boards/Boost/kicad/Pyth_Work/Boost_Electrical_Draft.kicad_pcb", refs=["J1", "J2", "C5"], title="Boost 79.7 V")),
    (D.fp["SPLIT"], dict(pcb="boards/Rail_Splitter/kicad/Anish_Work/RailSplitter_Electrical_Draft.kicad_pcb", refs=["J1", "J2"], title="Rail Splitter")),
    (D.fp["HOWL"], dict(pcb="boards/Howland_Pump/kicad/Peter_Work/HowlandPump_RevB.kicad_pcb", refs=["J1", "J2", "J3", "J4"], title="Howland Pump Rev B", mount=True)),
    (D.fp["SG"], dict(pcb="boards/Signal_Generator/kicad/Peter_Work/SignalGen_Electrical_Draft.kicad_pcb", refs=["J1", "J2", "J3", "J4"], title="Signal Generator Rev C")),
])


def _gaptec():
    """GAPTEC 2S7BE_xxxxS3U, SIP-7 single output: pins 1, 2, 5, 7 fitted; pin 6 absent (datasheet Rev. 2023-1.2).

    Body side: the datasheet's front view shows the printed face with pin 1 on the left, and its end view puts
    the pin row 1.25 mm from the BACK face. Seen from above with pin 1 on the left, the body therefore extends
    4.75 mm towards +Y (towards the viewer) and 1.25 mm towards -Y. The courtyard covers 4.75 mm on both sides,
    so the part still fits if a physical sample turns out to be the other way round.
    """
    n = D.fp["ISO"]
    o = ['(footprint "%s" (version 20260206) (generator "pcbnew") (generator_version "10.0") (layer "F.Cu")' % n,
         '(descr "GAPTEC 2S7BE single-output isolated DC/DC, SIP-7, 19.5 x 6.0 x 10 mm. 1 +Vin, 2 -Vin, 5 -Vout, 7 +Vout; 2.54 mm pitch; pin row 1.25 mm from the back face, body extends 4.75 mm to +Y (printed face)")',
         '(property "Reference" "REF**" (at 7.62 -6 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         '(property "Value" "%s" (at 7.62 6.5 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))' % n,
         '(attr through_hole)']
    for layer, w, g in (("F.SilkS", 0.15, 0.1), ("F.Fab", 0.1, 0.0), ("F.CrtYd", 0.05, 0.35)):
        x1, y1, x2, y2 = -2.13 - g, (-4.75 if layer == "F.CrtYd" else -1.25) - g, 17.37 + g, 4.75 + g
        for a, b in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))):
            o.append('(fp_line (start %.2f %.2f) (end %.2f %.2f) (stroke (width %.2f) (type solid)) (layer "%s"))' % (a[0], a[1], b[0], b[1], w, layer))
    for num, x in (("1", 0.0), ("2", 2.54), ("5", 10.16), ("7", 15.24)):
        o.append('(pad "%s" thru_hole %s (at %.2f 0) (size 1.6 1.6) (drill 0.9) (layers "*.Cu" "*.Mask") (remove_unused_layers no))'
                 % (num, "rect" if num == "1" else "circle", x))
    o.append(")")
    return "\n".join(o) + "\n"


FP_GEN = {D.fp["ISO"]: _gaptec()}

STD_SYM = {"R": "Device", "C": "Device", "D_Schottky": "Device", "Polyfuse": "Device", "TestPoint": "Connector",
           "MountingHole": "Mechanical"}
PICO = ["GP0", "GP1", "GND", "GP2", "GP3", "GP4", "GP5", "GND", "GP6", "GP7", "GP8", "GP9", "GND", "GP10", "GP11",
        "GP12", "GP13", "GND", "GP14", "GP15", "GP16", "GP17", "GND", "GP18", "GP19", "GP20", "GP21", "GND", "GP22",
        "RUN", "GP26", "GP27", "AGND", "GP28", "ADC_VREF", "3V3_OUT", "3V3_EN", "GND", "VSYS", "VBUS"]
BOX = {
    "Pico_2_W": ([(str(i + 1), n) for i, n in enumerate(PICO[:20])], [(str(n), PICO[n - 1]) for n in range(40, 20, -1)]),
    "GAPTEC_2S7BE_0312S3U": ([("1", "+VIN"), ("2", "-VIN")], [("7", "+VOUT"), ("5", "-VOUT")]),
    "MOD_BUCKBOOST": ([("J1.1", "BAT+"), ("J1.2", "GND")], [("J2.1", "3V3_OUT"), ("J2.2", "GND")]),
    "MOD_BOOST": ([("J1.1", "+12V_IN"), ("J1.2", "HV_BOTTOM")],
                  [("J2.1", "HV_TOP"), ("J2.2", "HV_BOTTOM"), ("C5.1", "C5+ (HV_TOP)"), ("C5.2", "C5- (HV_BOTTOM)")]),
    "MOD_SPLITTER": ([("J1.1", "HV_TOP"), ("J1.2", "HV_BOTTOM")], [("J2.1", "+40V"), ("J2.2", "MID"), ("J2.3", "-40V")]),
    "MOD_HOWLAND": ([("J2.1", "CMD"), ("J2.2", "MID"), ("J1.1", "+40V"), ("J1.2", "MID"), ("J1.3", "-40V")],
                    [("J3.1", "OUT"), ("J3.2", "MID"), ("J4.1", "E/D"), ("J4.2", "MID")]),
    "OPTO_817": ([("1", "A"), ("2", "K")], [("4", "C"), ("3", "E")]),
    "HDR_OUTPUT_OFF": ([("1", "E/D"), ("2", "MID")], []),
    "MOD_SIGNALGEN": ([("J1.%d" % (i + 1), n) for i, n in enumerate(["NC (VBUS)", "SYS_3V3", "SYS_GND", "SCLK", "MOSI", "CS_1", "FAULT_1"])] +
                      [("J2.%d" % (i + 1), n) for i, n in enumerate(["NC (VBUS)", "SYS_3V3", "SYS_GND", "SCLK (joined on SG)", "MOSI (joined on SG)", "CS_2", "FAULT_2"])],
                      [("J3.1", "CMD_1"), ("J3.2", "ISO_3V3_1"), ("J3.3", "ISO_GND_1"), ("J4.1", "CMD_2"), ("J4.2", "ISO_3V3_2"), ("J4.3", "ISO_GND_2")]),
    "AMC0330R": ([("8", "VDD2"), ("7", "OUT"), ("6", "REFIN"), ("5", "GND2")],
                 [("1", "VDD1"), ("2", "INP"), ("3", "SNSN"), ("4", "GND1")]),
    "TERM_BATTERY": ([("1", "BAT+"), ("2", "BAT-")], []),
    "TERM_ELECTRODES": ([("1", "OUT"), ("2", "MID (return)")], []),
    "HDR_I2C": ([("1", "GND"), ("2", "SDA"), ("3", "SCL")], []),
    "HDR_AUX_3V3": ([("1", "3V3"), ("2", "GND")], []),
}
BOX_PREFIX = {"Pico_2_W": "U", "GAPTEC_2S7BE_0312S3U": "U", "AMC0330R": "U", "OPTO_817": "U", "MOD_BUCKBOOST": "M", "MOD_BOOST": "M", "MOD_SPLITTER": "M",
              "MOD_HOWLAND": "M", "MOD_SIGNALGEN": "M"}
P, N, X = D.P, D.N, D.X
C22U = ("22u 16V", "GRM31CR61C226KE15L")
C10U = ("10u 25V", "GRM31CR61E106KA12L")
R_MPN = "RC0805FR-07%sL"
PRIMARY_X = 76.5            # right edge of the primary (battery-side) copper
CHANNEL_X = 81.5            # left edge of the two channel regions; 5 mm isolation gap between
SPLIT_Y = (85.5, 90.5)      # channel 1 ends / channel 2 starts on the right-hand side

# ------------------------------------------------------------------ primary side
P("J1", "TERM_BATTERY", "TERM", "BATTERY 2.8-4.2V", (7.62, 66.04, 270), "Battery input", "1729128",
  "One protected Li-ion cell. Pin 1 is +. Put the power switch in the battery lead.")
P("F1", "Polyfuse", "F1812", "PTC 3A hold", (20.32, 66.04), "Battery input", "1812L300/12GR")
P("C1", "C", "C1206", C22U[0], (29.21, 66.04), "Battery input", C22U[1])
P("TP1", "TestPoint", "TP", "VBAT", (36.83, 66.04), "Battery input", kind="tp")
P("TP2", "TestPoint", "TP", "GND", (36.83, 71.12), "Battery input", kind="tp")
N("VBAT_IN", "J1.1", "F1.1")

P("M1", "MOD_BUCKBOOST", "BB", "BUCK-BOOST CH1", (9.0, 5.0), "Buck-boost boards", "",
  "Buck-Boost RevB board. Feeds channel 1's isolated 12 V module only.", kind="module")
P("M2", "MOD_BUCKBOOST", "BB", "BUCK-BOOST CH2", (9.0, 157.0), "Buck-boost boards", "",
  "Buck-Boost RevB board. Feeds channel 2's isolated 12 V module only.", kind="module")
P("M3", "MOD_BUCKBOOST", "BB", "BUCK-BOOST LOGIC", (4.0, 41.0), "Buck-boost boards", "",
  "Buck-Boost RevB board. Feeds the Signal Generator and the Pico.", kind="module")
N("VBAT", "F1.2", "C1.1", "TP1.1", "M1.J1.1", "M2.J1.1", "M3.J1.1")

P("C2", "C", "C1206", C22U[0], (52.07, 62.23), "Logic supply", C22U[1])
P("TP3", "TestPoint", "TP", "3V3 LOGIC", (60.325, 62.23), "Logic supply", kind="tp")
P("J4", "HDR_AUX_3V3", "H2", "3V3 AUX", (24.13, 123.19, 90), "Logic supply", "",
  "Optional 3.3 V for the ESP32 dev kit. Use it on ONE motherboard only; never join two boards' 3.3 V.")

P("M9", "MOD_SIGNALGEN", "SG", "SIGNAL GENERATOR", (65.0, 40.0), "Signal generator", "",
  "Signal Generator Rev C board. J1/J2 are on the primary side; J3 is channel 1, J4 is channel 2.", kind="module")
X("M9.J1.1", "M9.J2.1", "M9.J2.4", "M9.J2.5")

P("U1", "Pico_2_W", "PICO", "Pico 2 W", (3.81, 111.125, 90), "Controller", "SC1634",
  "Raspberry Pi Pico 2 W on 2x 1x20 female headers. USB faces the left board edge.")
P("D1", "D_Schottky", "SMA", "SS14", (8.89, 86.36), "Controller", "SS14",
  "Keeps USB 5 V off the 3.3 V logic rail when the Pico is plugged into a computer.")
P("C3", "C", "C1206", C22U[0], (16.51, 80.01), "Controller", C22U[1])
P("C4", "C", "C", "100n", (15.24, 89.2), "Controller", "C0805C104K5RACTU")
for i, (x, pin) in enumerate([(55.88, 21), (49.53, 22), (43.18, 24)]):       # GP16, GP17, GP18
    P("R%d" % (1 + i), "R", "R", "0R DNP", (x, 82.55), "Controller", "",
      "Address bit %d. Leave open for 0; fit a 0 ohm link (or a solder blob) for 1." % i, kind="link")
    P("R%d" % (4 + i), "R", "R", "4.7k", (x, 87.63), "Controller", R_MPN % "4K7")
    N("ADDR%d" % i, "U1.%d" % pin, "R%d.1" % (1 + i), "R%d.1" % (4 + i))
P("R7", "R", "R", "4.7k", (24.13, 117.475, 90), "Controller", R_MPN % "4K7")
P("R8", "R", "R", "4.7k", (26.67, 117.475, 90), "Controller", R_MPN % "4K7")
P("J3", "HDR_I2C", "H3", "I2C TO ESP32", (10.16, 123.19, 90), "Controller", "",
  "3-wire cable to the ESP32-S3 dev kit: GND, SDA (ESP32 GPIO 8), SCL (ESP32 GPIO 18).")
N("VSYS", "D1.1", "U1.39", "C3.1")
PICO3V3 = ["U1.36", "C4.1", "R1.2", "R2.2", "R3.2", "R7.1", "R8.1"]
N("I2C_SDA", "U1.9", "U1.26", "R7.2", "J3.2")      # GP6 (channel 1 slave) and GP20 (channel 2 slave)
N("I2C_SCL", "U1.10", "U1.27", "R8.2", "J3.3")     # GP7 and GP21
N("SG_SCLK", "U1.4", "M9.J1.4")
N("SG_MOSI", "U1.5", "M9.J1.5")
N("SG_CS1", "U1.6", "M9.J1.6")
N("SG_CS2", "U1.7", "M9.J2.6")
N("SG_FLT1", "U1.11", "M9.J1.7")
N("SG_FLT2", "U1.12", "M9.J2.7")
N("3V3_LOGIC", "M3.J2.1", "C2.1", "TP3.1", "J4.1", "D1.2", "M9.J1.2", "M9.J2.2")
X(*["U1.%d" % n for n in (2, 14, 15, 16, 17, 20, 25, 29, 30, 34, 35, 37, 40)])

GND = ["J1.2", "C1.2", "TP2.1", "M1.J1.2", "M1.J2.2", "M2.J1.2", "M2.J2.2", "M3.J1.2", "M3.J2.2", "C2.2", "J4.2",
       "M9.J1.3", "M9.J2.3", "C3.2", "C4.2", "R4.2", "R5.2", "R6.2", "J3.1"]
GND += ["U1.%d" % n for n in (3, 8, 13, 18, 23, 28, 33, 38)]

# ------------------------------------------------------------------ the two channels
CHANNELS = [
    dict(n=1, bb="M1", iso_y=12.065, cin=(71.12, 19.05), cout=(92.71, 13.0, 90), pre_y=24.13, boost=(95.0, 5.0),
         amc_y=32.385, row=33.02, cvdd2_y=32.385, adc=(31, 36.83),
         split=(147.0, 34.0, 90), howl=(172.0, 10.0), term=(237.49, 22.86), tp_mid=(237.49, 34.29), tp_iso=(127.0, 37.465), sg=3,
         en_pin=1, opto_y=21.0, lock=(233.68, 45.72), rpd=(233.68, 40.0)),
    dict(n=2, bb="M2", iso_y=154.94, cin=(71.12, 147.955), cout=(92.71, 155.5, 90), pre_y=166.37, boost=(95.0, 148.5),
         amc_y=174.625, row=176.53, cvdd2_y=176.53, adc=(32, 24.13),
         split=(147.0, 91.5, 270), howl=(172.0, 96.0), term=(237.49, 108.585), tp_mid=(237.49, 120.015), tp_iso=(127.0, 138.43), sg=4,
         en_pin=19, opto_y=162.5, lock=(233.68, 131.5), rpd=(233.68, 126.0)),
]
for c in CHANNELS:
    n, k = c["n"], c["n"] - 1
    b = "Channel %d" % n
    U, MB, MS, MH = "U%d" % (2 + k), "M%d" % (4 + k), "M%d" % (6 + k), "M%d" % (10 + k)
    cin, cout, ra, rb = "C%d" % (5 + 2 * k), "C%d" % (6 + 2 * k), "R%d" % (9 + 2 * k), "R%d" % (10 + 2 * k)
    jo, tpm, tpi = "J%d" % (5 + k), "TP%d" % (4 + 2 * k), "TP%d" % (5 + 2 * k)
    ch = "CH%d_" % n
    P(U, "GAPTEC_2S7BE_0312S3U", "ISO", "2S7BE_0312S3U", (72.39, c["iso_y"]), b, "2S7BE_0312S3U",
      "Isolated 3.3 V to 12 V, 2 W. This part is the isolation barrier of channel %d: pins 1-2 primary, 5-7 channel." % n)
    P(cin, "C", "C1206", C22U[0], c["cin"], b, C22U[1])
    P(cout, "C", "C1206", C10U[0], c["cout"], b, C10U[1])
    P(ra, "R", "R2512", "100R 1W", (87.0, c["pre_y"], 90), b, "CRCW2512100RFKEG",
      "Preload, 200 ohm total across the 12 V output (0.72 W). Kept from the existing design.")
    P(rb, "R", "R2512", "100R 1W", (92.0, c["pre_y"], 90), b, "CRCW2512100RFKEG",
      "Preload, 200 ohm total across the 12 V output (0.72 W). Kept from the existing design.")
    P(MB, "MOD_BOOST", "BOOST", "BOOST CH%d" % n, c["boost"], b, "",
      "Boost 79.7 V board. The two extra holes take C5's leads if they are left long (support and a second connection).", kind="module")
    P(MS, "MOD_SPLITTER", "SPLIT", "SPLITTER CH%d" % n, c["split"], b, "", "Rail Splitter board.", kind="module")
    P(MH, "MOD_HOWLAND", "HOWL", "HOWLAND CH%d" % n, c["howl"], b, "",
      "Howland Pump Rev B board on four M3 standoffs (use nylon hardware).", kind="module")
    P(jo, "TERM_ELECTRODES", "TERM", "ELECTRODES CH%d" % n, (c["term"][0], c["term"][1], 90), b, "1729128",
      "Channel %d output. Pin 1 = current output, pin 2 = MID (return)." % n)
    P(tpm, "TestPoint", "TP", "MID%d" % n, c["tp_mid"], b, kind="tp")
    P(tpi, "TestPoint", "TP", "ISO 3V3 CH%d" % n, c["tp_iso"], b, kind="tp")
    # isolated voltage sense: divider across the electrode terminals -> AMC0330R -> Pico ADC.
    # AMC0330R replaced AMC1350 on 2026-11-16 (AMC1350 unobtainable until 2027). Same DWV package, but pin 6 is
    # REFIN (tied to the Pico's 3.3 V, which is also its ADC reference) and the input is +/-1 V, high impedance.
    UA, rt, rbm, rs, rf = "U%d" % (4 + k), "R%d" % (13 + 4 * k), "R%d" % (14 + 4 * k), "R%d" % (15 + 4 * k), "R%d" % (16 + 4 * k)
    cv1, cv2, cf = "C%d" % (9 + 3 * k), "C%d" % (10 + 3 * k), "C%d" % (11 + 3 * k)
    P(UA, "AMC0330R", "DWV", "AMC0330R", (79.0575, c["amc_y"], 180), b, "AMC0330RDWVR",
      "Isolation amplifier, +/-1 V input, single-ended output set by REFIN. Bridges the gap: pins 1-4 are on channel %d, pins 5-8 on the primary side." % n)
    P(rt, "R", "R", "1M 0.1%", (111.125, c["row"]), b, "RT0805BRD071ML", "Sense divider, top. Sees the full electrode voltage.")
    P(rbm, "R", "R", "30k 0.1%", (104.775, c["row"]), b, "ERA-6AEB303V", "Sense divider, bottom: 34.3 V at the port per volt at the amplifier input (+/-1 V linear, clips at 1.28 V = 44 V).")
    P(rs, "R", "R", "4.7R", (98.425, c["row"]), b, R_MPN % "4R7", "Filters the amplifier's supply, taken from the Signal Generator's isolated 3.3 V.")
    P(cv1, "C", "C", "1u 16V", (92.075, c["row"]), b, "C0805C105K4RACTU")
    P(cv2, "C", "C", "1u 16V", (66.0, c["cvdd2_y"]), b, "C0805C105K4RACTU")
    P(rf, "R", "R", "1k", (c["adc"][1], 87.63), b, R_MPN % "1K", "Anti-alias filter into the Pico ADC (1k, 1 nF, 160 kHz).")
    P(cf, "C", "C", "1n C0G", (c["adc"][1], 82.55), b, "C0805C102J5GACTU")
    N(ch + "SNS", rt + ".2", rbm + ".1", UA + ".2")
    N(ch + "SNS_VDD", rs + ".2", cv1 + ".1", UA + ".1")
    N("VSENSE%d_RAW" % n, UA + ".7", rf + ".1")
    N("ADC_CH%d" % n, rf + ".2", cf + ".1", "U1.%d" % c["adc"][0])
    GND += [UA + ".5", cv2 + ".2", cf + ".2"]
    PICO3V3 += [UA + ".8", UA + ".6", cv2 + ".1"]
    # output enable: Pico GPIO -> optocoupler -> OPA462 E/D on the Howland board (its J4, fitted as pins).
    # The 10k pull-down holds E/D at MID (output off) whenever the Pico is not driving the LED: at power-up,
    # during reset, with no firmware, or with the Pico unplugged. LED on -> E/D = ISO 3V3 - 0.2 V -> output on.
    UO, rl, rp, ce, jl = "U%d" % (6 + k), "R%d" % (21 + 2 * k), "R%d" % (22 + 2 * k), "C%d" % (15 + k), "J%d" % (7 + k)
    P(UO, "OPTO_817", "OPTO", "LTV-817", (75.19, c["opto_y"]), b, "LTV-817",
      "Output-enable isolator (any PC817-type, DIP-4, 5 kV). Bridges the gap: pins 1-2 primary, pins 3-4 channel %d." % n)
    P(rl, "R", "R", "470", (70.5, c["opto_y"] + (4.0, 2.54)[k]), b, R_MPN % "470R", "LED current, about 4.5 mA from the Pico pin.")
    P(rp, "R", "R", "10k", c["rpd"], b, R_MPN % "10K",
      "Holds the Howland amplifier disabled until the Pico turns the optocoupler on. Do not omit.")
    P(ce, "C", "C", "10n", (c["rpd"][0], c["rpd"][1] - 4.0), b, "C0805C103K5RACTU", "Keeps noise off the enable line.")
    P(jl, "HDR_OUTPUT_OFF", "H2", "OUTPUT OFF CH%d" % n, c["lock"], b, "",
      "Hardware lock-out. Jumper cap fitted = channel %d output off whatever the firmware does." % n)
    N("OUT_EN%d" % n, "U1.%d" % c["en_pin"], rl + ".1")
    N("OUT_EN%d_LED" % n, rl + ".2", UO + ".1")
    N(ch + "EN", UO + ".3", rp + ".1", ce + ".1", MH + ".J4.1", jl + ".1")
    GND += [UO + ".2"]
    N("3V3_BB%d" % n, c["bb"] + ".J2.1", U + ".1", cin + ".1")
    GND += [U + ".2", cin + ".2"]
    N(ch + "12V", U + ".7", cout + ".1", ra + ".1", MB + ".J1.1")
    N(ch + "PRELOAD", ra + ".2", rb + ".1")
    N(ch + "HVB", U + ".5", cout + ".2", rb + ".2", MB + ".J1.2", MB + ".J2.2", MB + ".C5.2", MS + ".J1.2", MS + ".J2.3", MH + ".J1.3")
    N(ch + "HVT", MB + ".J2.1", MB + ".C5.1", MS + ".J1.1", MS + ".J2.1", MH + ".J1.1")
    N(ch + "MID", MS + ".J2.2", MH + ".J1.2", MH + ".J2.2", MH + ".J3.2", "M9.J%d.3" % c["sg"], jo + ".2", tpm + ".1",
      rbm + ".2", cv1 + ".2", UA + ".3", UA + ".4", rp + ".2", ce + ".2", MH + ".J4.2", jl + ".2")
    N(ch + "CMD", "M9.J%d.1" % c["sg"], MH + ".J2.1")
    N(ch + "OUT", MH + ".J3.1", jo + ".1", rt + ".1")
    N(ch + "ISO3V3", "M9.J%d.2" % c["sg"], tpi + ".1", rs + ".1", UO + ".4")
N("GND", *GND)
N("3V3_PICO", *PICO3V3)

for i, (x, y) in enumerate([(4.5, 4.5), (W - 4.5, 4.5), (4.5, H - 4.5), (W - 4.5, H - 4.5), (4.5, 80.0), (W - 4.5, 60.0), (W - 4.5, 140.0)]):
    P("H%d" % (i + 1), "MountingHole", "MH", "M3", (x, y), "Mechanical", kind="mech")

PARTS, NETS, NC = D.parts, D.nets, D.nc
PINNET = D.finish(BOX, STD_PINS)

# ------------------------------------------------------------------ routing and isolation
CLR, MIN_CLR, ZONE_CLR = 0.6, 0.3, 0.7
WIDTHS = [0.4, 1.0, 2.0]
VIAS = [(0.8, 0.4), (1.2, 0.6), (1.6, 0.8)]
# GND is routed as a thin track only to guarantee every pin is connected; the return current is
# carried by the ground pours on both layers.
NET_WIDTH = {"VBAT_IN": 2, "VBAT": 2, "3V3_BB1": 1, "3V3_BB2": 1, "3V3_LOGIC": 1, "VSYS": 1,
             "CH1_12V": 1, "CH2_12V": 1}
STITCH = 12                 # pour stitching via pitch, in 0.635 mm grid steps
FANOUT = {"U4": (1.27, 1.27), "U5": (1.27, 1.27)}   # exit lanes for the isolation amplifiers
E = 0.6
DOMAINS = collections.OrderedDict([
    ("PRIMARY", [(E, E), (PRIMARY_X, E), (PRIMARY_X, H - E), (E, H - E)]),
    ("CH1", [(CHANNEL_X, E), (W - E, E), (W - E, SPLIT_Y[0]), (143.0, SPLIT_Y[0]), (143.0, 56.0), (117.0, 56.0),
             (117.0, 36.5), (CHANNEL_X, 36.5)]),
    ("CH2", [(CHANNEL_X, 143.5), (117.0, 143.5), (117.0, 120.0), (143.0, 120.0), (143.0, SPLIT_Y[1]), (W - E, SPLIT_Y[1]),
             (W - E, H - E), (CHANNEL_X, H - E)]),
])
POURS = [dict(net="GND", domain="PRIMARY", layers=(0, 1)), dict(net="CH1_MID", domain="CH1", layers=(0, 1)),
         dict(net="CH2_MID", domain="CH2", layers=(0, 1))]
KEEPOUTS = []
NETCLASSES = {"CH1": dict(clearance=0.6, patterns=["/CH1_*"]), "CH2": dict(clearance=0.6, patterns=["/CH2_*"])}
DRU = """(version 1)
(rule "Isolation between primary, channel 1 and channel 2"
  (constraint clearance (min 4.0mm))
  (condition "A.NetClass != B.NetClass"))
"""


def net_domain(net):
    return "CH1" if net.startswith("CH1_") else "CH2" if net.startswith("CH2_") else "PRIMARY"


# ------------------------------------------------------------------ silkscreen
GAP_X = (PRIMARY_X + CHANNEL_X) / 2
GAP_Y = sum(SPLIT_Y) / 2
SILK_LINES = [(GAP_X, 1.5, GAP_X, 5.5), (GAP_X, 142.0, GAP_X, 148.5),
              (145.0, GAP_Y, W - 1.5, GAP_Y)]
SILK_TEXTS = [
    ("BRAIN STIM MOTHERBOARD REV C", 34.0, 133.0, 1.6, 0),
    ("2-CHANNEL INTEGRATOR  " + DATE, 34.0, 136.5, 1.2, 0),
    ("PRIMARY SIDE (BATTERY GND)", 34.0, 141.0, 1.2, 0),
    ("ADDR: OPEN = 0x50/51, A1 FITTED = 0x52/53", 34.0, 145.0, 1.0, 0),
    ("CHANNEL 1 - ISOLATED, 80 V", 200.0, 4.0, 1.4, 0),
    ("CHANNEL 2 - ISOLATED, 80 V", 200.0, H - 4.0, 1.4, 0),
    ("ISOLATION GAP - KEEP CLEAR", 196.0, GAP_Y - 1.4, 1.0, 0),
]
MOD_PINS = {
    "MOD_BUCKBOOST": {"J1.1": "BAT+", "J1.2": "GND", "J2.1": "3V3", "J2.2": "GND"},
    "MOD_BOOST": {"J1.1": "+12", "J1.2": "HV-", "J2.1": "HV+", "J2.2": "HV-", "C5.1": "C5+", "C5.2": "C5-"},
    "MOD_SPLITTER": {"J1.1": "HV+", "J1.2": "HV-", "J2.1": "+40", "J2.2": "MID", "J2.3": "-40"},
    "MOD_HOWLAND": {"J1.1": "+40", "J1.2": "MID", "J1.3": "-40", "J2.1": "CMD", "J2.2": "MID", "J3.1": "OUT", "J3.2": "MID", "J4.1": "E/D", "J4.2": "MID"},
    "MOD_SIGNALGEN": {"J1.1": "NC", "J1.2": "3V3", "J1.3": "GND", "J1.4": "SCK", "J1.5": "MOSI", "J1.6": "CS1", "J1.7": "FLT1",
                      "J2.1": "NC", "J2.2": "3V3", "J2.3": "GND", "J2.4": "NC", "J2.5": "NC", "J2.6": "CS2", "J2.7": "FLT2",
                      "J3.1": "CMD1", "J3.2": "3V3i", "J3.3": "MID1", "J4.1": "CMD2", "J4.2": "3V3i", "J4.3": "MID2"},
    "GAPTEC_2S7BE_0312S3U": {"1": "+IN", "2": "-IN", "5": "-OUT", "7": "+OUT"},
    "TERM_BATTERY": {"1": "+", "2": "-"},
    "TERM_ELECTRODES": {"1": "OUT", "2": "MID"},
    "HDR_I2C": {"1": "GND", "2": "SDA", "3": "SCL"},
    "HDR_AUX_3V3": {"1": "3V3", "2": "GND"},
    "HDR_OUTPUT_OFF": {"1": "E/D", "2": "MID"},
}
PAD_LABELS = {(ref, pin): text for ref, p in PARTS.items() for pin, text in MOD_PINS.get(p.sym, {}).items()}


def silk_label(ref, part):
    if part.kind in ("module", "tp") or ref[0] == "J":
        return part.value
    if ref == "U1":
        return "PICO 2 W - USB THIS SIDE"
    if ref in ("U2", "U3"):
        return "ISOLATED 12V CH%d" % (int(ref[1]) - 1)
    if ref in ("U4", "U5"):
        return "V SENSE CH%d" % (int(ref[1]) - 3)
    if ref in ("U6", "U7"):
        return "OUT ENABLE CH%d" % (int(ref[1]) - 5)
    if ref in ("R1", "R2", "R3"):
        return "A%d" % (int(ref[1]) - 1)
    return {"F1": "FUSE", "D1": "SS14"}.get(ref)


def hide_ref(ref, part):
    return part.kind in ("mech", "tp")


def pin1_mark(ref, part):
    return None


def inside_label(ref):
    return False


SCH_NOTES = ("NOTES\n"
             "1. Three isolation domains. PRIMARY: battery, the 3.3 V rails, Pico, Signal Generator J1/J2. CH1 and CH2: everything after each isolated 12 V module.\n"
             "2. Nothing on this board crosses a domain. The barriers are the two GAPTEC modules and the isolators on the Signal Generator board.\n"
             "3. Each buck-boost board has one job (CH1, CH2, logic). Their 3.3 V outputs are separate nets and must never be joined.\n"
             "4. CHn_MID is that channel's isolated reference: rail splitter MID = Howland MID = Signal Generator ISO_GND = electrode return.\n"
             "5. D1 feeds the Pico's VSYS from the logic rail. Without it, plugging in USB would push about 4.7 V onto the 3.3 V rail.\n"
             "6. Address links (GP16-GP18): all open = 0x50 and 0x51 (channels 1-2). Fit R2 (A1) on the second motherboard = 0x52 and 0x53 (channels 3-4). A0 is not used: each board takes two addresses, one per channel (GP6/7 and GP20/21 are two I2C slaves on the same bus). R4-R6 pull the pins down (RP2350 erratum E9).\n"
             "7. Voltage sense: ADC volts = 1.65 + 0.0375 x electrode volts (divider 34.3:1, AMC0330R gain REFIN/2/1.28 = 1.289, REFIN = Pico 3.3 V). Linear to +/-34 V. Used for disconnect detection and impedance.\n"
             "8. Output enable: GP0 (channel 1) and GP14 (channel 2) each drive an optocoupler LED. LED off = the 10k pull-down holds the OPA462 E/D pin at MID = output stage off (160 kohm). This is the state at power-up, in reset and with no firmware. LED on = E/D about 3.1 V above MID = output on. Firmware must write DAC mid-scale before raising the pin. J7/J8 jumper fitted = output off regardless.")
BLOCK_ORDER = ["Battery input", "Buck-boost boards", "Logic supply", "Controller", "Signal generator", "Channel 1", "Channel 2", "Mechanical"]
BOM_NOTES = {"Pico_2_W": "Plus 2x 1x20 2.54 mm female header for the socket", "TERM_BATTERY": "5.08 mm screw terminal",
             "TERM_ELECTRODES": "5.08 mm screw terminal", "HDR_I2C": "2.54 mm male pin header", "HDR_AUX_3V3": "2.54 mm male pin header",
             "HDR_OUTPUT_OFF": "2.54 mm male pin header + jumper cap"}
BOM_EXTRA = [
    ["-", "(M1-M11)", "Pins to mount the modules", "", "",
     "0.64 mm square header pins for 1.0 mm holes (boost, Howland, Signal Generator J1/J2); 1.0-1.2 mm solid wire or pins for the 1.3-1.5 mm holes"],
    [8, "(M10 M11)", "M3 x 5 mm nylon standoff + screws", "", "", "Four per Howland board"],
    [3, "(R1-R3)", "0R 0805 link", "", "", "Not fitted by default. Fit R2 on the second motherboard"],
]
