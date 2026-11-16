"""Howland Pump Rev B - single source of truth for parts, nets and placement.

Same circuit, outline (56 x 70 mm) and J1 / J2 positions as Anish's board
(../../Anish_Work/HowlandPump-AnishWork.kicad_pcb). Changes are listed in
boards/Howland_Pump/HowlandPump_RevB_README.md.

Build:  sh tools/kicad_gen/build.sh boards/Howland_Pump/kicad/Peter_Work/gen/design.py
Coordinates are millimetres, origin at the top-left board corner.
"""
import collections

from common import Design, STD_PINS

PROJECT = "HowlandPump_RevB"
LIB = "HowlandRevB"
REV = "B"
DATE = "2026-11-11"
TITLE = "Howland Pump"
SUBTITLE = "Improved Howland current source, OPA462, +/-40 V rails about MID, 5 mA full scale"
W, H = 56.0, 70.0
OX, OY = 30.48, 30.48
THICKNESS = 1.6

D = Design(PROJECT)
D.fp = {
    "R": "R_1206_3216Metric", "C": "C_1206_3216Metric", "U": "TI_SO-PowerPAD-8",
    "RV": "Potentiometer_Bourns_3296W_Vertical", "MH": "MountingHole_3.2mm_M3",
    "H2": "PinHeader_1x02_P2.54mm_Vertical", "H3": "PinHeader_1x03_P2.54mm_Vertical",
}
FP_COPY = {
    D.fp["R"]: "Resistor_SMD", D.fp["C"]: "Capacitor_SMD", D.fp["U"]: "Package_SO",
    D.fp["RV"]: "Potentiometer_THT", D.fp["MH"]: "MountingHole",
    D.fp["H2"]: "Connector_PinHeader_2.54mm", D.fp["H3"]: "Connector_PinHeader_2.54mm",
}
FP_GEN, FP_EXTRACT, MODULE_FP = {}, {}, {}

STD_SYM = {"R": "Device", "C": "Device", "R_Potentiometer_Trim": "Device", "MountingHole": "Mechanical"}
BOX = {
    "OPA462IDDA": ([("3", "+IN"), ("2", "-IN"), ("8", "E/D"), ("1", "E/D_COM")],
                   [("7", "V+"), ("6", "OUT"), ("4", "V-"), ("9", "PAD_V-"), ("5", "FLAG")]),
    "HDR_RAILS": ([("1", "+40V"), ("2", "MID"), ("3", "-40V")], []),
    "HDR_CMD": ([("1", "CMD"), ("2", "MID")], []),
    "HDR_OUT": ([("1", "OUT"), ("2", "MID")], []),
    "HDR_EN": ([("1", "E/D"), ("2", "MID")], []),
}
BOX_PREFIX = {"OPA462IDDA": "U"}
P, N, X = D.P, D.N, D.X

# ---- amplifier
P("U1", "OPA462IDDA", "U", "OPA462IDDA", (41.91, 33.655), "Amplifier", "OPA462IDDA",
  "TI DDA0008B land pattern. Thermal pad is tied to -40 V, as the datasheet requires.")
P("C1", "C", "C", "30p C0G", (45.52, 23.02, 90), "Amplifier", "", "E/D pin noise filter, per the OPA462 datasheet.")
P("C2", "C", "C", "100n 100V", (10.795, 45.05, 90), "Amplifier")
P("C3", "C", "C", "100n 100V", (24.765, 42.05, 90), "Amplifier")
P("C5", "C", "C", "1u 100V", (47.9, 29.3), "Amplifier", "", "New in Rev B: +40 V bypass next to the op amp.")
P("C6", "C", "C", "1u 100V", (35.0, 37.6), "Amplifier", "", "New in Rev B: -40 V bypass next to the op amp.")
P("R5", "R", "R", "100k 0.1%", (51.56, 38.52), "Amplifier", "TNPW1206100KBEEA")
P("R6", "R", "R", "100k 0.1%", (48.52, 56.02), "Amplifier", "TNPW1206100KBEEA")
P("C4", "C", "C", "10p C0G", (51.56, 41.6), "Amplifier", "",
  "New in Rev B: feedback compensation across R5. Tune 4.7-22 pF on the bench.")
P("J4", "HDR_EN", "H2", "ENABLE", (36.195, 26.035, 90), "Amplifier", "",
  "New in Rev B. Open = amplifier on. Jumper cap fitted = output disabled (about 160 kohm).")

# ---- input and positive feedback
P("J2", "HDR_CMD", "H2", "CMD IN", (5.03, 38.02), "Input and feedback", "", "Same position as Rev A.")
P("R1", "R", "R", "100k 0.1%", (5.03, 31.52, 90), "Input and feedback", "TNPW1206100KBEEA")
P("R12", "R", "R", "30k", (5.03, 25.56, 90), "Input and feedback")
P("RV1", "R_Potentiometer_Trim", "RV", "10k 25-turn", (20.0, 27.0), "Input and feedback", "3296W-1-103LF",
  "New in Rev B: balance trimmer. Adjust until the current is the same into 2 kohm and 5 kohm.")
P("R11", "R", "R", "18k", (6.53, 19.52), "Input and feedback", "", "Was 20k in Rev A.")
for ref, x in (("R10", 12.03), ("R9", 18.02), ("R8", 23.02), ("R7", 28.02), ("R2", 34.52)):
    P(ref, "R", "R", "9.1k", (x, 19.02), "Input and feedback")

