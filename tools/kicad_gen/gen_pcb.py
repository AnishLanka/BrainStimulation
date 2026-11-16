"""Generate the PCB for one design: footprint library, placement, routing, pours, silkscreen.

Run with KiCad's bundled Python (it provides pcbnew):
  <kicad python> gen_pcb.py <path/to/gen/design.py> [netlist.xml] [solid_pads.txt]

Routing is a plain two-layer maze router on a 0.635 mm grid. Clearance is tracked on a
0.127 mm raster, so KiCad's DRC (run by build.sh) is the real check of the result.

A design may split the board into isolation domains. Each net belongs to one domain and
may only be routed, via'd or poured inside that domain's polygon, so the copper-free gap
between polygons is guaranteed by construction and then re-checked by a DRC rule.
"""
import array
import collections
import heapq
import json
import math
import os
import shutil
import sys
import time

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

d, OUT, BOARD_DIR = common.load(sys.argv[1])
REPO = os.path.dirname(os.path.dirname(BOARD_DIR))
PRETTY = os.path.join(OUT, d.LIB + ".pretty")
PCB = os.path.join(OUT, d.PROJECT + ".kicad_pcb")
KFP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/"
MM, TOMM = pcbnew.FromMM, pcbnew.ToMM

G = 0.635                       # routing grid
SUB = 5                         # raster cells per grid step
PX = G / SUB                    # raster pitch
CLR = d.CLR                     # copper clearance used by the router
WIDTHS = d.WIDTHS               # track width per class
VIAS = d.VIAS                   # (diameter, drill) per class
HW = [w / 2 for w in WIDTHS]
NCLS = len(WIDTHS)
EDGE = 0.5
NX, NY = int(round(d.W / PX)) + 1, int(round(d.H / PX)) + 1
NGX, NGY = int(round(d.W / G)) + 1, int(round(d.H / G)) + 1
F, B = 0, 1
DOMAINS = list(d.DOMAINS)       # names; index + 1 is the id used in the mask


def inside(poly, x, y):
    n, c = len(poly), False
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


# ------------------------------------------------------------ footprint library
def lines_rect(o, x1, y1, x2, y2, layer, w):
    for a, b in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))):
        o.append('(fp_line (start %.3f %.3f) (end %.3f %.3f) (stroke (width %.2f) (type solid)) (layer "%s"))' % (a[0], a[1], b[0], b[1], w, layer))


def module_geometry(spec):
    """Read a module's own PCB: outline size, the pins that reach the carrier, mounting holes."""
    b = pcbnew.LoadBoard(os.path.join(REPO, spec["pcb"]))
    xs, ys = [], []
    for dr in b.GetDrawings():
        if dr.GetLayer() == pcbnew.Edge_Cuts:
            for pt in (dr.GetStart(), dr.GetEnd()):
                xs.append(pt.x)
                ys.append(pt.y)
    ox, oy = min(xs), min(ys)
    w, h = TOMM(max(xs) - ox), TOMM(max(ys) - oy)
    pins, holes = [], []
    for ref in spec["refs"]:
        fp = b.FindFootprintByReference(ref)
        assert fp is not None, (spec["pcb"], ref)
        for pad in fp.Pads():
            if pad.GetAttribute() != pcbnew.PAD_ATTRIB_PTH:
                continue
            num = pad.GetNumber().lstrip("0") or "0"
            pins.append(["%s.%s" % (ref, num), TOMM(pad.GetPosition().x - ox), TOMM(pad.GetPosition().y - oy),
                         round(TOMM(pad.GetDrillSize().x), 1), num == "1", pad.GetNetname()])
    if spec.get("mount"):
        for fp in b.GetFootprints():
            for pad in fp.Pads():
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    holes.append((TOMM(pad.GetPosition().x - ox), TOMM(pad.GetPosition().y - oy), round(TOMM(pad.GetDrillSize().x), 2)))
    for p in pins:                      # pad diameter: generous, but leave clearance to the neighbour
        pitch = min([math.hypot(p[1] - q[1], p[2] - q[2]) for q in pins if q is not p] or [99])
        p.append(round(min(p[3] + 1.1, pitch - 0.75), 2))
    return dict(w=w, h=h, pins=pins, holes=holes)


