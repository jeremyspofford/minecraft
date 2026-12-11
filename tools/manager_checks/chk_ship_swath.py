# manager overlap/clearance checks (2026-11-18). Run with PYTHONPATH=/home/jeremy/mc-bedrock/tools/pylibs python3 <file>. Pairs semantics: a later `structure load` overwrites every non-void cell of its box.
import sys, json
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ov, numpy as np
R = json.load(open("/home/jeremy/mc-bedrock/tools/ship_route.json"))
def expand(start, ops, patch=False):
    ops = [dict(o) for o in ops]
    if patch and ops[0].get("n") == 16 and ops[2].get("n") == 224: ops[0]["n"] = 38; ops[2]["n"] = 202
    x, z, o = start; poses = [(x, z, o)]
    D = {"E": (1, 0), "W": (-1, 0), "N": (0, -1), "S": (0, 1)}
    for op in ops:
        if op["op"] == "move":
            dx, dz = D[op["dir"]]
            for i in range(op["n"]): x += dx; z += dz; poses.append((x, z, o))
        else:
            o2 = (o + op["d"]) % 4
            poses.append((x, z, "rot"))      # union of both orientations + the 88 x 88 square
            o = o2; poses.append((x, z, o))
    return poses
def hull(x, z, o):
    if o == "rot": return (x - 44, x + 44, z - 44, z + 44)
    return (x - 44, x + 44, z - 9, z + 9) if o in (0, 2) else (x - 9, x + 9, z - 44, z + 44)
# tour cells
cells = []
for p in ov.load("N_tour"):
    xs, ys, zs = np.nonzero(p.solid)
    cells.append(np.stack([xs + p.x, ys + p.y, zs + p.z], 1))
C = np.concatenate(cells); print("tour cells", len(C))
for label, ops, start, patch in (("H->L (patched turn x=-96)", R["H->L"], tuple(R["berths"]["harbor"]), True), ("H->L (data, old turn x=-118)", R["H->L"], tuple(R["berths"]["harbor"]), False), ("L->S", R["L->S"], (190, 372, 0), False)):
    poses = expand(start, ops, patch)
    hit = 0; first = None
    ymask = (C[:, 1] >= 57) & (C[:, 1] <= 105)
    Cy = C[ymask]
    for (x, z, o) in poses[::2]:
        x1, x2, z1, z2 = hull(x, z, o)
        m = (Cy[:, 0] >= x1) & (Cy[:, 0] <= x2) & (Cy[:, 2] >= z1) & (Cy[:, 2] <= z2)
        n = int(m.sum())
        if n: hit += n; first = first or ((x, z, o), Cy[m][:3].tolist())
    print(label, "poses", len(poses), "tour cells inside ship box (y57..105):", hit, first)
    xs = [p[0] for p in poses]; zs = [p[1] for p in poses]
    print("   route bbox x", min(xs), max(xs), "z", min(zs), max(zs))
# marquee / lighthouse / sandport items vs the ship L->S and berth: positions of live features
feat = {"Sandport marquee": (316, 354, 64, 80, 398, 400), "Liana lighthouse": (232, 236, 64, 92, 384, 388), "Harbor lighthouse": (-145, -141, 64, 100, 166, 170),
        "Harbor gangway/wharf": (-149, -143, 63, 68, 250, 262)}
for label, ops, start, patch in (("H->L patched", R["H->L"], tuple(R["berths"]["harbor"]), True), ("L->S", R["L->S"], (190, 372, 0), False)):
    poses = expand(start, ops, patch)
    for fn, (x1, x2, y1, y2, z1, z2) in feat.items():
        hits = []
        for (x, z, o) in poses:
            a1, a2, b1, b2 = hull(x, z, o)
            if a1 <= x2 and a2 >= x1 and b1 <= z2 and b2 >= z1: hits.append((x, z, o))
        print(label, "vs", fn, "->", "ship box overlaps at %d poses, e.g. %s" % (len(hits), hits[:3]) if hits else "no overlap")
