# manager overlap/clearance checks (2026-11-18). Run with PYTHONPATH=/home/jeremy/mc-bedrock/tools/pylibs python3 <file>. Pairs semantics: a later `structure load` overwrites every non-void cell of its box.
import sys, time
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ov, numpy as np
existing = ["settle","metro","harbor","atlantis","deepholm","ports","sunscar","verdant"]
new = ["N_maze","N_tour","N_pandora","N_harbor_fix","N_pier_v2","N_islands","N_deepatl"]
def show(a, b):
    tot, wipe, repl, per, kinds, boxes = ov.pair(ov.load(a), ov.load(b))
    if tot:
        print("EARLIER %-12s -> LATER %-12s : %d cells differ (%d later=air/water/void-> wipes content, %d replaced by other content)" % (a, b, tot, wipe, repl))
        for (pn, qn), n in per.most_common(6): print("      %s x %s: %d  box=%s" % (pn, qn, n, boxes[(pn,qn)]))
        print("      kinds:", kinds.most_common(8))
    return tot
if __name__ == "__main__":
    for n in new:
        for e in existing:
            show(e, n)
