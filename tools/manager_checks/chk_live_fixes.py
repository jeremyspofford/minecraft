# manager overlap/clearance checks (2026-11-18). Run with PYTHONPATH=/home/jeremy/mc-bedrock/tools/pylibs python3 <file>. Pairs semantics: a later `structure load` overwrites every non-void cell of its box.
import sys, glob, os, collections, numpy as np
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ov, fixparse
# live fixes: non-air cells per agent
fx = {}
for d in sorted(glob.glob("/home/jeremy/mc-bedrock/fixes/*")):
    ag = os.path.basename(d); cells = {}
    for f in sorted(glob.glob(d + "/*.txt")):
        b = os.path.basename(f)
        if b.startswith("undo") or "test" in b or "signs" in b or "rm" in b: continue
        for (bx, blk) in fixparse.parse_fixfile(f):
            vol = (bx[3]-bx[0]+1)*(bx[4]-bx[1]+1)*(bx[5]-bx[2]+1)
            if vol > 30000: continue
            for x in range(bx[0], bx[3]+1):
                for y in range(bx[1], bx[4]+1):
                    for z in range(bx[2], bx[5]+1): cells[(x, y, z)] = blk
    fx[ag] = cells; print(ag, "fix cells (last write wins):", len(cells), "non-air:", sum(1 for v in cells.values() if v not in ("air",)))
# staged packs vs live fixes
for fam in ("N_tour", "N_maze", "N_pandora", "N_harbor_fix", "N_islands", "N_deepatl"):
    L = ov.load(fam)
    for ag, cells in fx.items():
        hits = collections.Counter(); kinds = collections.Counter(); ex = []
        for (x, y, z), blk in cells.items():
            if blk in ("air", "water"): continue
            for p in L:
                if p.x <= x < p.x+p.sx and p.y <= y < p.y+p.sy and p.z <= z < p.z+p.sz:
                    i = p.idx[x-p.x, y-p.y, z-p.z]
                    if i >= 0:
                        nm = p.pal[i].replace("minecraft:", "")
                        if nm != blk: kinds[(blk, nm)] += 1; hits[p.name] += 1; ex.append((x, y, z))
        if kinds: print("STAGED %-13s overwrites live-fix content of %-13s: %d cells in %s | %s | e.g. %s" % (fam, ag, sum(kinds.values()), dict(hits), kinds.most_common(6), ex[:3]))
