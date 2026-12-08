"""One complete channel, battery to electrodes, as an LTspice schematic.

Writes BrainStim_OneChannel.asc, the netlist LTspice will build from it, and a preview PNG.
"""
import sys, os
from asc import Sch

OUT = sys.argv[1]
s = Sch()
HID = set()   # parts whose long value text is hidden on the sheet


def RV(n, v, x, y): return s.add("res", n, v, (x, y))                 # (x,y) to (x,y+80)
def RH(n, v, x, y): return s.add("res", n, v, (x + 80, y), "R90")     # (x,y) to (x+80,y)
def CV(n, v, x, y): return s.add("cap", n, v, (x, y))                 # (x,y) to (x,y+64)
def CH(n, v, x, y): return s.add("cap", n, v, (x + 64, y), "R90")     # (x,y) to (x+64,y)
def LH(n, v, x, y): return s.add("ind", n, v, (x, y), "R270")         # (x,y) to (x+80,y)
def DH(n, v, x, y): return s.add("schottky", n, v, (x, y), "R270")    # anode (x,y), cathode (x+64,y)
def VV(n, v, x, y, hide=False):
    if hide: HID.add(n)
    return s.add("voltage", n, v, (x, y))                             # + (x,y), - (x,y+80)
def BV(n, v, x, y):
    HID.add(n); return s.add("bv", n, v, (x, y))                      # + (x,y), - (x,y+80)
def BID(n, v, x, y):
    HID.add(n); return s.add("bi", n, v, (x, y))                      # current flows down from (x,y)
def BIU(n, v, x, y):
    HID.add(n); return s.add("bi", n, v, (x, y + 80), "M180")         # current flows up into (x,y)
def OA(n, v, x, y): return s.add("OpAmps\\opamp2", n, v, (x - 32, y + 80))
W, F, G, T = s.wire, s.flag, s.gnd, s.text


def stub(pt, name, d):
    """Short wire from a pin to a net label; d is (dx, dy)."""
    e = (pt[0] + d[0], pt[1] + d[1])
    W(pt, e)
    if name == "0": G(e)
    else: F(e, name)


def src_right(kind, n, v, x, y, ybot):
    """Source hanging 32 below a rail at y so its name does not sit on the wire."""
    c = kind(n, v, x, y + 32)
    W((x, y), (x, y + 32)); W((x, y + 112), (x, ybot))
    return c


# ======================= ROW 1: battery, Buck-Boost, isolated 12 V, Boost power stage ==========
Y0, Y1 = 0, 224
# --- Battery + Buck-Boost (TPS63001, averaged) ---
src_right(VV, "Vbat", "3.7", 0, Y0, Y1)
W((0, Y0), (112, Y0)); RH("Rbat", "0.1", 112, Y0)
W((192, Y0), (400, Y0)); F((240, Y0), "BAT")
CV("C1bb", "10u", 288, Y0); W((288, 64), (288, Y1))
BID("Bbb_in", "I=V(V3V3,BGND)*V(BBX,V3V3)/0.05/(0.9*max(V(BAT,BGND),1))", 400, Y0); W((400, 80), (400, Y1))
src_right(BV, "Bbb_out", "V=3.3*min(1,max(0,5*(V(BAT,BGND)-1.8)))", 560, Y0, Y1)
W((560, Y0), (672, Y0)); F((624, Y0), "BBX")
RH("Rbb", "0.05", 672, Y0)
W((752, Y0), (880, Y0)); F((880, Y0), "V3V3")
CV("C2bb", "20u", 816, Y0); W((816, 64), (816, Y1))
W((0, Y1), (816, Y1)); F((64, Y1), "BGND")
RV("Rtie", "1", 144, Y1); G((144, Y1 + 80))

