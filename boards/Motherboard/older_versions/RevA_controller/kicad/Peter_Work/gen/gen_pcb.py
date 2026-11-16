"""Generate the Motherboard PCB from design.py: footprint library, placement, routing, zones.

Run with KiCad's bundled Python (it provides pcbnew):
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 gen/gen_pcb.py

Routing is a plain two-layer maze router on a 0.635 mm grid. Clearance is tracked on a
0.127 mm raster, so KiCad's DRC (run by gen/build.sh) is the real check of the result.
"""
import array
import collections
import heapq
import math
import os
import shutil
import sys
import time

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design as d  # noqa: E402

OUT = os.path.dirname(HERE)
PRETTY = os.path.join(OUT, d.LIB + ".pretty")
PCB = os.path.join(OUT, d.PROJECT + ".kicad_pcb")
KFP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/"
MM = pcbnew.FromMM

G = 0.635                 # routing grid
SUB = 5                   # raster cells per grid step
PX = G / SUB              # raster pitch
CLR = 0.2                 # copper clearance
W_SIG, W_PWR = 0.25, 0.6  # track widths
HW = (W_SIG / 2, W_PWR / 2)
VIA_D, VIA_H = 0.8, 0.4
EDGE = 0.5
NX, NY = int(round(d.W / PX)) + 1, int(round(d.H / PX)) + 1
NGX, NGY = int(round(d.W / G)) + 1, int(round(d.H / G)) + 1
F, B = 0, 1
KEEPOUT = (50.2, 9.4, 69.2, 18.6)     # under the ESP32 module antenna: no copper


# ------------------------------------------------------------ footprint library
def esp_footprint_text():
    n = d.FP["ESP"]
    o = ['(footprint "%s" (version 20260206) (generator "pcbnew") (generator_version "10.0") (layer "F.Cu")' % n,
         '(descr "Socket for Espressif ESP32-S3-DevKitC-1: two 1x22 2.54 mm rows 22.86 mm apart (official drawing), plus an alternate right row at 25.40 mm for clone boards")',
         '(property "Reference" "REF**" (at 11.43 -6.6 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         '(property "Value" "%s" (at 11.43 63 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))' % n,
         '(attr through_hole)']

    def line(x1, y1, x2, y2, layer, w):
        o.append('(fp_line (start %.3f %.3f) (end %.3f %.3f) (stroke (width %.2f) (type solid)) (layer "%s"))' % (x1, y1, x2, y2, w, layer))

    def rect(x1, y1, x2, y2, layer, w):
        line(x1, y1, x2, y1, layer, w)
        line(x2, y1, x2, y2, layer, w)
        line(x2, y2, x1, y2, layer, w)
        line(x1, y2, x1, y1, layer, w)

    rect(-1.27, -1.44, 24.13, 61.3, "F.Fab", 0.1)             # DevKitC outline, 25.4 x 62.74
    rect(-1.8, -1.8, 1.8, 55.14, "F.CrtYd", 0.05)
    rect(21.06, -1.8, 27.2, 55.14, "F.CrtYd", 0.05)
    rect(-1.4, -1.4, 1.4, 54.74, "F.SilkS", 0.12)
    rect(21.46, -1.4, 26.8, 54.74, "F.SilkS", 0.12)
    for txt, x, y, rot in (("ANT", 11.43, 2.0, 0), ("USB", 11.43, 57.6, 0), ("ESP32-S3-DevKitC-1", 11.43, 28, 90),
                           ("22.86", 22.86, -3.9, 90), ("25.40", 25.4, -3.9, 90), ("1", -2.4, 0, 0)):
        o.append('(fp_text user "%s" (at %.2f %.2f %d) (layer "F.SilkS") (effects (font (size 0.9 0.9) (thickness 0.14))))' % (txt, x, y, rot))
    for i in range(22):
        for num, x in ((i + 1, 0.0), (i + 23, 22.86), (i + 23, 25.4)):
            o.append('(pad "%d" thru_hole %s (at %.2f %.2f) (size 1.7 1.7) (drill 1) (layers "*.Cu" "*.Mask") (remove_unused_layers no))'
                     % (num, "rect" if num == 1 else "circle", x, i * 2.54))
    o.append(")")
    return "\n".join(o) + "\n"


