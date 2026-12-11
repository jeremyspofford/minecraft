#!/usr/bin/env python3
"""Compare two scans from a console log.  usage: scan_diff.py <console.log> --a N --b M [--within x1,z1,x2,z2]
Prints how many blocks changed, grouped by old->new block, with bounding boxes.  --within limits to a world x/z window
(used to prove a neighbouring structure was NOT touched)."""
import json, re, sys, collections

args = sys.argv[1:]; path = args.pop(0); A = B = None; within = None
while args:
    a = args.pop(0)
    if a == "--a": A = int(args.pop(0))
    elif a == "--b": B = int(args.pop(0))
    elif a == "--within": within = tuple(int(v) for v in args.pop(0).split(","))

text = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", open(path, errors="replace").read()).replace("\r", "")
scans, cur = [], {"layers": {}, "legend": None}
for line in text.split("\n"):
    if "[CLAUDE-SCAN] " not in line: continue
    body = line.split("[CLAUDE-SCAN] ", 1)[1].rstrip()
    m = re.match(r"y=(-?\d+) x1=(-?\d+) z1=(-?\d+) (.*)$", body)
    if m: cur["layers"][int(m[1])] = (int(m[2]), int(m[3]), m[4].split("|"))
    elif body.startswith("legend "): cur["legend"] = json.loads(body[7:])
    elif body.startswith("done"): scans.append(cur); cur = {"layers": {}, "legend": None}

def grid(sc):
    g = {}
    for y, (x1, z1, rows) in sc["layers"].items():
        for j, r in enumerate(rows):
            for i, ch in enumerate(r):
                g[(x1 + i, y, z1 + j)] = "air" if ch == "." else sc["legend"].get(ch, "?").replace("minecraft:", "")
    return g

ga, gb = grid(scans[A]), grid(scans[B])
chg = collections.defaultdict(list)
for k in ga:
    if k in gb and ga[k] != gb[k]:
        if within and not (within[0] <= k[0] <= within[2] and within[1] <= k[2] <= within[3]): continue
        chg[(re.sub(r"\[.*", "", ga[k]), re.sub(r"\[.*", "", gb[k]))].append(k)
tot = sum(len(v) for v in chg.values())
print(f"scan {A} -> scan {B}: {tot} blocks changed" + (f" (inside window x,z={within})" if within else ""))
for (o, n), cells in sorted(chg.items(), key=lambda kv: -len(kv[1]))[:14]:
    xs, ys, zs = zip(*cells)
    print(f"  {len(cells):5d}  {o:28s} -> {n:12s}  x{min(xs)}..{max(xs)} y{min(ys)}..{max(ys)} z{min(zs)}..{max(zs)}")
non_air_left = [k for k in gb if gb[k] != "air" and k in ga and ga[k] != "air" and ga[k] == gb[k]]
print(f"  unchanged non-air blocks in the scanned area: {len(non_air_left)}")