# --- Isolated 12 V (GAPTEC 2S7BE_0312S3U, averaged) ---
X = 1056
F((X, Y0), "V3V3"); W((X, Y0), (X + 160, Y0))
CV("C5m", "22u", X + 48, Y0); W((X + 48, 64), (X + 48, Y1))
BID("Biso_in", "I=V(ISOX,VN40)*V(ISOX,V12)/7.2/(0.8*max(V(V3V3,BGND),1))", X + 160, Y0); W((X + 160, 80), (X + 160, Y1))
W((X, Y1), (X + 160, Y1)); F((X, Y1), "BGND")
src_right(BV, "Biso_out", "V=4*V(V3V3,BGND)", X + 336, Y0, Y1)
W((X + 336, Y0), (X + 448, Y0)); F((X + 400, Y0), "ISOX")
RH("Riso_o", "7.2", X + 448, Y0)
W((X + 528, Y0), (X + 800, Y0)); F((X + 800, Y0), "V12")
CV("C6m", "10u", X + 592, Y0); W((X + 592, 64), (X + 592, Y1))
RV("R9R10m", "200", X + 688, Y0); W((X + 688, 80), (X + 688, Y1))
W((X + 336, Y1), (X + 688, Y1)); F((X + 464, Y1), "VN40")

# --- Boost power stage (LM5155 board) ---
X = 1968
F((X, Y0), "V12"); W((X, Y0), (X + 336, Y0))
CV("C9", "47u", X + 48, Y0); W((X + 48, 64), (X + 48, Y1))
CV("C1", "10u", X + 144, Y0); W((X + 144, 64), (X + 144, Y1))
RV("R6", "110k", X + 272, Y0); W((X + 272, 80), (X + 272, 112)); stub((X + 272, 96), "UVLO", (-32, 0))
RV("R10", "21.5k", X + 272, 112); W((X + 272, 192), (X + 272, Y1))
RH("Rdcr", "1.7", X + 336, Y0); W((X + 416, Y0), (X + 432, Y0))
LH("L1", "1m", X + 432, Y0)
W((X + 512, Y0), (X + 640, Y0)); F((X + 544, Y0), "SW")
m = s.add("nmos", "M1", "FDMC86240", (X + 576, 32)); W((X + 576, Y0), (X + 576, 32))
stub(m.p(2), "GATE", (-32, 0))
RV("R9", "0.27", X + 576, 128); W((X + 576, 208), (X + 576, Y1))
W((X + 576, 128), (X + 736, 128))
RH("R5", "909", X + 736, 128); W((X + 816, 128), (X + 832, 128))
RH("R4", "100", X + 832, 128)
CV("C6", "100p", X + 912, 128); W((X + 912, 192), (X + 912, Y1))
stub((X + 912, 128), "CSP", (0, -32))
DH("D1", "SS120", X + 640, Y0)
W((X + 704, Y0), (X + 1328, Y0)); F((X + 1328, Y0), "VP40")
CV("C5", "100u", X + 1040, Y0); W((X + 1040, 64), (X + 1040, 96))
RV("Resr", "0.15", X + 1040, 96); W((X + 1040, 176), (X + 1040, Y1))
CV("C8", "100n", X + 1152, Y0); W((X + 1152, 64), (X + 1152, Y1))
RV("R1", "787k", X + 1248, Y0); W((X + 1248, 80), (X + 1248, 112)); stub((X + 1248, 96), "FB", (48, 0))
RV("R2", "10k", X + 1248, 112); W((X + 1248, 192), (X + 1248, Y1))
W((X, Y1), (X + 1248, Y1)); F((X, Y1), "VN40")