def build_library():
    if os.path.isdir(PRETTY):
        shutil.rmtree(PRETTY)
    os.makedirs(PRETTY)
    for name, lib in d.FP_SOURCE.items():
        shutil.copy(os.path.join(KFP, lib + ".pretty", name + ".kicad_mod"), PRETTY)
    with open(os.path.join(PRETTY, d.FP["ESP"] + ".kicad_mod"), "w") as f:
        f.write(esp_footprint_text())


# ------------------------------------------------------------------ occupancy
class Occ:
    """Per width class m and layer: 0 free, n>0 owned by net n, -1 blocked for all."""

    def __init__(self):
        self.a = [[array.array("h", [0]) * (NX * NY) for _ in (F, B)] for _ in (0, 1)]
        self.stamps = {}

    def _set(self, arr, i, net):
        v = arr[i]
        if v == 0:
            arr[i] = net
        elif v != net:
            arr[i] = -1

    def rect(self, layers, x0, y0, x1, y1, net, extra=0.02):
        for m in (0, 1):
            r = CLR + HW[m] + extra
            ix0, ix1 = max(0, int(math.ceil((x0 - r) / PX))), min(NX - 1, int(math.floor((x1 + r) / PX)))
            iy0, iy1 = max(0, int(math.ceil((y0 - r) / PX))), min(NY - 1, int(math.floor((y1 + r) / PX)))
            for L in layers:
                arr = self.a[m][L]
                for iy in range(iy0, iy1 + 1):
                    base = iy * NX
                    for ix in range(ix0, ix1 + 1):
                        self._set(arr, base + ix, net)

    def stamp(self, rad):
        key = round(rad, 4)
        if key not in self.stamps:
            n = int(math.ceil(rad / PX))
            self.stamps[key] = [(dx, dy) for dy in range(-n, n + 1) for dx in range(-n, n + 1)
                                if (dx * PX) ** 2 + (dy * PX) ** 2 <= rad * rad + 1e-9]
        return self.stamps[key]

    def disc(self, layers, cx, cy, rad, net, extra=0.02):
        for m in (0, 1):
            r = rad + CLR + HW[m] + extra
            n = int(math.ceil(r / PX))
            icx, icy = cx / PX, cy / PX
            for L in layers:
                arr = self.a[m][L]
                for iy in range(max(0, int(icy) - n - 1), min(NY - 1, int(icy) + n + 1) + 1):
                    for ix in range(max(0, int(icx) - n - 1), min(NX - 1, int(icx) + n + 1) + 1):
                        if (ix * PX - cx) ** 2 + (iy * PX - cy) ** 2 <= r * r:
                            self._set(arr, iy * NX + ix, net)

    def track(self, L, x0, y0, x1, y1, width, net):
        length = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(math.ceil(length / 0.21)))
        for m in (0, 1):
            st = self.stamp(width / 2 + CLR + HW[m] + 0.035)
            arr = self.a[m][L]
            for k in range(steps + 1):
                cx = int(round((x0 + (x1 - x0) * k / steps) / PX))
                cy = int(round((y0 + (y1 - y0) * k / steps) / PX))
                for dx, dy in st:
                    ix, iy = cx + dx, cy + dy
                    if 0 <= ix < NX and 0 <= iy < NY:
                        self._set(arr, iy * NX + ix, net)

    def line_ok(self, m, L, x0, y0, x1, y1, net):
        arr = self.a[m][L]
        length = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(math.ceil(length / (PX * 0.5))))
        for k in range(steps + 1):
            ix = int(round((x0 + (x1 - x0) * k / steps) / PX))
            iy = int(round((y0 + (y1 - y0) * k / steps) / PX))
            if not (0 <= ix < NX and 0 <= iy < NY):
                return False
            v = arr[iy * NX + ix]
            if v != 0 and v != net:
                return False
        return True


