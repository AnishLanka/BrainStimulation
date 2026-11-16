"""Shared helpers for the board generators.

A board is described by one Python file, <board>/kicad/<Work>/gen/design.py, which is
the single source for parts, nets and placement. The scripts in this folder turn it
into a KiCad schematic, a routed PCB and the release files.

  common.py <design.py> NAME      print one attribute of the design (used by the shell scripts)
"""
import collections
import importlib.util
import os
import sys
import uuid

Part = collections.namedtuple("Part", "ref sym fp value mpn note pos block kind")
# kind: "part" (goes in the BOM), "module" (a separate PCB that mounts here),
#       "mech" (mounting hole), "tp" (test point), "link" (solder link / option)

_NS = uuid.UUID("6f9a2d1e-5b7c-4c0e-9d6a-3a1b2c4d5e6f")


def load(path):
    """Import a design file and return (module, project_dir, board_dir)."""
    path = os.path.abspath(path)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    spec = importlib.util.spec_from_file_location("design", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["design"] = mod
    spec.loader.exec_module(mod)
    project_dir = os.path.dirname(os.path.dirname(path))            # .../kicad/<Work>
    board_dir = os.path.dirname(os.path.dirname(project_dir))        # .../boards/<Board>
    return mod, project_dir, board_dir


class Design:
    """Collects parts and nets; a design.py creates one and fills it in."""

    def __init__(self, project):
        self.project = project
        self.parts = collections.OrderedDict()
        self.nets = collections.OrderedDict()
        self.nc = []
        self.fp = {}

    def uid(self, *key):
        return str(uuid.uuid5(_NS, self.project + "/" + "/".join(str(k) for k in key)))

    def P(self, ref, sym, fp, value, pos, block, mpn="", note="", kind="part"):
        assert ref not in self.parts, ref
        rot = pos[2] if len(pos) > 2 else 0
        self.parts[ref] = Part(ref, sym, self.fp[fp], value, mpn, note, (pos[0], pos[1], rot), block, kind)

    def N(self, net, *pins):
        for p in pins:
            ref, pin = p.split(".", 1)
            assert ref in self.parts, p
            self.nets.setdefault(net, []).append((ref, pin))

    def X(self, *pins):
        for p in pins:
            ref, pin = p.split(".", 1)
            assert ref in self.parts, p
            self.nc.append((ref, pin))

    def finish(self, box, std_pins, allow_single=()):
        """Check that every symbol pin is used exactly once and return the pin -> net map."""
        pinnet = {}
        for net, pins in self.nets.items():
            for rp in pins:
                assert rp not in pinnet, "pin on two nets: %s (%s, %s)" % (rp, pinnet.get(rp), net)
                pinnet[rp] = net
        for rp in self.nc:
            assert rp not in pinnet, "NC pin has a net: %s" % (rp,)

        def pins_of(part):
            if part.sym in box:
                left, right = box[part.sym]
                return [n for n, _ in left + right]
            return std_pins.get(part.sym, ["1", "2"])

        for ref, part in self.parts.items():
            for pin in pins_of(part):
                assert (ref, pin) in pinnet or (ref, pin) in self.nc, "unassigned pin %s.%s" % (ref, pin)
        for (ref, pin) in list(pinnet) + self.nc:
            assert pin in pins_of(self.parts[ref]), "no such pin %s.%s" % (ref, pin)
        for net, pins in self.nets.items():
            assert len(pins) >= 2 or net in allow_single, "single-pin net %s" % net
        return pinnet


STD_PINS = {"MountingHole": [], "TestPoint": ["1"], "SolderJumper_3_Bridged12": ["1", "2", "3"],
            "R_Potentiometer": ["1", "2", "3"]}

if __name__ == "__main__":
    mod, project_dir, board_dir = load(sys.argv[1])
    print({"PROJECT_DIR": project_dir, "BOARD_DIR": board_dir}.get(sys.argv[2]) or getattr(mod, sys.argv[2]))