# ======================= ROW 2: Boost controller (behavioural LM5155) ===========================
Y0, Y1 = 592, 736
X = 1968
VV("Vclk", "PULSE(0 1 0 5n 5n {0.9/FSW} {1/FSW})", X + 48, Y0, True)
W((X + 48, Y0 + 80), (X + 48, Y1)); stub((X + 48, Y0), "CLK", (0, -16))
VV("Vramp", "PULSE(0 1 0 {0.9/FSW} 5n 1n {1/FSW})", X + 176, Y0, True)
W((X + 176, Y0 + 80), (X + 176, Y1)); stub((X + 176, Y0), "RAMP", (0, -16))
BIU("Bslope", "I=30u*V(RAMP,VN40)", X + 304, Y0); W((X + 304, Y0 + 80), (X + 304, Y1)); stub((X + 304, Y0), "CSP", (0, -16))
BIU("Bss", "I=10u*min(1,max(0,2*(3-V(SS,VN40))))", X + 448, Y0); W((X + 448, Y0 + 80), (X + 448, Y1))
W((X + 448, Y0), (X + 560, Y0)); stub((X + 496, Y0), "SS", (0, -16))
CV("C7", "47u", X + 560, Y0); W((X + 560, Y0 + 64), (X + 560, Y1))
BIU("Bea", "I=2m*(min(V(SS,VN40),1)-V(FB,VN40))-10m*max(V(COMP,VN40)-2.5,0)+10m*max(-V(COMP,VN40),0)", X + 688, Y0)
W((X + 688, Y0 + 80), (X + 688, Y1))
W((X + 688, Y0), (X + 928, Y0)); stub((X + 736, Y0), "COMP", (0, -16))
RV("R8", "191k", X + 800, Y0)
CV("C3", "47n", X + 800, Y0 + 80)
CV("C2", "68p", X + 928, Y0); W((X + 928, Y0 + 64), (X + 928, Y1))
src_right(BV, "Btrip", "V=u(V(CLK,VN40)-0.5)*max(u(V(TRIP,VN40)-0.5),max(u(V(CSP,VN40)+0.04*V(RAMP,VN40)-(V(COMP,VN40)-0.3)/10),u(V(CSP,VN40)-0.1)))", X + 1056, Y0, Y1)
W((X + 1056, Y0), (X + 1168, Y0))
RH("Rtrip", "1k", X + 1168, Y0); W((X + 1248, Y0), (X + 1280, Y0))
CV("Ctrip", "20p", X + 1280, Y0); W((X + 1280, Y0 + 64), (X + 1280, Y1)); stub((X + 1280, Y0), "TRIP", (0, -16))
src_right(BV, "Bgate", "V=6.85*u(V(CLK,VN40)-0.5)*u(0.5-V(TRIP,VN40))*u(V(UVLO,VN40)-1.5)", X + 1408, Y0, Y1)
W((X + 1408, Y0), (X + 1520, Y0))
RH("Rg", "5", X + 1520, Y0); stub((X + 1600, Y0), "GATE", (32, 0))
W((X + 48, Y1), (X + 1408, Y1)); F((X + 112, Y1), "VN40")

# ======================= ROW 3: Rail Splitter, Signal Generator, Howland, load ==================
YB = 1104
# --- Rail Splitter (OPA455) ---
RV("R1s", "100k", 64, YB + 32); stub((64, YB + 32), "VP40", (0, -16))
RV("R2s", "100k", 64, YB + 112); stub((64, YB + 192), "VN40", (0, 16))
u = OA("U2", "OPA455", 224, YB + 32)
W((64, YB + 112), u.p(1))
W(u.p(2), (160, YB + 80), (160, YB), (288, YB), (288, YB + 96)); W(u.p(5), (288, YB + 96), (320, YB + 96))
stub(u.p(3), "VP40", (0, -16)); stub(u.p(4), "VN40", (0, 16))
RH("R3s", "49.9", 320, YB + 96)
W((400, YB + 96), (688, YB + 96), (688, YB + 128)); G((688, YB + 128))
for nm_t, nm_b, v, x in (("C3s", "C4s", "10u", 496), ("C1s", "C2s", "100n", 592)):
    CV(nm_t, v, x, YB + 32); CV(nm_b, v, x, YB + 96)
    stub((x, YB + 32), "VP40", (0, -16)); stub((x, YB + 160), "VN40", (0, 16))
CV("C6s", "100n", 800, YB + 64); stub((800, YB + 64), "VP40", (0, -16)); stub((800, YB + 128), "VN40", (0, 16))

# --- Signal Generator (DAC8830 + OPA2192) ---
X = 1024
for i, (nm, v, lab) in enumerate((("V5P", "5", "P5"), ("V5N", "-5", "N5"), ("V3R", "3.3", "VREF33"))):
    x = X + 112 * i
    VV(nm, v, x, YB + 16); stub((x, YB + 16), lab, (0, -16)); stub((x, YB + 96), "0", (0, 16))