# --------------------------------------------------------------------- router
class Router:
    def __init__(self, occ):
        self.occ = occ
        self.novia = set()        # grid nodes where a via may not go
        self.vias = {}            # (gx, gy) -> net
        self.segs = []            # (layer, x0, y0, x1, y1, width, net)
        self.via_list = []        # (x, y, net)

    def via_ok(self, m, gx, gy, net):
        if (gx, gy) in self.vias:
            return self.vias[(gx, gy)] == net
        if (gx, gy) in self.novia:
            return False
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if (gx + dx, gy + dy) in self.vias:
                    return False
        st = self.occ.stamp(VIA_D / 2 - HW[m] + 0.03)
        cx, cy = gx * SUB, gy * SUB
        for L in (F, B):
            arr = self.occ.a[m][L]
            for dx, dy in st:
                ix, iy = cx + dx, cy + dy
                if not (0 <= ix < NX and 0 <= iy < NY):
                    return False
                v = arr[iy * NX + ix]
                if v != 0 and v != net:
                    return False
        return True

    def astar(self, m, net, sources, targets, tx, ty, limit=400000):
        """sources/targets: sets of (L, gx, gy). Returns list of nodes or None."""
        occ = self.occ
        arrs = occ.a[m]
        openh = []
        best = {}
        prev = {}
        for s in sources:
            dx, dy = abs(s[1] - tx), abs(s[2] - ty)
            h = max(dx, dy) + 0.414 * min(dx, dy)
            best[s] = 0.0
            heapq.heappush(openh, (h, 0.0, s))
        moves = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
        n = 0
        while openh:
            f, g, node = heapq.heappop(openh)
            if g > best.get(node, 1e18) + 1e-9:
                continue
            if node in targets:
                path = [node]
                while node in prev:
                    node = prev[node]
                    path.append(node)
                return path[::-1]
            n += 1
            if n > limit:
                return None
            L, gx, gy = node
            arr = arrs[L]
            cx, cy = gx * SUB, gy * SUB
            for dx, dy in moves:
                nx_, ny_ = gx + dx, gy + dy
                if not (0 <= nx_ < NGX and 0 <= ny_ < NGY):
                    continue
                i = cy * NX + cx
                step = dy * NX + dx
                ok = True
                for k in range(1, SUB + 1):
                    v = arr[i + k * step]
                    if v != 0 and v != net:
                        ok = False
                        break
                if not ok:
                    continue
                if dx and dy:
                    c = 1.52
                elif (dx and L == F) or (dy and L == B):
                    c = 1.0
                else:
                    c = 1.3
                nn = (L, nx_, ny_)
                ng = g + c
                if ng < best.get(nn, 1e18) - 1e-9:
                    best[nn] = ng
                    prev[nn] = node
                    ddx, ddy = abs(nx_ - tx), abs(ny_ - ty)
                    heapq.heappush(openh, (ng + max(ddx, ddy) + 0.414 * min(ddx, ddy), ng, nn))
            nn = (1 - L, gx, gy)
            ng = g + 9.0
            if ng < best.get(nn, 1e18) - 1e-9 and self.via_ok(m, gx, gy, net):
                best[nn] = ng
                prev[nn] = node
                ddx, ddy = abs(gx - tx), abs(gy - ty)
                heapq.heappush(openh, (ng + max(ddx, ddy) + 0.414 * min(ddx, ddy), ng, nn))
        return None

    def commit(self, path, width, net):
        """Turn a node path into merged segments and vias, and paint them."""
        run_start, last, direction = path[0], path[0], None
        for node in path[1:]:
            if node[0] != last[0]:
                if run_start != last:
                    self._seg(run_start, last, width, net)
                self.vias[(node[1], node[2])] = net
                self.via_list.append((node[1] * G, node[2] * G, net))
                self.occ.disc((F, B), node[1] * G, node[2] * G, VIA_D / 2, net, extra=0.035)
                run_start, direction = node, None
            else:
                nd = (node[1] - last[1], node[2] - last[2])
                if direction is not None and nd != direction:
                    self._seg(run_start, last, width, net)
                    run_start = last
                direction = nd
            last = node
        if run_start != last:
            self._seg(run_start, last, width, net)

    def _seg(self, a, b, width, net):
        self.add_track(a[0], a[1] * G, a[2] * G, b[1] * G, b[2] * G, width, net)

    def add_track(self, L, x0, y0, x1, y1, width, net):
        self.segs.append((L, x0, y0, x1, y1, width, net))
        self.occ.track(L, x0, y0, x1, y1, width, net)


