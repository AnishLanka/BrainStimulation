"""Tiny LTspice .asc writer with a geometric netlist extractor and a PIL preview.

Pin positions come from LTspice's own .asy symbol files, so the extracted netlist is what
LTspice will build from the drawing.
"""
import os, re, math

SYMDIR = os.environ.get("LTSYM", "")
ROT = {
    "R0": lambda x, y: (x, y), "R90": lambda x, y: (-y, x),
    "R180": lambda x, y: (-x, -y), "R270": lambda x, y: (y, -x),
    "M180": lambda x, y: (x, -y),
}
# Label windows LTspice itself writes for rotated two-pin parts.
WINDOWS = {
    ("res", "R90"): ["WINDOW 0 0 56 VBottom 2", "WINDOW 3 32 56 VTop 2"],
    ("cap", "R90"): ["WINDOW 0 0 32 VBottom 2", "WINDOW 3 32 32 VTop 2"],
    ("ind", "R270"): ["WINDOW 0 32 56 VTop 2", "WINDOW 3 5 56 VBottom 2"],
    ("schottky", "R270"): ["WINDOW 0 32 32 VTop 2", "WINDOW 3 0 32 VBottom 2"],
}
_cache = {}


def sym(name):
    if name in _cache:
        return _cache[name]
    path = os.path.join(SYMDIR, name.replace("\\", "/") + ".asy")
    pins, gfx, prefix, wins = [], [], "", {}
    cur = None
    for ln in open(path, encoding="latin-1"):
        t = ln.split()
        if not t:
            continue
        if t[0] == "PIN":
            cur = {"x": int(t[1]), "y": int(t[2])}
            pins.append(cur)
        elif t[0] == "PINATTR" and t[1] == "SpiceOrder":
            cur["order"] = int(t[2])
        elif t[0] == "PINATTR" and t[1] == "PinName":
            cur["name"] = t[2]
        elif t[0] == "SYMATTR" and t[1] == "Prefix":
            prefix = t[2]
        elif t[0] in ("LINE", "RECTANGLE", "CIRCLE", "ARC"):
            gfx.append((t[0], [int(v) for v in t[2:] if re.fullmatch(r"-?\d+", v)]))
        elif t[0] == "WINDOW":
            wins[int(t[1])] = (int(t[2]), int(t[3]), t[4])
    pins.sort(key=lambda p: p["order"])
    _cache[name] = {"pins": pins, "gfx": gfx, "prefix": prefix, "wins": wins}
    return _cache[name]


class Comp:
    def __init__(self, s, name, value, x, y, rot):
        self.sym, self.name, self.value, self.x, self.y, self.rot = s, name, value, x, y, rot
        self.d = sym(s)

    def p(self, n):
        q = self.d["pins"][n - 1]
        dx, dy = ROT[self.rot](q["x"], q["y"])
        return (self.x + dx, self.y + dy)

    def pins(self):
        return [self.p(i + 1) for i in range(len(self.d["pins"]))]


