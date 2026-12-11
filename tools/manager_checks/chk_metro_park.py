# manager overlap/clearance checks (2026-11-18). Run with PYTHONPATH=/home/jeremy/mc-bedrock/tools/pylibs python3 <file>. Pairs semantics: a later `structure load` overwrites every non-void cell of its box.
import sys, glob, os, collections, numpy as np
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ov, fixparse
cells = {}
for f in sorted(glob.glob("/home/jeremy/mc-bedrock/fixes/metro-towns/*.txt")):
    b = os.path.basename(f)
    if b.startswith("undo") or "test" in b or "signs" in b or "rm" in b: continue
    for (bx, blk) in fixparse.parse_fixfile(f):
        if (bx[3]-bx[0]+1)*(bx[4]-bx[1]+1)*(bx[5]-bx[2]+1) > 30000: continue
        for x in range(bx[0], bx[3]+1):
            for y in range(bx[1], bx[4]+1):
                for z in range(bx[2], bx[5]+1): cells[(x, y, z)] = (blk.split("[")[0], b)
T = ov.load("N_tour")
rows = []
for (x, y, z), (blk, f) in sorted(cells.items()):
    if blk in ("air", "water"): continue
    for p in T:
        if p.x <= x < p.x+p.sx and p.y <= y < p.y+p.sy and p.z <= z < p.z+p.sz:
            i = p.idx[x-p.x, y-p.y, z-p.z]
            if i >= 0: rows.append(((x, y, z), blk, p.pal[i].replace("minecraft:",""), f))
print(len(rows)); [print(r) for r in rows]
# signs (excluded above): metro park signs near the tour pad?
for f in glob.glob("/home/jeremy/mc-bedrock/fixes/metro-towns/signs*.txt"): print(f, open(f).read()[:200].replace("\n"," | "))