ua = OA("U4A", "OPA2192", X + 480, YB + 64)          # reference buffer
stub(ua.p(1), "VREF33", (-64, 0))
W(ua.p(2), (X + 416, YB + 112), (X + 416, YB + 32), (X + 544, YB + 32), (X + 544, YB + 128)); W(ua.p(5), (X + 544, YB + 128), (X + 576, YB + 128))
stub(ua.p(3), "P5", (0, -16)); stub(ua.p(4), "N5", (0, 16))
RH("R3g", "20k", X + 576, YB + 128)
ub = OA("U4B", "OPA2192", X + 752, YB + 80)          # In- (X+720,YB+128)  In+ (X+720,YB+160)  OUT (X+784,YB+144)
W((X + 656, YB + 128), ub.p(2))
W((X + 688, YB + 128), (X + 688, YB), (X + 704, YB))
RH("R6g", "20k", X + 704, YB)
W((X + 784, YB), (X + 816, YB), (X + 816, YB + 144)); W(ub.p(5), (X + 816, YB + 144), (X + 880, YB + 144)); F((X + 880, YB + 144), "CMD")
stub(ub.p(3), "P5", (0, -16)); stub(ub.p(4), "N5", (0, 16))
BV("Bdac", "V=1.65+{IPK*RSENSE/2}*min(1,time/{TRAMP})*sin(6.283185*{FREQ}*floor(time*{FS})/{FS})", X + 464, YB + 288)
W((X + 464, YB + 288), (X + 464, YB + 256), (X + 576, YB + 256)); stub((X + 464, YB + 368), "0", (0, 16))
RH("Rdac", "6.25k", X + 576, YB + 256)
W((X + 656, YB + 256), (X + 720, YB + 256), ub.p(1))

# --- Howland current source Rev B (OPA462) ---
X = 2064
u1 = OA("U1", "OPA462", X + 256, YB + 96)            # In- (X+224,YB+144)  In+ (X+224,YB+176)  OUT (X+288,YB+160)
W((X + 64, YB + 144), (X + 32, YB + 144), (X + 32, YB + 160)); G((X + 32, YB + 160))
RH("R6h", "100k", X + 64, YB + 144)
W((X + 144, YB + 144), u1.p(2))
W((X + 176, YB + 144), (X + 176, YB), (X + 192, YB))
RH("R5h", "100k", X + 192, YB)
W((X + 272, YB), (X + 320, YB), (X + 320, YB + 160)); W(u1.p(5), (X + 320, YB + 160), (X + 352, YB + 160))
W((X + 176, YB), (X + 176, YB - 96), (X + 192, YB - 96))
CH("C4h", "10p", X + 192, YB - 96)
W((X + 256, YB - 96), (X + 320, YB - 96), (X + 320, YB))
stub(u1.p(3), "VP40", (0, -16)); stub(u1.p(4), "VN40", (0, 16))
RH("R13h", "300", X + 352, YB + 160); W((X + 432, YB + 160), (X + 464, YB + 160))
RH("R4h", "300", X + 464, YB + 160)
W((X + 544, YB + 160), (X + 736, YB + 160)); F((X + 736, YB + 160), "OUT")
# command and the balance chain
F((X + 32, YB + 304), "CMD"); W((X + 32, YB + 304), (X + 64, YB + 304))
RH("R1h", "100k", X + 64, YB + 304)
W((X + 144, YB + 304), (X + 224, YB + 304)); W(u1.p(1), (X + 192, YB + 176), (X + 192, YB + 304))
x = X + 224
for nm, v in (("R12h", "30k"), ("RV1", "{TRIM}"), ("R11h", "20k"), ("R2h", "45.5k")):
    RH(nm, v, x, YB + 304); W((x + 80, YB + 304), (x + 112, YB + 304)); x += 112