# ---- output
P("R13", "R", "R", "330", (51.52, 27.49, 270), "Output", "", "Was 300 in Rev A.")
P("R4", "R", "R", "330", (51.52, 20.52, 270), "Output", "", "Was 200 in Rev A.")
P("Rload1", "R", "R", "2k DNP", (40.52, 20.52, 90), "Output", "", "Bench test load only. Do not populate.")
P("J3", "HDR_OUT", "H2", "OUT", (40.0, 8.0, 90), "Output", "", "New in Rev B: output connector.")

# ---- power
P("J1", "HDR_RAILS", "H3", "RAILS", (17.52, 46.13, 180), "Power", "", "Same position as Rev A.")
for i, (x, y) in enumerate([(4, 4), (W - 4, 4), (4, H - 4), (W - 4, H - 4)]):
    P("H%d" % (i + 1), "MountingHole", "MH", "M3", (x, y), "Mechanical", kind="mech")

N("+40", "J1.1", "U1.7", "C2.1", "C5.1")
N("-40", "J1.3", "U1.4", "U1.9", "C3.2", "C6.2")
N("MID", "J1.2", "J2.2", "J3.2", "J4.2", "R6.1", "Rload1.1", "U1.1", "C1.2", "C2.2", "C3.1", "C5.2", "C6.1")
N("CMD", "J2.1", "R1.1")
N("VP", "R1.2", "R12.1", "U1.3")
N("VN", "R5.1", "R6.2", "U1.2", "C4.1")
N("AMP_OUT", "U1.6", "R5.2", "R13.2", "C4.2")
N("SENSE_MID", "R13.1", "R4.2")
N("OUT", "R4.1", "R2.2", "Rload1.2", "J3.1")
N("FB1", "R2.1", "R7.2")
N("FB2", "R7.1", "R8.2")
N("FB3", "R8.1", "R9.2")
N("FB4", "R9.1", "R10.2")
N("FB5", "R10.1", "R11.2")
N("FB6", "R11.1", "RV1.3", "RV1.2")
N("FB7", "RV1.1", "R12.2")
N("E_D", "U1.8", "C1.1", "J4.1")
X("U1.5")

PARTS, NETS, NC = D.parts, D.nets, D.nc
PINNET = D.finish(BOX, dict(STD_PINS, R_Potentiometer_Trim=["1", "2", "3"]))

# ---- routing
# 0.4 mm clearance: every track is under solder mask and carries milliamps; the tightest
# spacing on the board is the op amp's own pins (0.65 mm), which the package fixes.
CLR, MIN_CLR, ZONE_CLR = 0.4, 0.4, 0.5
WIDTHS = [0.3]
VIAS = [(0.8, 0.4)]
NET_WIDTH = {}
DOMAINS = collections.OrderedDict(ALL=[(0.6, 0.6), (W - 0.6, 0.6), (W - 0.6, H - 0.6), (0.6, H - 0.6)])
POURS = [dict(net="MID", domain="ALL", layers=(0, 1))]
KEEPOUTS, SILK_LINES, NETCLASSES, DRU = [], [], {}, ""
STITCH = 8                 # pour stitching via pitch, in 0.635 mm grid steps
FANOUT = {"U1": (1.27, 1.27)}   # (exit-lane length beyond each pad, extra length on odd pins), mm


def net_domain(net):
    return "ALL"


# ---- silkscreen
SILK_TEXTS = [
    ("HOWLAND PUMP REV B", 28.0, 61.0, 1.3, 0),
    (DATE, 28.0, 64.0, 1.0, 0),
    ("RV1: SET SAME CURRENT", 20.0, 33.0, 0.9, 0),
    ("INTO 2K AND 5K", 20.0, 35.0, 0.9, 0),
    ("J4 JUMPER ON = OUTPUT OFF", 38.0, 49.0, 0.9, 0),
]
PAD_LABELS = {("J1", "1"): "+40", ("J1", "2"): "MID", ("J1", "3"): "-40", ("J2", "1"): "CMD", ("J2", "2"): "MID",
              ("J3", "1"): "OUT", ("J3", "2"): "MID", ("J4", "1"): "E/D", ("J4", "2"): "MID"}


def silk_label(ref, part):
    return {"RV1": "BALANCE", "Rload1": "DNP"}.get(ref)


def hide_ref(ref, part):
    return part.kind == "mech"


def pin1_mark(ref, part):
    return None


def inside_label(ref):
    return False


SCH_NOTES = ("NOTES\n"
             "1. Balance: the chain R2+R7+R8+R9+R10+R11+RV1+R12 must equal R1 minus the sense resistance (R4+R13). "
             "With 330+330 that is 99.34k; RV1 spans 93.5k to 103.5k.\n"
             "2. Full scale: I = 1.515 mA per volt of command, so +/-3.3 V gives +/-5.0 mA. Fitting R13 = 300 and R4 = 200 restores the Rev A scale (2.0 mA/V, 6.6 mA).\n"
             "3. Rev A's chain was 95.5k, 4k short of balance. That gives a negative output resistance of about -24k: stable into 2k, but it latches rail to rail with no load.\n"
             "4. J4 open = enabled (internal pull-up). J4 shorted pulls E/D to MID and disables the output stage.\n"
             "5. MID is this channel's isolated reference. Never connect it to another channel's MID or to system ground.")
BLOCK_ORDER = ["Amplifier", "Input and feedback", "Output", "Power", "Mechanical"]
BOM_NOTES = {"HDR_RAILS": "2.54 mm male pin header", "HDR_CMD": "2.54 mm male pin header", "HDR_OUT": "2.54 mm male pin header",
             "HDR_EN": "2.54 mm male pin header, top side", "OPA462IDDA": "Solder the thermal pad"}
BOM_EXTRA = [[1, "(J4)", "2.54 mm jumper cap", "", "", "Fit to disable the output while wiring"]]