def module_footprint(name, spec, geo):
    w, h = geo["w"], geo["h"]
    o = ['(footprint "%s" (version 20260206) (generator "pcbnew") (generator_version "10.0") (layer "F.Cu")' % name,
         '(descr "Mounting position for the %s board. Hole pattern read from %s; module sits component side up.")' % (spec["title"], spec["pcb"]),
         '(property "Reference" "REF**" (at %.2f %.2f 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))' % (w / 2, -1.5),
         '(property "Value" "%s" (at %.2f %.2f 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))' % (name, w / 2, h + 1.5),
         '(attr through_hole exclude_from_pos_files)']
    lines_rect(o, 0, 0, w, h, "F.SilkS", 0.15)
    lines_rect(o, 0, 0, w, h, "F.Fab", 0.1)
    lines_rect(o, -0.25, -0.25, w + 0.25, h + 0.25, "F.CrtYd", 0.05)
    for k in (1.2, 2.4, 3.6):           # hatched corner = the module's top-left corner
        o.append('(fp_line (start %.2f 0) (end 0 %.2f) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))' % (k, k))
    for pname, x, y, drill, first, net, dia in geo["pins"]:
        o.append('(pad "%s" thru_hole %s (at %.3f %.3f) (size %.2f %.2f) (drill %.2f) (layers "*.Cu" "*.Mask") (remove_unused_layers no))'
                 % (pname, "rect" if first else "circle", x, y, dia, dia, drill))
    for x, y, drill in geo["holes"]:
        o.append('(pad "" np_thru_hole circle (at %.3f %.3f) (size %.2f %.2f) (drill %.2f) (layers "*.Cu" "*.Mask"))' % (x, y, drill, drill, drill))
    o.append(")")
    return "\n".join(o) + "\n"


def build_library():
    if os.path.isdir(PRETTY):
        shutil.rmtree(PRETTY)
    os.makedirs(PRETTY)
    for name, lib in d.FP_COPY.items():
        shutil.copy(os.path.join(KFP, lib + ".pretty", name + ".kicad_mod"), PRETTY)
    for name, text in d.FP_GEN.items():
        with open(os.path.join(PRETTY, name + ".kicad_mod"), "w") as f:
            f.write(text)
    for name, (path, ref) in d.FP_EXTRACT.items():     # reuse a land pattern from an existing board
        src = pcbnew.LoadBoard(os.path.join(REPO, path)).FindFootprintByReference(ref)
        fp = pcbnew.Cast_to_FOOTPRINT(src.Duplicate())
        fp.SetOrientationDegrees(0)
        fp.SetPosition(pcbnew.VECTOR2I(0, 0))
        fp.SetFPID(pcbnew.LIB_ID(d.LIB, name))
        for pad in fp.Pads():
            pad.SetNetCode(0)
        pcbnew.FootprintSave(PRETTY, fp)
    geos = {}
    for name, spec in d.MODULE_FP.items():
        geos[name] = module_geometry(spec)
        with open(os.path.join(PRETTY, name + ".kicad_mod"), "w") as f:
            f.write(module_footprint(name, spec, geos[name]))
    return geos


# ------------------------------------------------------------------ occupancy
class Occ:
    """Per width class m and layer: 0 free, n>0 owned by net n, -1 blocked for all."""

    def __init__(self):
        self.a = [[array.array("h", [0]) * (NX * NY) for _ in (F, B)] for _ in range(NCLS)]
        self.stamps = {}

    @staticmethod
    def _set(arr, i, net):
        v = arr[i]
        if v == 0:
            arr[i] = net
        elif v != net:
            arr[i] = -1

    def rect(self, layers, x0, y0, x1, y1, net, extra=0.02):
        for m in range(NCLS):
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
        rad = max(rad, 0.0)
        key = round(rad, 4)
        if key not in self.stamps:
            n = int(math.ceil(rad / PX))
            self.stamps[key] = [(dx, dy) for dy in range(-n, n + 1) for dx in range(-n, n + 1)
                                if (dx * PX) ** 2 + (dy * PX) ** 2 <= rad * rad + 1e-9]
        return self.stamps[key]

    def disc(self, layers, cx, cy, rad, net, extra=0.02):
        for m in range(NCLS):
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
        for m in range(NCLS):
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
    def __init__(self, occ, dom):
        self.occ = occ
        self.dom = dom            # domain id per grid node, 0 = no copper allowed
        self.novia = set()
        self.vias = {}            # (gx, gy) -> net
        self.segs = []            # (layer, x0, y0, x1, y1, width, net)
        self.via_list = []        # (x, y, net, class)

    def via_ok(self, m, gx, gy, net, nd):
        if (gx, gy) in self.vias:
            return self.vias[(gx, gy)][0] == net
        if (gx, gy) in self.novia or self.dom[gy * NGX + gx] != nd:
            return False
        for dx in range(-4, 5):
            for dy in range(-4, 5):
                other = self.vias.get((gx + dx, gy + dy))
                if other:
                    dist = math.hypot(dx, dy) * G
                    need = (VIAS[m][1] + VIAS[other[1]][1]) / 2 + 0.3 if other[0] == net else (VIAS[m][0] + VIAS[other[1]][0]) / 2 + CLR + 0.05
                    if dist < need:
                        return False
        st = self.occ.stamp(VIAS[m][0] / 2 - HW[m] + 0.03)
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

    def astar(self, m, net, nd, sources, targets, tx, ty, limit=600000):
        arrs, dom = self.occ.a[m], self.dom
        openh, best, prev = [], {}, {}
        for s in sources:
            dx, dy = abs(s[1] - tx), abs(s[2] - ty)
            best[s] = 0.0
            heapq.heappush(openh, (max(dx, dy) + 0.414 * min(dx, dy), 0.0, s))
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
                if not (0 <= nx_ < NGX and 0 <= ny_ < NGY) or dom[ny_ * NGX + nx_] != nd:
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
            if ng < best.get(nn, 1e18) - 1e-9 and self.via_ok(m, gx, gy, net, nd):
                best[nn] = ng
                prev[nn] = node
                ddx, ddy = abs(gx - tx), abs(gy - ty)
                heapq.heappush(openh, (ng + max(ddx, ddy) + 0.414 * min(ddx, ddy), ng, nn))
        return None

    def add_via(self, gx, gy, net, m):
        self.vias[(gx, gy)] = (net, m)
        self.via_list.append((gx * G, gy * G, net, m))
        self.occ.disc((F, B), gx * G, gy * G, VIAS[m][0] / 2, net, extra=0.035)

    def commit(self, path, m, net):
        run_start, last, direction = path[0], path[0], None
        for node in path[1:]:
            if node[0] != last[0]:
                if run_start != last:
                    self._seg(run_start, last, m, net)
                if (node[1], node[2]) not in self.vias:
                    self.add_via(node[1], node[2], net, m)
                run_start, direction = node, None
            else:
                nd = (node[1] - last[1], node[2] - last[2])
                if direction is not None and nd != direction:
                    self._seg(run_start, last, m, net)
                    run_start = last
                direction = nd
            last = node
        if run_start != last:
            self._seg(run_start, last, m, net)

    def _seg(self, a, b, m, net):
        self.add_track(a[0], a[1] * G, a[2] * G, b[1] * G, b[2] * G, WIDTHS[m], net)

    def add_track(self, L, x0, y0, x1, y1, width, net):
        self.segs.append((L, x0, y0, x1, y1, width, net))
        self.occ.track(L, x0, y0, x1, y1, width, net)


