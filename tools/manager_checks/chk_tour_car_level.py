# manager overlap/clearance checks (2026-11-18). Run with PYTHONPATH=/home/jeremy/mc-bedrock/tools/pylibs python3 <file>. Pairs semantics: a later `structure load` overwrites every non-void cell of its box.
import sys, json, math, collections, numpy as np
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ov
svc = json.load(open("/home/jeremy/mc-bedrock/tools/tour_service.json"))
P = np.array(svc["pts"], float)
tr = json.load(open("/home/jeremy/mc-bedrock/tools/claude-chat-bridge-pack/scripts/trains_data.js").read().split("TRAINS = ")[1].rsplit(";",1)[0].join(["",""])) if False else None
CAR_LEN, GAP, W, H = 10.0, 1.0, 3.0, 3.3
PITCH = CAR_LEN + GAP
# occupancy: tour content and everything else
def occ_of(fams):
    d = collections.defaultdict(set)
    for fam in fams:
        for p in ov.load(fam):
            xs, ys, zs = np.nonzero(p.solid)
            for x, y, z in zip((xs + p.x).tolist(), (ys + p.y).tolist(), (zs + p.z).tolist()): d[(x, z)].add(y)
    return d
tour = occ_of(["N_tour"])
other = occ_of(["settle", "metro", "harbor", "atlantis", "ports", "sunscar", "verdant", "N_harbor_fix"])
def car_hits(center_s, occ):
    # car centre at arclength s (1 block spacing -> index), heading from points +-2
    i = center_s; n = len(P)
    a = P[max(0, int(math.floor(i)) - 2)]; b = P[min(n - 1, int(math.floor(i)) + 2)]
    hx, hz = b[0] - a[0], b[2] - a[2]; hl = math.hypot(hx, hz) or 1; hx, hz = hx / hl, hz / hl
    j = min(n - 1, max(0, int(round(i)))); c = P[j]
    y0, y1 = c[1], c[1] + H
    hits = []
    R = 7
    for x in range(int(c[0]) - R, int(c[0]) + R + 1):
        for z in range(int(c[2]) - R, int(c[2]) + R + 1):
            ys = occ.get((x, z))
            if not ys: continue
            # cell centre in car frame
            dx, dz = x + 0.5 - c[0], z + 0.5 - c[2]
            f = dx * hx + dz * hz; l = -dx * hz + dz * hx
            # block half extent 0.5 -> conservative oriented overlap (add 0.5*(|hx|+|hz|) style margin)
            m = 0.5 * (abs(hx) + abs(hz))
            if abs(f) < CAR_LEN / 2 + m - 0.05 and abs(l) < W / 2 + m - 0.05:
                for y in ys:
                    if y + 1 > y0 + 0.05 and y < y1: hits.append((x, y, z))
    return hits

def pen_hits(ci, occ):
    n = len(P); i = ci
    a = P[max(0, int(math.floor(i)) - 2)]; b = P[min(n - 1, int(math.floor(i)) + 2)]
    hx, hz = b[0] - a[0], b[2] - a[2]; hl = math.hypot(hx, hz) or 1; hx, hz = hx / hl, hz / hl
    c = P[min(n - 1, max(0, int(round(i))))]
    y0, y1 = c[1], c[1] + H; out = []
    for x in range(int(c[0]) - 7, int(c[0]) + 8):
        for z in range(int(c[2]) - 7, int(c[2]) + 8):
            ys = occ.get((x, z))
            if not ys: continue
            dx, dz = x + 0.5 - c[0], z + 0.5 - c[2]
            f = dx * hx + dz * hz; l = -dx * hz + dz * hx; m = 0.5 * (abs(hx) + abs(hz))
            if abs(f) < CAR_LEN / 2 + m - 0.05 and abs(l) < W / 2 + m - 0.05:
                for y in ys:
                    top = y + 1
                    if top > y0 and y < y1:
                        out.append((round(top - y0, 2) if y + 0.5 < y0 + 1.5 else round(min(top, y1) - max(y, y0), 2), (x, y, z)))
    return out
import collections
for nm, occ in (("tour", tour), ("other", other)):
    deep = []; hist = collections.Counter()
    for s in range(len(P)):
        for off in (-PITCH / 2, PITCH / 2):
            ci = s + off
            if ci < 0 or ci > len(P) - 1: continue
            for d, cell in pen_hits(ci, occ):
                hist[min(int(d * 4) / 4, 3.0)] += 1
                if d > 0.3: deep.append((s, d, cell))
    print(nm, "penetration depth histogram (blocks, bucket 0.25):", sorted(hist.items()))
    print(nm, "conflicts deeper than 0.3 block:", len(deep), "examples:", deep[:10])
import numpy as np
mx = np.zeros(len(P))
for s in range(len(P)):
    m = 0.0
    for off in (-PITCH / 2, PITCH / 2):
        ci = s + off
        if ci < 0 or ci > len(P) - 1: continue
        for d, cell in pen_hits(ci, tour): m = max(m, d)
    mx[s] = m
for thr in (0.1, 0.3, 0.5, 0.75, 1.0):
    print("train positions with level-car/deck penetration >= %.2f block: %d of %d (%.0f%% of the line)" % (thr, (mx >= thr).sum(), len(P), 100.0 * (mx >= thr).mean()))
print("max penetration %.2f at s=%d (x,y,z) = %s" % (mx.max(), int(mx.argmax()), P[int(mx.argmax())].tolist()))
slope = np.abs(np.diff(P[:, 1]))
print("slope >= 0.1 over %.0f%% of the line; >= 0.17 over %.0f%%" % (100 * (slope >= 0.1).mean(), 100 * (slope >= 0.169).mean()))
