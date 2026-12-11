# manager overlap/clearance checks (2026-11-18). Run with PYTHONPATH=/home/jeremy/mc-bedrock/tools/pylibs python3 <file>. Pairs semantics: a later `structure load` overwrites every non-void cell of its box.
import sys, re, json, glob, collections, numpy as np
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ov, fixparse
live = {}
for f in sorted(glob.glob("/tmp/cscan/*.txt")):
    leg = None; layers = []
    for line in open(f):
        if line.startswith("legend "): leg = json.loads(line[7:])
        m = re.match(r"y=(-?\d+) x1=(-?\d+) z1=(-?\d+) (.*)", line.rstrip("\n"))
        if m: layers.append((int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4).split("|")))
    for y, x1, z1, rows in layers:
        for dz, row in enumerate(rows):
            for dx, ch in enumerate(row):
                live[(x1 + dx, y, z1 + dz)] = "air" if ch == "." else leg[ch].split("[")[0].replace("minecraft:", "")
print("live cells read:", len(live))
# expected = old deployed pier pieces
old = {}
for p in ov.load("pier_old"):
    names = np.array([q.replace("minecraft:", "") for q in p.pal] + ["void"], dtype=object)
    for (x, y, z) in list(live.keys()):
        pass
cl = fixparse.parse_fixfile("/var/tmp/pier_v2/clear_cmds.txt")
clear = {}
for b, blk in cl:
    for x in range(b[0], b[3]+1):
        for y in range(b[1], b[4]+1):
            for z in range(b[2], b[5]+1): clear[(x, y, z)] = blk
def expect(c):
    for p in ov.load("pier_old"):
        if p.x <= c[0] < p.x+p.sx and p.y <= c[1] < p.y+p.sy and p.z <= c[2] < p.z+p.sz:
            i = p.idx[c[0]-p.x, c[1]-p.y, c[2]-p.z]
            if i >= 0: return p.pal[i].replace("minecraft:", "")
    return None
cnt = collections.Counter(); bad = []
for c, tgt in clear.items():
    lv = live.get(c)
    if lv is None: cnt["not scanned"] += 1; continue
    ex = expect(c)
    if lv == ex: cnt["live == old pier piece"] += 1
    else:
        cnt["live != old piece"] += 1; bad.append((c, ex, lv, tgt))
print(dict(cnt)); print("mismatches (cell, old-piece block, live block, clear target):", bad[:25])
# also: how much of the old scene (all non-air pier_old cells in the coaster bbox) is present live
tot = 0; ok = 0
for p in ov.load("pier_old"):
    xs, ys, zs = np.nonzero(p.solid)
    for x, y, z in zip((xs+p.x).tolist(), (ys+p.y).tolist(), (zs+p.z).tolist()):
        c = (x, y, z)
        if c in live:
            tot += 1
            if live[c] == p.pal[p.idx[x-p.x, y-p.y, z-p.z]].replace("minecraft:", ""): ok += 1
print("old pier content cells inside the scanned boxes: %d, live identical: %d (%.1f%%)" % (tot, ok, 100.0*ok/max(1,tot)))
