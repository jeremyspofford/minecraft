#!/usr/bin/env python3
"""Ship route planner: Dijkstra over (x, z, orientation) on an 8-block grid.  The ship footprint (88 x 19 rotated) must have sea floor <= LIM everywhere (keel at y57), no land, and keep clear of the two tall
Atlantis domes and the lift shaft.  Moves: forward/backward along the bow axis (1 step = 8 blocks), sideways (penalised), rotate +-90 about the centre (penalised, needs the 88x88 square free).
usage: ship_route.py  -> prints the waypoint list and the cells that need dredging (floor above DRED)"""
import math, sys, heapq, struct, json
sys.path.insert(0, "."); import numpy as np, scene as S
raw = open("terrain_e.bin", "rb").read()
def E(x, z): return 0 if (x < -288 or x > 271 or z < -224 or z > 223) else (raw[(x + 288) * 448 + (z + 224)] + 128) % 256 - 128
CLEAR_ISLETS = [(348, 352, 372, 372)]                       # natural sandbar islet next to the Sandport berth: removed by the channel dredging
def floor(x, z):
    if any(a <= x <= c and b <= z <= d for (a, b, c, d) in CLEAR_ISLETS): return 52
    if -288 <= x <= 271 and -224 <= z <= 223:
        e = E(x, z)
        return 63 + e if e <= -2 else 63 + max(e, 0)
    f = S.seafloor(x, z); return 99 if f is None else f
HALF_L, HALF_W = 44, 10
LIM = 52                                   # sea floor above this (y) is a problem (keel at 57, want >= 5 water below)
DOMES = [(-8, 199, 24), (-89, 199, 15)]    # tall domes (apex >= 60): centre x, z, radius incl. margin -> forbidden when the footprint comes within the apex zone
ISLANDS = [(128, 384, 264, 478), (322, 397, 566, 574), (414, 364, 434, 396)]       # the new jungle and desert islands (land)
def on_island(x, z): return any(a <= x <= c and b <= z <= d for (a, b, c, d) in ISLANDS)
def footprint_ok(cx, cz, o, dred=False):
    hx, hz = (HALF_L, HALF_W) if o in (0, 2) else (HALF_W, HALF_L)
    worst = 0
    for x in range(cx - hx, cx + hx + 1, 6):
        for z in range(cz - hz, cz + hz + 1, 4):
            f = floor(x, z)
            if f >= 63 or on_island(x, z): return False, 99
            worst = max(worst, f)
            for (dx, dz, r) in DOMES:
                if math.hypot(x - dx, z - dz) < 0.45 * r: return False, 99
            if -14 <= x <= -2 and 168 <= z <= 182: return False, 99          # lift shaft
    return (worst <= LIM, worst)
def rot_ok(cx, cz, o, lim=LIM + 6):                      # square 88 x 88 around the centre
    for x in range(cx - 46, cx + 47, 8):
        for z in range(cz - 46, cz + 47, 8):
            f = floor(x, z)
            if f >= 63 or f > lim or on_island(x, z): return False
            for (dx, dz, r) in DOMES:
                if math.hypot(x - dx, z - dz) < 0.45 * r: return False
    return True
def plan(start, goal, X=(-200, 420), Z=(200, 570), step=8, allow_dredge=0):
    lim = LIM + allow_dredge
    cache = {}
    def ok(x, z, o):
        k = (x, z, o)
        if k not in cache:
            good, w = footprint_ok(x, z, o); cache[k] = (w <= lim and w < 99)
        return cache[k]
    pq = [(0, start)]; dist = {start: 0}; prev = {}
    while pq:
        d, c = heapq.heappop(pq)
        if c == goal: break
        if d > dist[c]: continue
        x, z, o = c; bx, bz = [(1, 0), (0, 1), (-1, 0), (0, -1)][o]
        moves = [((x + bx * step, z + bz * step, o), 1.0), ((x - bx * step, z - bz * step, o), 1.6), ((x - bz * step, z + bx * step, o), 3.0), ((x + bz * step, z - bx * step, o), 3.0)]
        for no in ((o + 1) % 4, (o - 1) % 4):
            if rot_ok(x, z, o, lim + 4): moves.append(((x, z, no), 12.0))
        for n, cost in moves:
            if not (X[0] <= n[0] <= X[1] and Z[0] <= n[1] <= Z[1]) or not ok(*n): continue
            nd = d + cost
            if nd < dist.get(n, 1e18): dist[n] = nd; prev[n] = c; heapq.heappush(pq, (nd, n))
    if goal not in prev and goal != start: return None
    out = [goal]
    while out[-1] in prev: out.append(prev[out[-1]])
    return out[::-1]
def compress(path):
    wp = [path[0]]
    for i in range(1, len(path) - 1):
        a, b, c = path[i - 1], path[i], path[i + 1]
        if (b[0] - a[0], b[1] - a[1], b[2] - a[2]) != (c[0] - b[0], c[1] - b[1], c[2] - b[2]): wp.append(b)
    wp.append(path[-1]); return wp
def dredge_cells(path, lim=50):
    """cells under the swept footprint (and the 88x88 square at rotations) whose floor is above `lim`"""
    cells = set()
    for (x, z, o) in path:
        hx, hz = (HALF_L + 2, HALF_W + 2) if o in (0, 2) else (HALF_W + 2, HALF_L + 2)
        for xx in range(x - hx, x + hx + 1):
            for zz in range(z - hz, z + hz + 1): cells.add((xx, zz))
    for a, b in zip(path, path[1:]):
        if a[:2] == b[:2] and a[2] != b[2]:
            for xx in range(a[0] - 46, a[0] + 47):
                for zz in range(a[1] - 46, a[1] + 47): cells.add((xx, zz))
    need = {c: floor(*c) for c in cells if floor(*c) > lim and floor(*c) < 63}
    return cells, need
if __name__ == "__main__":
    H = (-134, 256, 1); Ln = (186, 368, 0); Sd = [(330, 384, 0)]
    out = {}
    for name, a, goals in (("H->L", H, [Ln]), ("L->S", Ln, Sd)):
        best = None
        for g in goals:
            for dr in (4, 8, 12, 16):
                p = plan(a, g, allow_dredge=dr)
                if p: break
            if p and (best is None or len(p) < len(best)): best = p
        out[name] = best
        print(name, None if not best else f"{len(best)} steps, dredge allowance {dr}")
        if best: print(compress(best))
    cells = {}
    for k, p in out.items():
        if p:
            c, n = dredge_cells(p); cells.update(n)
    print("cells needing dredge:", len(cells), "| volume:", sum(f - 47 for f in cells.values()))
    json.dump({k: v for k, v in out.items()}, open("/var/tmp/ship_paths.json", "w"))