W((x, YB + 304), (x, YB + 160))
# bypass capacitors
for nm_t, nm_b, v, x in (("C2h", "C3h", "100n", X + 448), ("C5h", "C6h", "1u", X + 560)):
    CV(nm_t, v, x, YB - 80); CV(nm_b, v, x, YB - 16)
    stub((x, YB - 80), "VP40", (0, -16)); stub((x, YB + 48), "VN40", (0, 16))
W((X + 448, YB - 16), (X + 688, YB - 16), (X + 688, YB)); G((X + 688, YB))

# --- Load: 2 k, stepped to 5 k ---
X = 2992
RV("RLa", "2k", X, YB + 48); stub((X, YB + 48), "OUT", (0, -16))
W((X, YB + 128), (X, YB + 144)); RV("RLb", "3k", X, YB + 144)
W((X, YB + 224), (X, YB + 256)); G((X, YB + 256))
sw = s.add("sw", "S1", "SWL", (X + 240, YB + 144))    # A, B, NC+ (x-48,y+64), NC- (x-48,y+16)
W((X, YB + 128), (X + 240, YB + 128), sw.p(1)); F((X + 112, YB + 128), "LD")
W(sw.p(2), (X + 240, YB + 240), (X, YB + 240))
stub(sw.p(3), "SWC", (-32, 0)); stub(sw.p(4), "0", (-32, 0))
VV("Vsw", "PULSE(1 0 {TSTEP} 1u 1u 1 2)", X + 368, YB + 144)
stub((X + 368, YB + 144), "SWC", (0, -16)); stub((X + 368, YB + 224), "0", (0, 16))

# ======================= text ====================================================================
T(0, -360, "Brain stimulator, one channel: battery to electrodes", 5)
T(0, -288, "Run, then click the wire OUT (electrode voltage) and the resistor RLa (electrode current).\n"
           "The ground symbol is MID, the midpoint of the +/-40 V rails. Battery-side voltages are measured from BGND.", 2)
T(0, -112, "BATTERY + BUCK-BOOST (TPS63001, averaged model)", 3)
T(1056, -112, "ISOLATED 12 V (GAPTEC 2S7BE_0312S3U, averaged)", 3)
T(1968, -112, "BOOST CONVERTER 12 V to 79.7 V (LM5155 board, switching at 396 kHz)", 3)
T(1968, 464, "BOOST CONTROLLER (behavioural model of the LM5155)", 3)
T(0, 984, "RAIL SPLITTER (OPA455)", 3)
T(1024, 984, "SIGNAL GENERATOR (DAC8830 + OPA2192)", 3)
T(2064, 920, "HOWLAND CURRENT SOURCE REV B (OPA462)", 3)
T(2992, 1016, "ELECTRODE LOAD", 3)
T(2992, 1064, "2 k, then 5 k at TSTEP", 2)
T(320, 264, "Bbb_out: 3.3 V whenever the battery is above 2 V\nBbb_in: input current = output power / (0.90 x battery voltage)\n"
            "Rtie only gives the simulator a reference for the battery side; no current flows in it", 1)
T(1184, 264, "Biso_out: 4 x input (13.2 V open circuit) behind 7.2 ohm\nBiso_in: input current = output power / (0.80 x input voltage)\n"
             "Isolation barrier: the two sides share no current path", 1)
T(1968, 792, "Vclk, Vramp: 396 kHz clock and ramp, 90 % maximum duty.   Bslope: 30 uA slope current into CS.\n"
             "Bss: 10 uA soft-start current.   Bea: error amplifier, 2 mA/V, 1.0 V reference.\n"
             "Btrip: PWM comparator, 100 mV current limit and latch.   Bgate: 6.85 V gate drive, off below the UVLO threshold.\n"
             "Right-click any B source to read its full expression.", 1)
T(1440, 1536, "Bdac: sine sampled at 312.5 kHz around 1.65 V,\namplitude IPK*RSENSE/2, ramped up over TRAMP", 1)
T(2288, 1480, "RV1 = TRIM = 3.9 k balances the pump for R4 + R13 = 600 ohm with R11 = 20 k.\nR2h stands for the five 9.1 k resistors R2, R7 to R10.", 1)