def main():
    t0 = time.time()
    build_library()
    for ext in (".kicad_pcb", ".kicad_pro", ".kicad_prl"):
        if os.path.exists(os.path.join(OUT, d.PROJECT + ext)):
            os.remove(os.path.join(OUT, d.PROJECT + ext))
    board = pcbnew.NewBoard(PCB)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(MM(1.6))
    ds.m_MinClearance = MM(CLR)
    ds.m_TrackMinWidth = MM(0.2)
    ds.m_ViasMinSize = MM(0.6)
    ds.m_MinThroughDrill = MM(0.3)
    ds.m_CopperEdgeClearance = MM(EDGE)
    ds.m_HoleClearance = MM(0.25)
    ds.m_HoleToHoleMin = MM(0.25)
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(CLR))
    nc.SetTrackWidth(MM(W_SIG))
    nc.SetViaDiameter(MM(VIA_D))
    nc.SetViaDrill(MM(VIA_H))

    # nets: the design's nets plus KiCad's auto-named nets for not-connected pins (from the schematic netlist)
    allnets = collections.OrderedDict((k, list(v)) for k, v in d.NETS.items())
    ncpin = {}
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        import xml.etree.ElementTree as ET
        for n in ET.parse(sys.argv[1]).getroot().find("nets"):
            if n.get("name").startswith("unconnected-"):
                for nd in n.findall("node"):
                    ncpin[(nd.get("ref"), nd.get("pin"))] = n.get("name")
                    allnets.setdefault(n.get("name"), []).append((nd.get("ref"), nd.get("pin")))
    solid = set()
    if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
        solid = set(open(sys.argv[2]).read().split())
    netinfo, netid = {}, {}
    for i, name in enumerate(allnets):
        ni = pcbnew.NETINFO_ITEM(board, name if name.startswith("unconnected-") else "/" + name)
        board.Add(ni)
        netinfo[name] = ni
        netid[name] = i + 1
    idname = {v: k for k, v in netid.items()}

    occ = Occ()
    router = Router(occ)
    pads = {}       # (ref, num) -> list of dict
    fps = {}
    for ref, p in d.PARTS.items():
        fp = pcbnew.FootprintLoad(PRETTY, p.fp)
        assert fp is not None, p.fp
        fp.SetReference(ref)
        fp.SetValue(p.value)
        if p.mpn:
            fp.SetField("MPN", p.mpn)
            fp.GetField("MPN").SetVisible(False)
        if p.note:
            fp.SetField("Description", p.note)
            fp.GetField("Description").SetVisible(False)
        fp.SetFPID(pcbnew.LIB_ID(d.LIB, p.fp))
        fp.SetPath(pcbnew.KIID_PATH("/" + d.uid("sym", ref)))
        fp.SetPosition(pcbnew.VECTOR2I_MM(d.OX + p.pos[0], d.OY + p.pos[1]))
        fp.SetOrientationDegrees(p.pos[2])
        board.Add(fp)
        fps[ref] = fp
        for z in fp.Zones():        # keep-outs that come with the footprint (Pico antenna)
            if z.GetIsRuleArea() and (z.GetDoNotAllowTracks() or z.GetDoNotAllowVias()):
                zb = z.GetBoundingBox()
                zx0, zx1 = pcbnew.ToMM(zb.GetLeft()) - d.OX, pcbnew.ToMM(zb.GetRight()) - d.OX
                zy0, zy1 = pcbnew.ToMM(zb.GetTop()) - d.OY, pcbnew.ToMM(zb.GetBottom()) - d.OY
                zl = [L for L, kl in ((F, pcbnew.F_Cu), (B, pcbnew.B_Cu)) if z.GetLayerSet().Contains(kl)]
                if zl:
                    occ.rect(zl, zx0, zy0, zx1, zy1, -1, extra=0.08 - CLR)
                    for gx in range(int(zx0 / G) - 1, int(zx1 / G) + 2):
                        for gy in range(int(zy0 / G) - 1, int(zy1 / G) + 2):
                            router.novia.add((gx, gy))
        for pad in fp.Pads():
            num = pad.GetNumber()
            net = d.PINNET.get((ref, num)) or ncpin.get((ref, num))
            if net:
                pad.SetNet(netinfo[net])
            if "%s.%s" % (ref, num) in solid:
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
            bb = pad.GetBoundingBox()
            x0, x1 = pcbnew.ToMM(bb.GetLeft()) - d.OX, pcbnew.ToMM(bb.GetRight()) - d.OX
            y0, y1 = pcbnew.ToMM(bb.GetTop()) - d.OY, pcbnew.ToMM(bb.GetBottom()) - d.OY
            cx, cy = pcbnew.ToMM(pad.GetPosition().x) - d.OX, pcbnew.ToMM(pad.GetPosition().y) - d.OY
            attr = pad.GetAttribute()
            layers = [L for L, kl in ((F, pcbnew.F_Cu), (B, pcbnew.B_Cu)) if pad.IsOnLayer(kl)]
            nid = netid.get(net, -1)
            if attr == pcbnew.PAD_ATTRIB_NPTH:
                occ.disc((F, B), cx, cy, pcbnew.ToMM(pad.GetDrillSize().x) / 2 + 0.25, -1)
                layers = []
            elif pad.GetShape(pcbnew.F_Cu) == pcbnew.PAD_SHAPE_CIRCLE:
                occ.disc(layers, cx, cy, pcbnew.ToMM(pad.GetSize(pcbnew.F_Cu).x) / 2, nid)
            else:
                occ.rect(layers, x0, y0, x1, y1, nid)
            th = attr == pcbnew.PAD_ATTRIB_PTH
            grow = 0.55 if th or attr == pcbnew.PAD_ATTRIB_NPTH else 0.15
            for gx in range(int(math.floor((x0 - grow) / G)), int(math.ceil((x1 + grow) / G)) + 1):
                for gy in range(int(math.floor((y0 - grow) / G)), int(math.ceil((y1 + grow) / G)) + 1):
                    router.novia.add((gx, gy))
            if net and layers:
                pads.setdefault((ref, num), []).append(dict(cx=cx, cy=cy, layers=layers, box=(x0, y0, x1, y1), net=net))

    # board edge and antenna keep-out are blocked for every net
    for m in (0, 1):
        r = EDGE + HW[m] + 0.05
        for L in (F, B):
            arr = occ.a[m][L]
            n = int(math.ceil(r / PX))
            for iy in range(NY):
                for ix in range(NX):
                    if ix < n or iy < n or ix >= NX - n or iy >= NY - n:
                        arr[iy * NX + ix] = -1
    kx0, ky0, kx1, ky1 = KEEPOUT
    occ.rect((F, B), kx0, ky0, kx1, ky1, -1, extra=-CLR)
    for gx in range(int(kx0 / G) - 1, int(kx1 / G) + 2):
        for gy in range(int(ky0 / G) - 1, int(ky1 / G) + 2):
            router.novia.add((gx, gy))

    def terminals(net, m):
        """One entry per pad: (set of nodes, centre gx, gy). Adds stubs for off-grid pads."""
        nid, width, out = netid[net], (W_SIG, W_PWR)[m], []
        for (ref, num) in allnets[net]:
            for pd in pads.get((ref, num), []):
                gx, gy = int(round(pd["cx"] / G)), int(round(pd["cy"] / G))
                on_grid = abs(gx * G - pd["cx"]) < 1e-3 and abs(gy * G - pd["cy"]) < 1e-3
                if not on_grid:
                    cands = sorted(((math.hypot(ax * G - pd["cx"], ay * G - pd["cy"]), ax, ay)
                                    for ax in range(gx - 2, gx + 3) for ay in range(gy - 2, gy + 3)))
                    for dist, ax, ay in cands:
                        if dist > 1.2:
                            continue
                        if all(occ.line_ok(m, L, ax * G, ay * G, pd["cx"], pd["cy"], nid) for L in pd["layers"]):
                            gx, gy = ax, ay
                            break
                    else:
                        raise SystemExit("no access node for %s.%s (%s)" % (ref, num, net))
                    for L in pd["layers"]:
                        router.add_track(L, gx * G, gy * G, pd["cx"], pd["cy"], min(width, W_SIG * 1.6), nid)
                out.append(({(L, gx, gy) for L in pd["layers"]}, gx, gy, "%s.%s" % (ref, num)))
        return out

    def route_net(net, m):
        nid, width = netid[net], (W_SIG, W_PWR)[m]
        terms = terminals(net, m)
        tree = set(terms[0][0])
        todo = terms[1:]
        fails = []
        while todo:
            def dist(t):
                return min(abs(t[1] - n[1]) + abs(t[2] - n[2]) for n in tree)
            todo.sort(key=dist)
            t = todo.pop(0)
            if t[0] & tree:
                tree |= t[0]
                continue
            path = router.astar(m, nid, tree, t[0], t[1], t[2])
            if path is None:
                fails.append(t[3])
                continue
            router.commit(path, width, nid)
            tree |= set(path) | t[0]
        return fails

    def hpwl(net):
        xs = [pd["cx"] for rp in allnets[net] for pd in pads.get(rp, [])]
        ys = [pd["cy"] for rp in allnets[net] for pd in pads.get(rp, [])]
        return (max(xs) - min(xs)) + (max(ys) - min(ys))

    base = [[array.array("h", a) for a in m] for m in occ.a]
    power = [n for n in d.POWER_NETS if n in allnets]
    routable = [n for n in allnets if n not in d.POWER_NETS and n != "GND"
                and sum(len(pads.get(rp, [])) for rp in allnets[n]) >= 2]
    signals = sorted(routable, key=hpwl)
    gid = netid["GND"]

    def attempt(first):
        """Route everything from a clean board. Nets in `first` (earlier failures) go before the rest."""
        occ.a = [[array.array("h", a) for a in m] for m in base]
        router.vias, router.segs, router.via_list = {}, [], []
        local = [n for n in signals if hpwl(n) < 12.0]       # tiny nets early, before anything fences them in
        rest = [n for n in signals if n not in local]
        order = [(n, 1 if n in d.POWER_NETS else 0) for n in first]
        order += [(n, 0) for n in local] + [(n, 1) for n in power] + [("GND", 0)] + [(n, 0) for n in rest]
        bad, done = {}, set()
        for net, m in order:
            if net not in done:
                done.add(net)
                f = route_net(net, m)
                if f:
                    bad[net] = f
        return bad

    first, failed, attempts = [], attempt([]), 1
    while failed and attempts < 10:
        first = [n for n in failed if n not in first] + first
        failed = attempt(first)
        attempts += 1
    gnd_fail = failed.pop("GND", [])

    # ground: routed as a real net so every pad has a track, then stitched and poured
    stitched = 0
    for gx in range(6, NGX - 6, 8):
        for gy in range(6, NGY - 6, 8):
            if all(occ.a[1][L][gy * SUB * NX + gx * SUB] in (0, gid) for L in (F, B)) and router.via_ok(1, gx, gy, gid):
                router.vias[(gx, gy)] = gid
                router.via_list.append((gx * G, gy * G, gid))
                occ.disc((F, B), gx * G, gy * G, VIA_D / 2, gid, extra=0.035)
                stitched += 1

    # ---- write copper into the board
    kl = {F: pcbnew.F_Cu, B: pcbnew.B_Cu}
    for (L, x0, y0, x1, y1, width, nid) in router.segs:
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pcbnew.VECTOR2I_MM(d.OX + x0, d.OY + y0))
        t.SetEnd(pcbnew.VECTOR2I_MM(d.OX + x1, d.OY + y1))
        t.SetWidth(MM(width))
        t.SetLayer(kl[L])
        t.SetNet(netinfo[idname[nid]])
        board.Add(t)
    for (x, y, nid) in router.via_list:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I_MM(d.OX + x, d.OY + y))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetWidth(pcbnew.F_Cu, MM(VIA_D))
        v.SetDrill(MM(VIA_H))
        v.SetNet(netinfo[idname[nid]])
        board.Add(v)

    # ---- outline, zones, keep-out
    edge = pcbnew.PCB_SHAPE(board)
    edge.SetShape(pcbnew.SHAPE_T_RECT)
    edge.SetStart(pcbnew.VECTOR2I_MM(d.OX, d.OY))
    edge.SetEnd(pcbnew.VECTOR2I_MM(d.OX + d.W, d.OY + d.H))
    edge.SetLayer(pcbnew.Edge_Cuts)
    edge.SetWidth(MM(0.1))
    board.Add(edge)

    def poly(zone, x0, y0, x1, y1):
        ol = zone.Outline()
        ol.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ol.Append(MM(d.OX + x), MM(d.OY + y))

    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNetCode(netinfo["GND"].GetNetCode())
        z.SetZoneName("GND")
        poly(z, 0.6, 0.6, d.W - 0.6, d.H - 0.6)
        z.SetLocalClearance(MM(0.3))
        z.SetMinThickness(MM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(MM(0.4))
        z.SetThermalReliefSpokeWidth(MM(0.5))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        board.Add(z)
    ko = pcbnew.ZONE(board)
    ko.SetIsRuleArea(True)
    ko.SetZoneName("ESP32 antenna keep-out")
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.B_Cu)
    ko.SetLayerSet(ls)
    ko.SetDoNotAllowZoneFills(True)
    ko.SetDoNotAllowTracks(True)
    ko.SetDoNotAllowVias(True)
    ko.SetDoNotAllowPads(False)
    ko.SetDoNotAllowFootprints(False)
    poly(ko, *KEEPOUT)
    board.Add(ko)

    # ---- silkscreen: function labels and reference designators, placed where nothing overlaps
    taken = {}

    def cells_of(box):
        return [(i, j) for i in range(int(box[0] // 4), int(box[2] // 4) + 1) for j in range(int(box[1] // 4), int(box[3] // 4) + 1)]

    def take(box):
        for c in cells_of(box):
            taken.setdefault(c, []).append(box)

    def free(box):
        if box[0] < 0.9 or box[1] < 0.9 or box[2] > d.W - 0.9 or box[3] > d.H - 0.9:
            return False
        for c in cells_of(box):
            for o in taken.get(c, ()):
                if box[0] < o[2] and o[0] < box[2] and box[1] < o[3] and o[1] < box[3]:
                    return False
        return True

    def bbox(item, grow):
        bb = item.GetBoundingBox()
        return (pcbnew.ToMM(bb.GetLeft()) - d.OX - grow, pcbnew.ToMM(bb.GetTop()) - d.OY - grow,
                pcbnew.ToMM(bb.GetRight()) - d.OX + grow, pcbnew.ToMM(bb.GetBottom()) - d.OY + grow)

    court = {}
    for ref, fp in fps.items():
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        if cy.OutlineCount():
            cb = cy.BBox()
            court[ref] = (pcbnew.ToMM(cb.GetLeft()) - d.OX, pcbnew.ToMM(cb.GetTop()) - d.OY,
                          pcbnew.ToMM(cb.GetRight()) - d.OX, pcbnew.ToMM(cb.GetBottom()) - d.OY)
        else:
            court[ref] = bbox(fp, 0)
        for pad in fp.Pads():
            take(bbox(pad, 0.3))
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS:
                take(bbox(g, 0.2))
        if not ref.startswith("U"):
            take(court[ref])

    def candidates(c, tw, th):
        mx, my = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
        gap = 0.25
        out = []
        for off in (0, -1.3, 1.3, -2.6, 2.6, -3.9, 3.9, -5.2, 5.2, -7.8, 7.8, -10.4, 10.4):
            out += [(mx + off, c[1] - th / 2 - gap, 0), (mx + off, c[3] + th / 2 + gap, 0)]
            out += [(c[2] + th / 2 + gap, my + off, 90), (c[0] - th / 2 - gap, my + off, 90)]
            out += [(c[2] + tw / 2 + gap, my + off, 0), (c[0] - tw / 2 - gap, my + off, 0)]
        for extra in (1.5, 3.0):
            out += [(mx, c[1] - th / 2 - gap - extra, 0), (mx, c[3] + th / 2 + gap + extra, 0),
                    (c[2] + th / 2 + gap + extra, my, 90), (c[0] - th / 2 - gap - extra, my, 90)]
        return out

    def place(item, ref, size):
        item.SetTextSize(pcbnew.VECTOR2I_MM(size, size))
        item.SetTextThickness(MM(max(0.12, size * 0.15)))
        item.SetTextAngleDegrees(0)
        item.SetPosition(pcbnew.VECTOR2I_MM(d.OX + 20, d.OY + 20))
        b0 = bbox(item, 0)
        tw, th = b0[2] - b0[0], b0[3] - b0[1]
        for x, y, rot in candidates(court[ref], tw, th):
            item.SetTextAngleDegrees(rot)
            item.SetPosition(pcbnew.VECTOR2I_MM(d.OX + x, d.OY + y))
            box = bbox(item, 0.12)
            if free(box):
                take(box)
                return True
        return False

    def label_for(ref, p):
        if ref.startswith("H") or ref[0] in "RCF" or (ref[0] == "D" and ref[1:] in ("1", "2", "3")):
            return None
        if ref == "U1":
            return None
        if ref in ("U2", "U3"):
            return "PICO %s 0x5%d" % (("A", 0) if ref == "U2" else ("B", 2))
        if ref[0] == "D":
            return "PWR" if ref == "D4" else p.value.split()[-1]
        return p.value

    hidden, unlabeled = [], []
    order = sorted(d.PARTS, key=lambda r: (0 if r[0] in "JU" else 1 if r[:2] in ("SW", "TP", "JP") or r[0] == "D" else 2))
    nomark = []
    for ref in order:           # pin-1 marker on every connector; "+" on the power inputs
        if ref[0] != "J" or not ref[1:].isdigit():
            continue
        p1 = [pad for pad in fps[ref].Pads() if pad.GetNumber() == "1"][0]
        pb = bbox(p1, 0)
        cx, cy, c = (pb[0] + pb[2]) / 2, (pb[1] + pb[3]) / 2, court[ref]
        t = pcbnew.PCB_TEXT(board)
        t.SetText("+" if d.PARTS[ref].sym == "PWR_2PIN" else "1")
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I_MM(0.9, 0.9))
        t.SetTextThickness(MM(0.15))
        board.Add(t)
        spots = []                  # just outside the courtyard, level with pin 1, nearest side first
        for ring in (0.0, 1.3, 2.6):
            for off in (0.0, -1.0, 1.0, -2.0, 2.0, -3.0, 3.0):
                spots += [(abs(cx - c[0]) + ring + abs(off), c[0] - 0.75 - ring, cy + off),
                          (abs(c[2] - cx) + ring + abs(off), c[2] + 0.75 + ring, cy + off),
                          (abs(cy - c[1]) + ring + abs(off), cx + off, c[1] - 0.8 - ring),
                          (abs(c[3] - cy) + ring + abs(off), cx + off, c[3] + 0.8 + ring)]
        for _, px, py in sorted(spots, key=lambda s: s[0]):
            t.SetPosition(pcbnew.VECTOR2I_MM(d.OX + px, d.OY + py))
            if free(bbox(t, 0.1)):
                take(bbox(t, 0.1))
                break
        else:
            board.Remove(t)
            nomark.append(ref)
    for ref in order:
        text = label_for(ref, d.PARTS[ref])
        if text:
            t = pcbnew.PCB_TEXT(board)
            t.SetText(text)
            t.SetLayer(pcbnew.F_SilkS)
            board.Add(t)
            if not place(t, ref, 0.9):
                board.Remove(t)
                unlabeled.append(ref)
    for ref in order:
        fp = fps[ref]
        r = fp.Reference()
        if ref.startswith("H") or ref.startswith("TP"):
            r.SetVisible(False)
            continue
        r.SetLayer(pcbnew.F_SilkS)
        if not place(r, ref, 0.8) and not place(r, ref, 0.65):
            r.SetVisible(False)
            hidden.append(ref)
    for text in ("BRAIN STIM MOTHERBOARD REV %s  %s" % (d.REV, d.DATE), "PRIMARY SIDE ONLY - NO MID / HV"):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I_MM(1.1, 1.1))
        t.SetTextThickness(MM(0.17))
        board.Add(t)
        ok = False
        for rx0, ry0, rx1, ry1 in ((16.0, 16.0, 34.0, 34.0), (5.0, 3.0, d.W - 5.0, d.H - 3.0)):
            y = ry0
            while y <= ry1 and not ok:
                x = rx0
                while x <= rx1 and not ok:
                    t.SetPosition(pcbnew.VECTOR2I_MM(d.OX + x, d.OY + y))
                    if free(bbox(t, 0.2)):
                        take(bbox(t, 0.2))
                        ok = True
                    x += 1.27
                y += 1.27
            if ok:
                break
        if not ok:
            board.Remove(t)
            unlabeled.append(text)

    pcbnew.SaveBoard(PCB, board)
    total = sum(math.hypot(s[3] - s[1], s[4] - s[2]) for s in router.segs)
    print("placed %d footprints, %d segments (%.0f mm), %d vias, %d routing attempt(s), %.0f s" % (len(d.PARTS), len(router.segs), total, len(router.via_list), attempts, time.time() - t0))
    print("unrouted signal/power connections:", failed if failed else "none")
    print("unrouted ground pads:", gnd_fail if gnd_fail else "none", "| stitching vias:", stitched)
    print("labels not placed:", unlabeled if unlabeled else "none", "| references hidden:", hidden if hidden else "none", "| no pin-1 mark:", nomark if nomark else "none")
    return 1 if failed or gnd_fail else 0


if __name__ == "__main__":
    sys.exit(main())
