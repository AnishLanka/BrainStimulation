"""Summarise the ERC and DRC JSON reports written by build.sh.

report.py DIR            print counts by type
report.py DIR N          also print the first N items of each type
report.py DIR starved    print REF.PAD of pads with a starved thermal relief
"""
import collections
import json
import os
import re
import sys

out = sys.argv[1]
mode = sys.argv[2] if len(sys.argv) > 2 else "0"
drc = json.load(open(out + "/DRC.json"))
if mode == "starved":
    pads = set()
    for x in drc.get("violations", []):
        if x["type"] == "starved_thermal":
            for i in x["items"]:
                m = re.search(r"pad (\S+) \[.*\] of (\S+)", i["description"])
                if m:
                    pads.add("%s.%s" % (m.group(2), m.group(1)))
    print("\n".join(sorted(pads)))
    sys.exit(0)
show = int(mode)
if os.path.exists(out + "/ERC.json"):
    erc = json.load(open(out + "/ERC.json"))
    v = [x for s in erc["sheets"] for x in s["violations"]]
    print("ERC:", len(v), dict(collections.Counter(x["type"] for x in v)))
for key in ("violations", "unconnected_items", "schematic_parity"):
    items = drc.get(key, [])
    print("DRC %s:" % key, len(items), dict(collections.Counter(x["type"] for x in items)))
    seen = collections.Counter()
    for x in items:
        seen[x["type"]] += 1
        if seen[x["type"]] <= show:
            print("   ", x["type"], "|", x["description"][:110], "|", [i["description"][:60] for i in x["items"]][:2])
