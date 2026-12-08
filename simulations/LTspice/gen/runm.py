import sys, ngrun
ngrun.cmd("set ngbehavior=ltps"); ngrun.cmd("source " + sys.argv[1])
for c in open(sys.argv[2]).read().strip().split("\n"): ngrun.cmd(c)
for l in ngrun.out:
    if any(k in l for k in (" = ", "abort", "rror", "Rows", "too small")) and "scalar" not in l: print(l)
