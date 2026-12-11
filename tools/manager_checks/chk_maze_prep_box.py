# manager overlap/clearance checks (2026-11-18). Run with PYTHONPATH=/home/jeremy/mc-bedrock/tools/pylibs python3 <file>. Pairs semantics: a later `structure load` overwrites every non-void cell of its box.
import sys, collections, numpy as np
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ov
box = (266, 549, 66, 95, -154, 145)
for fam in ("settle", "metro", "harbor", "ports", "N_tour", "N_pandora", "N_harbor_fix"):
    for p in ov.load(fam):
        x0, x1 = max(p.x, box[0]), min(p.x+p.sx-1, box[1]); y0, y1 = max(p.y, box[2]), min(p.y+p.sy-1, box[3]); z0, z1 = max(p.z, box[4]), min(p.z+p.sz-1, box[5])
        if x0 > x1 or y0 > y1 or z0 > z1: continue
        s = p.solid[x0-p.x:x1-p.x+1, y0-p.y:y1-p.y+1, z0-p.z:z1-p.z+1]
        n = int(s.sum())
        if n:
            ids = p.idx[x0-p.x:x1-p.x+1, y0-p.y:y1-p.y+1, z0-p.z:z1-p.z+1][s]
            c = collections.Counter(np.array([q.replace("minecraft:","") for q in p.pal], dtype=object)[ids].tolist())
            xs, ys, zs = np.nonzero(s)
            print(fam, p.name, "content cells inside the maze prep box:", n, "x%d..%d y%d..%d z%d..%d" % (xs.min()+x0, xs.max()+x0, ys.min()+y0, ys.max()+y0, zs.min()+z0, zs.max()+z0), c.most_common(6))
print("done")