D = lambda x, y, t: T(x, y, t, 2, True)
D(0, 400, ".save V(out) V(ld) V(cmd) V(vp40) V(vn40) V(v12) V(v3v3) V(bat) V(bgnd) V(sw) V(gate) V(fb) V(comp) V(csp) I(RLa) I(L1) I(Vbat)")
T(0, 360, "Only the signals on the .save line are stored (16 MB). Delete that line to probe every node (0.5 GB).", 1)
D(0, 448, ".tran 1u 12m 0 100n")
D(0, 496, ".param FREQ=2k IPK=5m RSENSE=600 TRIM=3.9k")
D(0, 544, ".param TRAMP=2m TSTEP=7m FS=312.5k FSW=395.7k")
D(0, 592, ".ic V(VP40)=39.85 V(VN40)=-39.85 V(V12)=-27.67 V(SS)=-37.35 V(COMP)=-38.72")
D(0, 640, ".model FDMC86240 VDMOS(Rg=2 Vto=3 Rd=50m Rs=10m Kp=30 Cgdmax=200p Cgdmin=10p Cgs=1n Cjo=200p Is=10p Rb=20m)")
D(0, 688, ".model SS120 D(Is=2u Rs=0.15 N=1.2 Cjo=60p BV=200)")
D(0, 736, ".model SWL SW(Ron=0.01 Roff=100Meg Vt=0.5 Vh=0)")
T(0, 800, "FREQ: stimulation frequency.  IPK: peak electrode current.  RSENSE: R4 + R13.  TRIM: setting of trimmer RV1.\n"
          "The .ic line starts the Boost output already charged to 79.7 V. The real board takes about 4 s to\n"
          "soft-start; delete the .ic line and lengthen .tran to see that (slow).", 1)
OPA = ("* Behavioural op amp: one pole, slew limit, output swing and current limit, supply current\n"
       ".subckt %s inp inn vp vn out\n"
       "B1 vn x I=%s*tanh(%s*(V(inp)-V(inn)))\n"
       "C1 x vn 100p\n"
       "R1 x vn %s\n"
       "B2 x vn I=10m*(max(V(x)-V(vp)+%s,0)-max(V(vn)+%s-V(x),0))\n"
       "B3 vp out I=max(0,min(%s,(V(x)-V(out))/50))\n"
       "B4 out vn I=max(0,min(%s,(V(out)-V(x))/50))\n"
       "B5 vp vn I=%s*tanh(V(vp,vn)/5)\n"
       ".ends")
# name, slew current (SR x 100 pF), gm/Imax, R for 120 dB, swing headroom, current limit, supply current
T(3840, -160, "Op-amp models: 6.5 MHz, 32 V/us, 45 mA (OPA462, OPA455); 10 MHz, 20 V/us, 65 mA (OPA2192)", 2)
s.text(3840, -112, OPA % ("OPA462", "3.2m", "1.276", "245Meg", "1.5", "1.5", "45m", "45m", "3.2m"), 1, True)
s.text(3840, 208, OPA % ("OPA455", "3.2m", "1.276", "245Meg", "1.5", "1.5", "45m", "45m", "3.2m"), 1, True)
s.text(3840, 528, OPA % ("OPA2192", "2m", "3.1416", "160Meg", "0.2", "0.2", "65m", "65m", "1m"), 1, True)

s.hidden = HID
s.check()
out = []
for ln in s.asc().split("\r\n"):
    if ln.startswith("SYMATTR InstName ") and ln.split()[-1] in HID:
        out.append("WINDOW 3 24 96 Invisible 2")
    out.append(ln)
open(os.path.join(OUT, "BrainStim_OneChannel.asc"), "w", newline="").write("\r\n".join(out))
for fl in ("lt", "ng"):
    open(os.path.join(OUT, "chain_%s.cir" % fl), "w").write("* one channel, extracted from the drawing\n" + "\n".join(s.netlist(fl)) + "\n.end\n")
s.preview(os.path.join(OUT, "preview.png"), 0.6)
print(len(s.comps), "parts,", len(s.wires), "wires")