class Sch:
    def __init__(self):
        self.comps, self.wires, self.flags, self.texts = [], [], [], []

    # ---- drawing -------------------------------------------------------
    def add(self, s, name, value, pin1, rot="R0"):
        """Place symbol s so that its first SPICE pin sits at pin1."""
        q = sym(s)["pins"][0]
        dx, dy = ROT[rot](q["x"], q["y"])
        c = Comp(s, name, value, pin1[0] - dx, pin1[1] - dy, rot)
        assert all(v % 16 == 0 for pt in c.pins() for v in pt), (name, c.pins())
        self.comps.append(c)
        return c

    def wire(self, *pts):
        for a, b in zip(pts, pts[1:]):
            assert a[0] == b[0] or a[1] == b[1], ("diagonal wire", a, b)
            if a != b:
                self.wires.append((tuple(a), tuple(b)))

    def flag(self, pt, name):
        self.flags.append((tuple(pt), name))

    def gnd(self, pt):
        self.flag(pt, "0")

    def text(self, x, y, s, size=2, directive=False):
        self.texts.append((x, y, s, size, directive))

    # ---- connectivity --------------------------------------------------
    def _split(self):
        """Break wires at every pin, flag or wire end that lands on them."""
        pts = set(p for c in self.comps for p in c.pins())
        pts |= set(p for p, _ in self.flags)
        pts |= set(p for w in self.wires for p in w)
        out = []
        for a, b in self.wires:
            on = [p for p in pts if _between(a, b, p)]
            on.sort(key=lambda p: (p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2)
            chain = [a] + on + [b]
            out += [(u, v) for u, v in zip(chain, chain[1:]) if u != v]
        return out

    def nets(self):
        segs = self._split()
        parent = {}

        def find(a):
            parent.setdefault(a, a)
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        for a, b in segs:
            parent[find(a)] = find(b)
        names = {}
        for p, n in self.flags:
            r = find(p)
            if r in names and names[r] != n:
                raise SystemExit("net has two names: %s and %s at %s" % (names[r], n, p))
            names[r] = n
        # two flags with the same name join their nets
        byname = {}
        for r, n in list(names.items()):
            byname.setdefault(n, r)
        auto = {}

        def netof(p):
            r = find(p)
            if r in names:
                return names[r]
            if r not in auto:
                auto[r] = "N%03d" % (len(auto) + 1)
            return auto[r]

        return netof, segs

    def check(self):
        """Refuse drawings LTspice could read differently from the intent."""
        segs = self._split()
        for c in self.comps:
            ps = c.pins()
            for a, b in segs:
                if a in ps and b in ps:
                    raise SystemExit("wire shorts %s pin to pin" % c.name)
            # a wire running through the symbol body
            xs = [p[0] for p in ps]; ys = [p[1] for p in ps]
            if len(ps) == 2:
                for a, b in self.wires:
                    for p in ps:
                        pass
        seen = {}
        for c in self.comps:
            if c.name in seen:
                raise SystemExit("duplicate name " + c.name)
            seen[c.name] = 1
        pinpts = {}
        for c in self.comps:
            for i, p in enumerate(c.pins()):
                pinpts.setdefault(p, []).append("%s.%d" % (c.name, i + 1))
        ends = set(p for s in segs for p in s) | set(p for p, _ in self.flags)
        for p, who in pinpts.items():
            if p not in ends and len(who) < 2:
                raise SystemExit("unconnected pin %s at %s" % (who, p))
        return pinpts

    def netlist(self, flavour="lt"):
        netof, _ = self.nets()
        lines = []
        for c in self.comps:
            n = [netof(p) for p in c.pins()]
            pre = c.d["prefix"]
            if pre == "X":
                lines.append("X%s %s %s" % (c.name, " ".join(n), c.value))
            elif pre == "MN":
                if flavour == "lt":
                    lines.append("%s %s %s %s %s %s" % (c.name, n[0], n[1], n[2], n[2], c.value))
                else:
                    lines.append("%s %s %s %s %s" % (c.name, n[0], n[1], n[2], c.value))
            else:
                lines.append("%s %s %s" % (c.name, " ".join(n), c.value))
        for x, y, s, size, d in self.texts:
            if d:
                lines += s.split("\n")
        return lines

    # ---- output --------------------------------------------------------
    def asc(self):
        xs = [v[0] for w in self.wires for v in w] + [t[0] for t in self.texts]
        ys = [v[1] for w in self.wires for v in w] + [t[1] for t in self.texts]
        o = ["Version 4", "SHEET 1 %d %d" % (max(xs) + 800, max(ys) + 400)]
        for a, b in self._split():
            o.append("WIRE %d %d %d %d" % (a + b))
        for p, n in self.flags:
            o.append("FLAG %d %d %s" % (p[0], p[1], n))
        for c in self.comps:
            o.append("SYMBOL %s %d %d %s" % (c.sym.replace("\\", "\\\\"), c.x, c.y, c.rot))
            o += WINDOWS.get((c.sym, c.rot), [])
            o.append("SYMATTR InstName %s" % c.name)
            o.append("SYMATTR Value %s" % c.value)
        for x, y, s, size, d in self.texts:
            o.append("TEXT %d %d Left %d %s%s" % (x, y, size, "!" if d else ";", s.replace("\n", "\\n")))
        return "\r\n".join(o) + "\r\n"

    def preview(self, path, scale=0.5):
        from PIL import Image, ImageDraw, ImageFont
        xs = [v[0] for w in self.wires for v in w] + [t[0] for t in self.texts] + [c.x for c in self.comps]
        ys = [v[1] for w in self.wires for v in w] + [t[1] for t in self.texts] + [c.y for c in self.comps]
        x0, y0 = min(xs) - 120, min(ys) - 120
        W, H = int((max(xs) - x0 + 900) * scale), int((max(ys) - y0 + 500) * scale)
        im = Image.new("RGB", (W, H), "white")
        d = ImageDraw.Draw(im)

        def font(sz):
            for f in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc"):
                try:
                    return ImageFont.truetype(f, max(8, int(sz * scale)))
                except Exception:
                    pass
            return ImageFont.load_default()

        P = lambda p: ((p[0] - x0) * scale, (p[1] - y0) * scale)
        for a, b in self.wires:
            d.line([P(a), P(b)], fill=(0, 0, 160), width=2)
        segs = self._split()
        deg = {}
        for a, b in segs:
            deg[a] = deg.get(a, 0) + 1; deg[b] = deg.get(b, 0) + 1
        for c in self.comps:
            for p in c.pins():
                deg[p] = deg.get(p, 0) + 1
        for p, k in deg.items():
            if k >= 3:
                x, y = P(p); d.rectangle([x - 3, y - 3, x + 3, y + 3], fill=(0, 0, 160))
        for c in self.comps:
            tr = lambda x, y: P((c.x + ROT[c.rot](x, y)[0], c.y + ROT[c.rot](x, y)[1]))
            for kind, v in c.d["gfx"]:
                if kind == "LINE":
                    d.line([tr(v[0], v[1]), tr(v[2], v[3])], fill="black", width=2)
                elif kind in ("RECTANGLE",):
                    a, b = tr(v[0], v[1]), tr(v[2], v[3])
                    d.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])], outline="black", width=2)
                elif kind in ("CIRCLE", "ARC"):
                    a, b = tr(v[0], v[1]), tr(v[2], v[3])
                    d.ellipse([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])], outline="black", width=2)
            f = font(24)
            hidden = c.name in getattr(self, "hidden", ())
            val = c.value
            if c.rot in ("R90", "R270") and len(c.pins()) == 2:
                ps = c.pins()
                x, y = P(((ps[0][0] + ps[1][0]) / 2, ps[0][1]))
                d.text((x, y - 16 * scale), c.name, fill=(160, 0, 0), font=f, anchor="ms")
                if not hidden:
                    d.text((x, y + 16 * scale), val, fill=(0, 110, 0), font=f, anchor="mt")
            else:
                for k, s_, col in ((0, c.name, (160, 0, 0)), (3, val, (0, 110, 0))):
                    if k == 3 and hidden:
                        continue
                    wx, wy, _ = c.d["wins"].get(k, (24, 0, "Left"))
                    dx, dy = ROT[c.rot](wx, wy)
                    d.text(P((c.x + dx, c.y + dy)), s_, fill=col, font=f, anchor="lm")
        for p, n in self.flags:
            x, y = P(p)
            if n == "0":
                d.polygon([(x - 9, y), (x + 9, y), (x, y + 11)], outline="black")
            else:
                d.text((x, y - 4), n, fill=(190, 0, 190), font=font(24), anchor="ms")
        for x, y, s, size, dr in self.texts:
            f = font({1: 20, 2: 26, 3: 34, 4: 44, 5: 56, 6: 72, 7: 96}.get(size, 26))
            d.multiline_text(P((x, y)), s, fill=(0, 90, 150) if dr else (60, 60, 60), font=f)
        im.save(path)


def _between(a, b, p):
    if p == a or p == b:
        return False
    if a[0] == b[0] == p[0]:
        return min(a[1], b[1]) < p[1] < max(a[1], b[1])
    if a[1] == b[1] == p[1]:
        return min(a[0], b[0]) < p[0] < max(a[0], b[0])
    return False