def main():
    t0 = time.time()
    geos = build_library()
    for ext in (".kicad_pcb", ".kicad_pro", ".kicad_prl", ".kicad_dru"):
        if os.path.exists(os.path.join(OUT, d.PROJECT + ext)):
            os.remove(os.path.join(OUT, d.PROJECT + ext))
    board = pcbnew.NewBoard(PCB)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(MM(d.THICKNESS))
    ds.m_MinClearance = MM(d.MIN_CLR)
    ds.m_TrackMinWidth = MM(0.2)
    ds.m_ViasMinSize = MM(0.6)
    ds.m_MinThroughDrill = MM(0.3)
    ds.m_CopperEdgeClearance = MM(EDGE)
    ds.m_HoleClearance = MM(0.25)
    ds.m_HoleToHoleMin = MM(0.25)
    ds.m_TentViasFront = True
    ds.m_TentViasBack = True
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(d.MIN_CLR))
    nc.SetTrackWidth(MM(WIDTHS[0]))
    nc.SetViaDiameter(MM(VIAS[0][0]))
    nc.SetViaDrill(MM(VIAS[0][1]))

    # nets: the design's nets plus KiCad's auto-named nets for not-connected pins
    allnets = collections.OrderedDict((k, list(v)) for k, v in d.NETS.items())
    ncpin = {}
    if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
        import xml.etree.ElementTree as ET
        for n in ET.parse(sys.argv[2]).getroot().find("nets"):
            if n.get("name").startswith("unconnected-"):
                for nd in n.findall("node"):
                    ncpin[(nd.get("ref"), nd.get("pin"))] = n.get("name")
                    allnets.setdefault(n.get("name"), []).append((nd.get("ref"), nd.get("pin")))
    solid = set()
    if len(sys.argv) > 3 and os.path.exists(sys.argv[3]):
        solid = set(open(sys.argv[3]).read().split())
    netinfo, netid = {}, {}
    for i, name in enumerate(allnets):
        ni = pcbnew.NETINFO_ITEM(board, name if name.startswith("unconnected-") else "/" + name)
        board.Add(ni)
        netinfo[name] = ni
        netid[name] = i + 1
    idname = {v: k for k, v in netid.items()}

    def ndom(net):
        return DOMAINS.index(d.net_domain(net)) + 1

    # domain mask on the routing grid: a node is usable only if it sits inside the polygon with margin
    margin = max(HW) + 0.3
    dom = bytearray(NGX * NGY)
    for di, name in enumerate(DOMAINS):
        poly = d.DOMAINS[name]
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        for gy in range(max(0, int(min(ys) / G)), min(NGY, int(max(ys) / G) + 2)):
            for gx in range(max(0, int(min(xs) / G)), min(NGX, int(max(xs) / G) + 2)):
                x, y = gx * G, gy * G
                if all(inside(poly, x + sx * margin, y + sy * margin) for sx in (-1, 1) for sy in (-1, 1)):
                    dom[gy * NGX + gx] = di + 1

    occ = Occ()
    router = Router(occ, dom)
    pads, fps, bad_domain = {}, {}, []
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
        if p.kind in ("mech", "tp", "link"):
            fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM)
        fp.SetFPID(pcbnew.LIB_ID(d.LIB, p.fp))
        fp.SetPath(pcbnew.KIID_PATH("/" + d.D.uid("sym", ref)))
        x, y, rot = p.pos
        if p.fp in geos:                # modules are placed by the top-left corner of their rotated outline
            w, h = geos[p.fp]["w"], geos[p.fp]["h"]
            ax, ay = {0: (x, y), 90: (x, y + w), 180: (x + w, y + h), 270: (x + h, y)}[rot]
            box = (x, y, x + (w if rot in (0, 180) else h), y + (h if rot in (0, 180) else w))
        else:
            ax, ay, box = x, y, None
        fp.SetPosition(pcbnew.VECTOR2I_MM(d.OX + ax, d.OY + ay))
        fp.SetOrientationDegrees(rot)
        board.Add(fp)
        fps[ref] = fp
        for z in fp.Zones():            # keep-outs that come with the footprint (Pico antenna)
            if z.GetIsRuleArea() and (z.GetDoNotAllowTracks() or z.GetDoNotAllowVias()):
                zb = z.GetBoundingBox()
                zx0, zx1 = TOMM(zb.GetLeft()) - d.OX, TOMM(zb.GetRight()) - d.OX
                zy0, zy1 = TOMM(zb.GetTop()) - d.OY, TOMM(zb.GetBottom()) - d.OY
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
            x0, x1 = TOMM(bb.GetLeft()) - d.OX, TOMM(bb.GetRight()) - d.OX
            y0, y1 = TOMM(bb.GetTop()) - d.OY, TOMM(bb.GetBottom()) - d.OY
            cx, cy = TOMM(pad.GetPosition().x) - d.OX, TOMM(pad.GetPosition().y) - d.OY
            if box:
                assert box[0] - 0.01 <= cx <= box[2] + 0.01 and box[1] - 0.01 <= cy <= box[3] + 0.01, "module %s rotated outside its outline" % ref
            attr = pad.GetAttribute()
            layers = [L for L, kl in ((F, pcbnew.F_Cu), (B, pcbnew.B_Cu)) if pad.IsOnLayer(kl)]
            nid = netid.get(net, -1)
            if attr == pcbnew.PAD_ATTRIB_NPTH:
                occ.disc((F, B), cx, cy, TOMM(pad.GetDrillSize().x) / 2 + 0.25, -1)
                layers = []
            elif pad.GetShape(pcbnew.F_Cu) == pcbnew.PAD_SHAPE_CIRCLE:
                occ.disc(layers, cx, cy, TOMM(pad.GetSize(pcbnew.F_Cu).x) / 2, nid)
            else:
                occ.rect(layers, x0, y0, x1, y1, nid)
            th = attr == pcbnew.PAD_ATTRIB_PTH
            grow = 0.55 if th or attr == pcbnew.PAD_ATTRIB_NPTH else 0.15
            for gx in range(int(math.floor((x0 - grow) / G)), int(math.ceil((x1 + grow) / G)) + 1):
                for gy in range(int(math.floor((y0 - grow) / G)), int(math.ceil((y1 + grow) / G)) + 1):
                    router.novia.add((gx, gy))
            if net and layers:
                if net in d.NETS:
                    poly = d.DOMAINS[d.net_domain(net)]
                    if not all(inside(poly, px, py) for px in (x0, x1) for py in (y0, y1)):
                        bad_domain.append("%s.%s (%s) at %.1f,%.1f" % (ref, num, net, cx, cy))
                pads.setdefault((ref, num), []).append(dict(cx=cx, cy=cy, layers=layers, box=(x0, y0, x1, y1), net=net))
    if bad_domain:
        raise SystemExit("pads outside their isolation domain: " + "; ".join(bad_domain))

    # board edge and design keep-outs are blocked for every net
    for m in range(NCLS):
        n = int(math.ceil((EDGE + HW[m] + 0.05) / PX))
        for L in (F, B):
            arr = occ.a[m][L]
            for iy in range(NY):
                base = iy * NX
                if iy < n or iy >= NY - n:
                    for ix in range(NX):
                        arr[base + ix] = -1
                else:
                    for ix in list(range(n)) + list(range(NX - n, NX)):
                        arr[base + ix] = -1
    for ko in d.KEEPOUTS:
        kx0, ky0, kx1, ky1 = ko["rect"]
        occ.rect((F, B), kx0, ky0, kx1, ky1, -1, extra=-CLR)
        for gx in range(int(kx0 / G) - 1, int(kx1 / G) + 2):
            for gy in range(int(ky0 / G) - 1, int(ky1 / G) + 2):
                router.novia.add((gx, gy))

    # fan-out for fine-pitch parts: every pin gets a short straight track outward ending in a via, so it can
    # always leave on either layer. Odd and even pins get different lengths so the vias are staggered.
    fan_node, fixed, fixed_vias = {}, [], []
    for ref, (length, stagger) in d.FANOUT.items():
        c0 = fps[ref].GetPosition()
        cx0, cy0 = TOMM(c0.x) - d.OX, TOMM(c0.y) - d.OY
        for (r, num), plist in pads.items():
            if r != ref:
                continue
            for pd in plist:
                dx, dy = pd["cx"] - cx0, pd["cy"] - cy0
                if len(pd["layers"]) != 1 or pd["net"] not in d.NETS or math.hypot(dx, dy) < 1.6:
                    continue
                x0, y0, x1, y1 = pd["box"]
                length_n = length + (stagger if num.isdigit() and int(num) % 2 else 0.0)
                if abs(dx) >= abs(dy):
                    gy = int(round(pd["cy"] / G))
                    gx = int(math.ceil((x1 + length_n) / G)) if dx > 0 else int(math.floor((x0 - length_n) / G))
                    ok = abs(gy * G - pd["cy"]) < 1e-3
                else:
                    gx = int(round(pd["cx"] / G))
                    gy = int(math.ceil((y1 + length_n) / G)) if dy > 0 else int(math.floor((y0 - length_n) / G))
                    ok = abs(gx * G - pd["cx"]) < 1e-3
                assert ok, "fan-out pad %s.%s is not on the routing grid" % (ref, num)
                width = min(WIDTHS[d.NET_WIDTH.get(pd["net"], 0)], min(x1 - x0, y1 - y0))
                fixed.append((pd["layers"][0], pd["cx"], pd["cy"], gx * G, gy * G, width, netid[pd["net"]]))
                fan_node[(ref, num)] = (gx, gy)
                fixed_vias.append((gx, gy, netid[pd["net"]], d.NET_WIDTH.get(pd["net"], 0)))
    for seg in fixed:
        occ.track(*seg)
    for gx, gy, nid, m in fixed_vias:
        occ.disc((F, B), gx * G, gy * G, VIAS[m][0] / 2, nid, extra=0.035)

    def terminals(net, m):
        """One entry per pad: (set of nodes, centre gx, gy, name). Adds stubs for off-grid pads."""
        nid, nd, out = netid[net], ndom(net), []
        for (ref, num) in allnets[net]:
            for pd in pads.get((ref, num), []):
                gx, gy = int(round(pd["cx"] / G)), int(round(pd["cy"] / G))
                on_grid = abs(gx * G - pd["cx"]) < 1e-3 and abs(gy * G - pd["cy"]) < 1e-3 and dom[gy * NGX + gx] == nd
                if (ref, num) in fan_node and len(pd["layers"]) == 1:
                    gx, gy = fan_node[(ref, num)]
                elif not on_grid:
                    cands = sorted(((math.hypot(ax * G - pd["cx"], ay * G - pd["cy"]), ax, ay)
                                    for ax in range(gx - 3, gx + 4) for ay in range(gy - 3, gy + 4)))
                    for dist, ax, ay in cands:
                        if dist > 2.0 or not (0 <= ax < NGX and 0 <= ay < NGY) or dom[ay * NGX + ax] != nd:
                            continue
                        if all(occ.line_ok(m, L, ax * G, ay * G, pd["cx"], pd["cy"], nid) for L in pd["layers"]):
                            gx, gy = ax, ay
                            break
                    else:
                        raise SystemExit("no access node for %s.%s (%s)" % (ref, num, net))
                    size = min(pd["box"][2] - pd["box"][0], pd["box"][3] - pd["box"][1])
                    for L in pd["layers"]:
                        router.add_track(L, gx * G, gy * G, pd["cx"], pd["cy"], min(WIDTHS[m], max(WIDTHS[0], size)), nid)
                both = (ref, num) in fan_node and len(pd["layers"]) == 1
                out.append(({(L, gx, gy) for L in ((F, B) if both else pd["layers"])}, gx, gy, "%s.%s" % (ref, num)))
        return out

    def route_net(net, m):
        nid, nd = netid[net], ndom(net)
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
            path = router.astar(m, nid, nd, tree, t[0], t[1], t[2])
            if path is None:
                fails.append(t[3])
                continue
            router.commit(path, m, nid)
            tree |= set(path) | t[0]
        return fails

    def hpwl(net):
        xs = [pd["cx"] for rp in allnets[net] for pd in pads.get(rp, [])]
        ys = [pd["cy"] for rp in allnets[net] for pd in pads.get(rp, [])]
        return (max(xs) - min(xs)) + (max(ys) - min(ys))

    base = [[array.array("h", a) for a in m] for m in occ.a]
    pour_nets = [p["net"] for p in d.POURS]
    cls = lambda n: d.NET_WIDTH.get(n, 0)
    routable = [n for n in d.NETS if sum(len(pads.get(rp, [])) for rp in allnets[n]) >= 2]
    wide = sorted((n for n in routable if cls(n) > 0 and n not in pour_nets), key=lambda n: (-cls(n), hpwl(n)))
    signals = sorted((n for n in routable if cls(n) == 0 and n not in pour_nets), key=hpwl)

    def attempt(first):
        """Route everything from a clean board. Nets in `first` (earlier failures) go before the rest."""
        occ.a = [[array.array("h", a) for a in m] for m in base]
        router.vias = {(gx, gy): (nid, m) for gx, gy, nid, m in fixed_vias}
        router.segs = list(fixed)
        router.via_list = [(gx * G, gy * G, nid, m) for gx, gy, nid, m in fixed_vias]
        chip = sorted((n for n in signals if any(r in d.FANOUT for r, _ in allnets[n])), key=lambda n: -hpwl(n))
        local = [n for n in signals if hpwl(n) < 12.0]       # tiny nets early, before anything fences them in
        rest = [n for n in signals if n not in local]
        order = list(first) + chip + local + wide + [n for n in pour_nets if n in routable] + rest   # chip pins escape first
        bad, done = {}, set()
        for net in order:
            if net not in done:
                done.add(net)
                f = route_net(net, cls(net))
                if f:
                    bad[net] = f
        return bad

    first, failed, attempts = [], attempt([]), 1
    while failed and attempts < 10:
        first = [n for n in failed if n not in first] + first
        failed = attempt(first)
        attempts += 1

    # fan-out vias that ended up unused on the back layer are removed again (a pour net's via always connects)
    back = {(round(s[1 + 2 * k], 3), round(s[2 + 2 * k], 3)) for s in router.segs if s[0] == B for k in (0, 1)}
    pour_ids = {netid[p["net"]] for p in d.POURS}
    for gx, gy, nid, m in fixed_vias:
        if nid not in pour_ids and (round(gx * G, 3), round(gy * G, 3)) not in back:
            router.via_list.remove((gx * G, gy * G, nid, m))
            del router.vias[(gx, gy)]

    # stitch each pour between the two layers
    stitched = 0
    for pour in d.POURS:
        if len(pour["layers"]) < 2:
            continue
        nid, nd, m = netid[pour["net"]], DOMAINS.index(pour["domain"]) + 1, 0
        for gx in range(6, NGX - 6, d.STITCH):
            for gy in range(6, NGY - 6, d.STITCH):
                if dom[gy * NGX + gx] == nd and all(occ.a[NCLS - 1][L][gy * SUB * NX + gx * SUB] in (0, nid) for L in (F, B)) \
                        and router.via_ok(m, gx, gy, nid, nd):
                    router.add_via(gx, gy, nid, m)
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
    for (x, y, nid, m) in router.via_list:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I_MM(d.OX + x, d.OY + y))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetWidth(pcbnew.F_Cu, MM(VIAS[m][0]))
        v.SetDrill(MM(VIAS[m][1]))
        v.SetNet(netinfo[idname[nid]])
        board.Add(v)

    # ---- outline, pours, keep-outs
    edge = pcbnew.PCB_SHAPE(board)
    edge.SetShape(pcbnew.SHAPE_T_RECT)
    edge.SetStart(pcbnew.VECTOR2I_MM(d.OX, d.OY))
    edge.SetEnd(pcbnew.VECTOR2I_MM(d.OX + d.W, d.OY + d.H))
    edge.SetLayer(pcbnew.Edge_Cuts)
    edge.SetWidth(MM(0.1))
    board.Add(edge)

    def outline(zone, pts):
        ol = zone.Outline()
        ol.NewOutline()
        for x, y in pts:
            ol.Append(MM(d.OX + x), MM(d.OY + y))

    for pour in d.POURS:
        for L in pour["layers"]:
            z = pcbnew.ZONE(board)
            z.SetLayer(kl[L])
            z.SetNetCode(netinfo[pour["net"]].GetNetCode())
            z.SetZoneName(pour["net"])
            outline(z, d.DOMAINS[pour["domain"]])
            z.SetLocalClearance(MM(d.ZONE_CLR))
            z.SetMinThickness(MM(0.25))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetThermalReliefGap(MM(0.4))
            z.SetThermalReliefSpokeWidth(MM(0.5))
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            board.Add(z)
    for ko in d.KEEPOUTS:
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetZoneName(ko["name"])
        ls = pcbnew.LSET()
        ls.AddLayer(pcbnew.F_Cu)
        ls.AddLayer(pcbnew.B_Cu)
        z.SetLayerSet(ls)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        x0, y0, x1, y1 = ko["rect"]
        outline(z, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
        board.Add(z)
    for (x0, y0, x1, y1) in d.SILK_LINES:
        ln = pcbnew.PCB_SHAPE(board)
        ln.SetShape(pcbnew.SHAPE_T_SEGMENT)
        ln.SetStart(pcbnew.VECTOR2I_MM(d.OX + x0, d.OY + y0))
        ln.SetEnd(pcbnew.VECTOR2I_MM(d.OX + x1, d.OY + y1))
        ln.SetLayer(pcbnew.F_SilkS)
        ln.SetWidth(MM(0.2))
        board.Add(ln)

    # ---- silkscreen: labels and reference designators, placed where nothing overlaps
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
        return (TOMM(bb.GetLeft()) - d.OX - grow, TOMM(bb.GetTop()) - d.OY - grow,
                TOMM(bb.GetRight()) - d.OX + grow, TOMM(bb.GetBottom()) - d.OY + grow)

    court = {}
    for ref, fp in fps.items():
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        if cy.OutlineCount():
            cb = cy.BBox()
            court[ref] = (TOMM(cb.GetLeft()) - d.OX, TOMM(cb.GetTop()) - d.OY, TOMM(cb.GetRight()) - d.OX, TOMM(cb.GetBottom()) - d.OY)
        else:
            court[ref] = bbox(fp, 0)
        for pad in fp.Pads():
            take(bbox(pad, 0.3))
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS:
                take(bbox(g, 0.2))
        if d.PARTS[ref].kind != "module" and not d.inside_label(ref):
            take(court[ref])
    for (x0, y0, x1, y1) in d.SILK_LINES:
        take((min(x0, x1) - 0.4, min(y0, y1) - 0.4, max(x0, x1) + 0.4, max(y0, y1) + 0.4))

    def text_item(text, size):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I_MM(size, size))
        t.SetTextThickness(MM(max(0.12, size * 0.15)))
        board.Add(t)
        return t

    def try_at(item, spots, grow=0.12):
        for x, y, rot in spots:
            item.SetTextAngleDegrees(rot)
            item.SetPosition(pcbnew.VECTOR2I_MM(d.OX + x, d.OY + y))
            box = bbox(item, grow)
            if free(box):
                take(box)
                return True
        return False

    def around(c, tw, th):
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

    def within(c, tw, th):
        mx, my = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
        out = []
        for dy in (0, -2.5, 2.5, -5, 5, -7.5, 7.5, -10, 10, -15, 15, -20, 20):
            for dx in (0, -4, 4, -8, 8, -12, 12):
                if c[0] + 0.6 < mx + dx - tw / 2 and mx + dx + tw / 2 < c[2] - 0.6 and c[1] + 0.6 < my + dy - th / 2 and my + dy + th / 2 < c[3] - 0.6:
                    out.append((mx + dx, my + dy, 0))
        for dx in (0, -3, 3, -6, 6):
            if c[0] + 0.6 < mx + dx - th / 2 and mx + dx + th / 2 < c[2] - 0.6 and c[1] + 0.6 < my - tw / 2 and my + tw / 2 < c[3] - 0.6:
                out.append((mx + dx, my, 90))
        return out

    def size_of(item):
        item.SetTextAngleDegrees(0)
        item.SetPosition(pcbnew.VECTOR2I_MM(d.OX + 20, d.OY + 20))
        b0 = bbox(item, 0)
        return b0[2] - b0[0], b0[3] - b0[1]

    notes = dict(unlabeled=[], hidden=[], nomark=[])
    for text, x, y, size, rot in d.SILK_TEXTS:             # fixed texts first
        t = text_item(text, size)
        if not try_at(t, [(x, y + k, rot) for k in (0, 1.5, -1.5, 3, -3)], 0.2):
            board.Remove(t)
            notes["unlabeled"].append(text)
    order = sorted(d.PARTS, key=lambda r: (0 if d.PARTS[r].kind == "module" else 1 if r[0] in "JU" else 2 if r[:2] in ("SW", "TP", "JP", "RV") or r[0] == "D" else 3))
    for ref in order:                                       # pin-1 / polarity marks on connectors
        mark = d.pin1_mark(ref, d.PARTS[ref])
        if not mark:
            continue
        p1 = [pad for pad in fps[ref].Pads() if pad.GetNumber() == "1"][0]
        pb = bbox(p1, 0)
        cx, cy, c = (pb[0] + pb[2]) / 2, (pb[1] + pb[3]) / 2, court[ref]
        spots = []
        for ring in (0.0, 1.3, 2.6):
            for off in (0.0, -1.0, 1.0, -2.0, 2.0, -3.0, 3.0):
                spots += [(abs(cx - c[0]) + ring + abs(off), c[0] - 0.75 - ring, cy + off),
                          (abs(c[2] - cx) + ring + abs(off), c[2] + 0.75 + ring, cy + off),
                          (abs(cy - c[1]) + ring + abs(off), cx + off, c[1] - 0.8 - ring),
                          (abs(c[3] - cy) + ring + abs(off), cx + off, c[3] + 0.8 + ring)]
        t = text_item(mark, 0.9)
        if not try_at(t, [(px, py, 0) for _, px, py in sorted(spots, key=lambda s: s[0])], 0.1):
            board.Remove(t)
            notes["nomark"].append(ref)
    for (ref, pin), text in d.PAD_LABELS.items():           # what each pin carries
        fpads = [bbox(q, 0) for q in fps[ref].Pads() if q.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH]
        centres = [((q[0] + q[2]) / 2, (q[1] + q[3]) / 2) for q in fpads]
        pad = [q for q in fps[ref].Pads() if q.GetNumber() == pin][0]
        pb = bbox(pad, 0)
        t = text_item(text, 0.8)
        tw, th = size_of(t)
        cx, cy = (pb[0] + pb[2]) / 2, (pb[1] + pb[3]) / 2
        rx, ry = (pb[2] - pb[0]) / 2 + 0.55, (pb[3] - pb[1]) / 2 + 0.55
        if d.PARTS[ref].kind == "module":                # next to the pad, under the module
            spots = [(cx + rx + tw / 2, cy, 0), (cx - rx - tw / 2, cy, 0), (cx, cy - ry - th / 2, 0), (cx, cy + ry + th / 2, 0),
                     (cx + rx + th / 2, cy, 90), (cx - rx - th / 2, cy, 90), (cx, cy - ry - tw / 2, 90), (cx, cy + ry + tw / 2, 90)]
        else:                                            # outside the courtyard, in line with the pad
            c, spots = court[ref], []
            row = max(q[0] for q in centres) - min(q[0] for q in centres) > max(q[1] for q in centres) - min(q[1] for q in centres)
            for extra in (0.3, 1.3, 2.3):
                if row:                                  # pins side by side: label above or below its own pin
                    spots += [(cx, c[1] - extra - tw / 2, 90), (cx, c[3] + extra + tw / 2, 90)]
                else:                                    # pins stacked: label left or right of its own pin
                    spots += [(c[2] + extra + tw / 2, cy, 0), (c[0] - extra - tw / 2, cy, 0)]
        # a label is only allowed where its own pin is clearly the nearest pin of that part
        own = lambda s: all(math.hypot(s[0] - qx, s[1] - qy) > math.hypot(s[0] - cx, s[1] - cy) + 0.6
                            for qx, qy in centres if abs(qx - cx) > 0.01 or abs(qy - cy) > 0.01)
        if not try_at(t, [s for s in spots if own(s)], 0.1):
            board.Remove(t)
            notes["unlabeled"].append("%s.%s %s" % (ref, pin, text))
    for ref in order:                                       # function labels
        text = d.silk_label(ref, d.PARTS[ref])
        if not text:
            continue
        inside_it = d.PARTS[ref].kind == "module" or d.inside_label(ref)
        ok = False
        for size in ((1.5, 1.2, 1.0) if d.PARTS[ref].kind == "module" else (0.9,)):
            t = text_item(text, size)
            tw, th = size_of(t)
            if try_at(t, within(court[ref], tw, th) if inside_it else around(court[ref], tw, th)):
                ok = True
                break
            board.Remove(t)
        if not ok:
            notes["unlabeled"].append(ref)
    for ref in order:                                       # reference designators
        r = fps[ref].Reference()
        if d.hide_ref(ref, d.PARTS[ref]):
            r.SetVisible(False)
            continue
        r.SetLayer(pcbnew.F_SilkS)
        ok = False
        for size in (0.8, 0.65):
            r.SetTextSize(pcbnew.VECTOR2I_MM(size, size))
            r.SetTextThickness(MM(max(0.12, size * 0.15)))
            tw, th = size_of(r)
            if try_at(r, within(court[ref], tw, th) if d.PARTS[ref].kind == "module" else around(court[ref], tw, th)):
                ok = True
                break
        if not ok:
            r.SetVisible(False)
            notes["hidden"].append(ref)

    pcbnew.SaveBoard(PCB, board)

    # ---- project settings: net classes per isolation domain, and the cross-domain DRC rule
    pro_path = os.path.join(OUT, d.PROJECT + ".kicad_pro")
    pro = json.load(open(pro_path))
    ns = pro["net_settings"]
    default = ns["classes"][0]
    for name, spec in d.NETCLASSES.items():
        c = dict(default)
        c.update(name=name, clearance=spec["clearance"], track_width=spec.get("track", default["track_width"]), priority=len(ns["classes"]) - 1)
        ns["classes"].append(c)
        ns.setdefault("netclass_patterns", [])
        ns["netclass_patterns"] = (ns["netclass_patterns"] or []) + [{"netclass": name, "pattern": pat} for pat in spec["patterns"]]
    json.dump(pro, open(pro_path, "w"), indent=2)
    if d.DRU:
        open(os.path.join(OUT, d.PROJECT + ".kicad_dru"), "w").write(d.DRU)

    total = sum(math.hypot(s[3] - s[1], s[4] - s[2]) for s in router.segs)
    print("placed %d footprints, %d segments (%.0f mm), %d vias (%d stitching), %d routing attempt(s), %.0f s"
          % (len(d.PARTS), len(router.segs), total, len(router.via_list), stitched, attempts, time.time() - t0))
    print("unrouted connections:", failed if failed else "none")
    print("silkscreen: labels not placed:", notes["unlabeled"] or "none", "| references hidden:", notes["hidden"] or "none",
          "| no pin-1 mark:", notes["nomark"] or "none")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
