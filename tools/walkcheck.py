#!/usr/bin/env python3
"""No-jump walkability check on a scanned region (from [CLAUDE-SCAN] lines).
usage: walkcheck.py <console.log> --scan N --start x,y,z --goal x,y,z [--any-goal-y Y]
Positions are SUPPORT blocks (the block you stand on).  Rules (approximate Minecraft physics, no jumping):
  level move: allowed;  up 1: only onto a stair that ascends in the movement direction;  down 1: always;
  body needs 2 free cells above the support (air / carpet only)."""
import json, re, sys, collections

args = sys.argv[1:]
path = args.pop(0); extent = False; scan_i = -1; start = goal = None; goal_y = None
while args:
    a = args.pop(0)
    if a == "--scan": scan_i = int(args.pop(0))
    elif a == "--start": start = tuple(int(v) for v in args.pop(0).split(","))
    elif a == "--goal": goal = tuple(int(v) for v in args.pop(0).split(","))
    elif a == "--extent": extent = True                  # flood the whole reachable area and print per-level bounding boxes
    elif a == "--goal-y": goal_y = int(args.pop(0))       # reach ANY standable cell whose support block is at this y

text = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", open(path, errors="replace").read()).replace("\r", "")
scans, cur = [], {"layers": {}, "legend": None}
for line in text.split("\n"):
    if "[CLAUDE-SCAN] " not in line: continue
    body = line.split("[CLAUDE-SCAN] ", 1)[1].rstrip()
    m = re.match(r"y=(-?\d+) x1=(-?\d+) z1=(-?\d+) (.*)$", body)
    if m: cur["layers"][int(m[1])] = (int(m[2]), int(m[3]), m[4].split("|"))
    elif body.startswith("legend "): cur["legend"] = json.loads(body[7:])
    elif body.startswith("done"): scans.append(cur); cur = {"layers": {}, "legend": None}
sc = scans[scan_i]; legend = sc["legend"]
grid = {}
for y, (x1, z1, rows) in sc["layers"].items():
    for j, r in enumerate(rows):
        for i, ch in enumerate(r):
            grid[(x1 + i, y, z1 + j)] = "air" if ch == "." else ("?" if ch == "?" else legend.get(ch, "?"))

ASC = {0: (1, 0), 1: (-1, 0), 2: (0, 1), 3: (0, -1)}      # stair ascends toward +x / -x / +z / -z
def kind(b):
    if b == "air" or b.endswith("_carpet") or b.startswith("light_block"): return "free"      # invisible light blocks have no collision
    if b.split("[")[0].strip().replace("minecraft:", "").endswith("rail"): return "free"      # rails have no collision box: you walk straight across them (not a support either)
    return "stair" if "_stairs" in b else "solid"
def stair_dir(b): return ASC[int(re.search(r"weirdo_direction=(\d)", b)[1])]
def free(p): return kind(grid.get(p, "?")) == "free" and grid.get(p, "?") != "?"
def standable(x, y, z):
    b = grid.get((x, y, z), "?")
    return kind(b) in ("solid", "stair") and "slab" not in b and free((x, y + 1, z)) and free((x, y + 2, z))

def neighbours(p):
    x, s, z = p
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, nz = x + dx, z + dz
        for ns in (s, s + 1, s - 1):
            if not standable(nx, ns, nz): continue
            if ns == s + 1:                                   # up 1: only onto a stair, and not from its HIGH end (that is a 1-block wall);
                nb = grid[(nx, ns, nz)]                       # entering along the ascent or from the side onto the half-block step is fine
                if kind(nb) != "stair": continue
                ax, az = stair_dir(nb)
                if (dx, dz) == (-ax, -az): continue
            yield (nx, ns, nz)

seen = {start: None}; q = collections.deque([start])
while q:
    p = q.popleft()
    if not extent and (p == goal or (goal_y is not None and p[1] == goal_y)):
        goal = p; break
    for n in neighbours(p):
        if n not in seen: seen[n] = p; q.append(n)
if extent:
    lv = collections.defaultdict(list)
    for p in seen: lv[p[1]].append(p)
    for y in sorted(lv):
        xs = [p[0] for p in lv[y]]; zs = [p[2] for p in lv[y]]
        print(f"level {y}: {len(lv[y])} cells  x {min(xs)}..{max(xs)}  z {min(zs)}..{max(zs)}")
    far = max(seen, key=lambda p: abs(p[2] - start[2]) * 1000 - abs(p[0] - start[0]) + (5000 if p[1] == start[1] else 0))
    print("farthest same-level cell from start (suggested goal):", f"{far[0]},{far[1]},{far[2]}")
    sys.exit(0)
print("start standable:", standable(*start), "| goal standable:", standable(*goal) if goal else None)
if goal in seen:
    path_ = []; p = goal
    while p: path_.append(p); p = seen[p]
    path_.reverse()
    print(f"REACHABLE without jumping: {len(path_)-1} moves. Support-block path (condensed):")
    last = None; out = []
    for p in path_:
        if last is None or p[1] != last[1]: out.append(p)       # print where the level changes
        last = p
    print("  " + " -> ".join(f"({x},{y},{z})" for x, y, z in [path_[0]] + out[1:] + [path_[-1]]))
else:
    reach = sorted({p[1] for p in seen})
    print("NOT reachable. Support levels reached:", reach, "| max level reached:", max(reach))
