"""Plot the exported waveforms (time/value column pairs) as a three-panel PNG."""
import sys
from PIL import Image, ImageDraw, ImageFont
src, dst = sys.argv[1], sys.argv[2]
cols = None
for ln in open(src):
    v = [float(x) for x in ln.split()]
    if cols is None: cols = [[] for _ in v]
    for c, x in zip(cols, v): c.append(x)
t = [x * 1e3 for x in cols[0]]
vload, ildcol, vcmd, vp, vn, v12, v33, vbat = (cols[i] for i in (1, 3, 5, 7, 9, 11, 13, 15))
iload = [(a - 2000 * b) / 2000 * 1e3 for a, b in zip(vload, ildcol)]   # current in RLa, mA
TSTEP = 7.0
W, H = 1800, 1320
im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im)
def font(sz, bold=False):
    for f in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        try: return ImageFont.truetype(f, sz)
        except Exception: pass
    return ImageFont.load_default()
INK, MUTE, GRID = (30, 30, 30), (110, 110, 110), (225, 225, 225)
d.text((90, 28), "One channel, battery to electrodes: simulated output", fill=INK, font=font(34, True))
d.text((90, 74), "2 kHz, 5 mA peak requested. Load is 2 kΩ until 7 ms, then 5 kΩ.", fill=MUTE, font=font(24))
def panel(y0, h, title, ylab, ymin, ymax, yticks, series, notes=()):
    x0, x1 = 150, W - 330
    d.text((x0, y0 - 40), title, fill=INK, font=font(26, True))
    X = lambda v: x0 + (v - t[0]) / (t[-1] - t[0]) * (x1 - x0)
    Y = lambda v: y0 + h - (v - ymin) / (ymax - ymin) * h
    for yt in yticks:
        d.line([(x0, Y(yt)), (x1, Y(yt))], fill=GRID, width=1)
        d.text((x0 - 12, Y(yt)), ("%g" % yt), fill=MUTE, font=font(22), anchor="rm")
    for xt in range(0, 13, 2):
        d.line([(X(xt), y0), (X(xt), y0 + h)], fill=GRID, width=1)
        d.text((X(xt), y0 + h + 8), "%d" % xt, fill=MUTE, font=font(22), anchor="mt")
    d.line([(X(TSTEP), y0), (X(TSTEP), y0 + h)], fill=(150, 150, 150), width=2)
    d.rectangle([x0, y0, x1, y0 + h], outline=(90, 90, 90), width=2)
    d.text((40, y0 + h / 2), ylab, fill=MUTE, font=font(22), anchor="lm")
    for k, (lab, data, col) in enumerate(series):
        step = max(1, len(data) // 6000)
        pts = [(X(t[i]), Y(data[i])) for i in range(0, len(data), step)]
        d.line(pts, fill=col, width=3)
        d.text((x1 + 16, Y(data[-1]) if len(series) > 1 else y0 + 14), lab, fill=col, font=font(22, True), anchor="lm")
    for (xv, yv, s) in notes:
        d.text((X(xv), Y(yv)), s, fill=INK, font=font(22), anchor="mm")
    return y0 + h
BLUE, ORANGE, GREEN, PURPLE, RED = (36, 99, 190), (214, 110, 20), (30, 140, 80), (120, 70, 170), (200, 50, 50)
def pk(data, a, b):
    seg = [data[i] for i in range(len(t)) if a <= t[i] <= b]
    return max(seg), min(seg)
i2, i5 = pk(iload, 3, 7), pk(iload, 8, 12)
v2, v5 = pk(vload, 3, 7), pk(vload, 8, 12)
panel(170, 290, "Electrode current (through the load)", "mA", -7.5, 7.5, [-5, -2.5, 0, 2.5, 5],
      [("", iload, BLUE)],
      [(4.5, 6.5, "2 kΩ load: ±%.2f mA" % ((i2[0] - i2[1]) / 2)), (9.5, 6.5, "5 kΩ load: ±%.2f mA" % ((i5[0] - i5[1]) / 2))])
panel(560, 290, "Electrode voltage (OUT to MID)", "V", -40, 40, [-40, -20, 0, 20, 40],
      [("", vload, ORANGE)],
      [(4.5, 33, "±%.1f V" % ((v2[0] - v2[1]) / 2)), (9.5, 33, "±%.1f V" % ((v5[0] - v5[1]) / 2))])
panel(950, 290, "Supply chain", "V", -50, 50, [-40, -20, 0, 20, 40],
      [("+40 V rail (%.2f V)" % vp[-1], vp, RED), ("−40 V rail (%.2f V)" % vn[-1], vn, BLUE),
       ("Isolated 12 V (%.1f V)" % v12[-1], v12, GREEN), ("Battery (%.2f V)" % vbat[-1], vbat, PURPLE)])
d.text((150 + (W - 480) / 2, 950 + 290 + 44), "Time (ms)", fill=MUTE, font=font(22), anchor="mt")
d.text((1482, 950 + 290 + 44), "3.3 V rail: %.2f V" % v33[-1], fill=MUTE, font=font(22), anchor="lt")
im.save(dst)
print("2k: +-%.3f mA, +-%.2f V | 5k: +-%.3f mA, +-%.2f V" % ((i2[0]-i2[1])/2, (v2[0]-v2[1])/2, (i5[0]-i5[1])/2, (v5[0]-v5[1])/2))
print("rails %.2f %.2f, 12V %.2f, 3V3 %.3f, bat %.3f" % (vp[-1], vn[-1], v12[-1], v33[-1], vbat[-1]))
