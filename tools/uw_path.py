#!/usr/bin/env python3
"""Underworld Line geometry: the helix cell path with its heights, shared by underworld_build.py and the train data.
Centre CU=(22,52), track radius RT=52 (clockwise seen from above, +z south: P(phi) = (22 + 52 sin phi, 52 - 52 cos phi), phi=0 at the north tangent point T=(22,0) where the line leaves the existing subway).
s = arc length from the hub (-8,0): 0..30 along z=0 (existing subway, y44), then 30 + 52*phi.  Stations S1..S4 are flat 44-cell arcs centred at phi = 3*pi*k (south, north, south, north)."""
import math
CU = (22, 52); RT = 52; S_T = 30
LEG = 3 * math.pi * RT                                  # one leg = 1.5 turns = 490.1 cells
FLAT = 44
LEVELS = [44, 20, -4, -28, -52]                          # floor block y of S0 (hub) .. S4
STOPS = [("Metro Hub", 0.0), ("Lumen Terraces", S_T + LEG), ("Crystal Reach", S_T + 2 * LEG), ("Forgeheart", S_T + 3 * LEG), ("Erebus", S_T + 4 * LEG)]
S_END = STOPS[-1][1] + FLAT / 2
def target_y(s):
    if s <= S_T: return 44.0
    for k in range(1, 5):
        c = STOPS[k][1]; a, b = c - FLAT / 2, c + FLAT / 2
        prev_b = (STOPS[k - 1][1] + FLAT / 2) if k > 1 else S_T
        if s <= a: return LEVELS[k - 1] - (LEVELS[k - 1] - LEVELS[k]) * (s - prev_b) / (a - prev_b)
        if s <= b: return float(LEVELS[k])
    return float(LEVELS[4])
def pos(s):                                              # centre line point (x, z)
    if s <= S_T: return (-8 + s, 0.0)
    ph = (s - S_T) / RT
    return (CU[0] + RT * math.sin(ph), CU[1] - RT * math.cos(ph))

def build_path(min_step=7):
    """4-connected cell path from T to the end (cells, ys, ss).  The height steps down by one only on a STRAIGHT cell (rails cannot climb while curving) and at least min_step cells after the previous step."""
    cells = [(22, 0)]; ss = [S_T]
    s = S_T; step = 0.2
    while s < S_END:
        s += step; x, z = pos(s); c = (int(round(x)), int(round(z)))
        if c == cells[-1]: continue
        lx, lz = cells[-1]
        if abs(c[0] - lx) + abs(c[1] - lz) == 2:           # diagonal: insert the intermediate cell nearer to the ideal point
            a, b = (c[0], lz), (lx, c[1])
            m = a if math.hypot(a[0] - x, a[1] - z) <= math.hypot(b[0] - x, b[1] - z) else b
            cells.append(m); ss.append(s)
        cells.append(c); ss.append(s)
    n = len(cells)
    straight = [False] * n
    for i in range(1, n - 1):
        straight[i] = (cells[i + 1][0] - cells[i][0], cells[i + 1][1] - cells[i][1]) == (cells[i][0] - cells[i - 1][0], cells[i][1] - cells[i - 1][1])
    ys = []; y = 44; last = -99
    for i in range(n):
        t = round(target_y(ss[i]))
        if y > t and straight[i] and straight[i - 1 if i else 0] and i - last >= min_step: y -= 1; last = i
        ys.append(y)
    return cells, ys, ss, straight

if __name__ == "__main__":
    cells, ys, ss, st = build_path()
    print("cells", len(cells), "end", cells[-1], "y", ys[0], "->", ys[-1], "steps", sum(1 for i in range(1, len(ys)) if ys[i] != ys[i - 1]))
    mx = max(abs(ys[i] - round(target_y(ss[i]))) for i in range(len(ys))); print("max lag behind target:", mx)
    gaps = [j - i for i, j in zip([k for k in range(1, len(ys)) if ys[k] != ys[k - 1]], [k for k in range(1, len(ys)) if ys[k] != ys[k - 1]][1:])]
    print("step spacing min/avg/max:", min(gaps), sum(gaps) // len(gaps), max(gaps))
    for k in range(1, 5):
        c = STOPS[k][1]; i = min(range(len(ss)), key=lambda i: abs(ss[i] - c)); print("stop", STOPS[k][0], "cell", cells[i], "y", ys[i], "target", LEVELS[k])
