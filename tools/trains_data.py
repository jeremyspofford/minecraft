#!/usr/bin/env python3
"""Train service paths from the rail cells in roads3.bin.  usage: trains_data.py <out.json>
Each service is a shuttle between two stops; the path is the shortest 8-neighbour walk over rail cells between the nearest rail cells to the stop positions, then smoothed
(centred moving average) and resampled at 1-block spacing.  y = rail block level (data y + 1) + 0.1.   Stops carry the path distance of the train CENTRE."""
import json, math, struct, sys, collections
HERE = __import__("os").path.dirname(__import__("os").path.abspath(__file__))
rr = open(HERE + "/roads3.bin", "rb").read(); RAIL = {}
for i in range(0, len(rr), 7):
    x, z, y, t, f = struct.unpack("<hhBBB", rr[i:i + 7])
    if f & 0x3f: RAIL[(x, z)] = y
def nearest(p): return min(RAIL, key=lambda c: (c[0] - p[0]) ** 2 + (c[1] - p[1]) ** 2)
def bfs(a, b):
    prev = {a: None}; q = collections.deque([a])
    while q:
        c = q.popleft()
        if c == b: break
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                n = (c[0] + dx, c[1] + dz)
                if n in RAIL and n not in prev and abs(RAIL[n] - RAIL[c]) <= 1: prev[n] = c; q.append(n)
    if b not in prev: return None
    out = []; c = b
    while c: out.append(c); c = prev[c]
    return out[::-1]

CAR_LEN, GAP, CARS = 10.0, 1.0, 2                       # 2 cars of 10 blocks (pitch 11) -> consist 21 blocks: fits the 22-28 long platforms
TRAIN = CARS * CAR_LEN + (CARS - 1) * GAP
# service: name, stop A (name, x, z), stop B (name, x, z), B is a terminal at the track end? (train front stops 1 block before the last rail cell)
# stop = (name, x, z, mode): mode "pos" -> the train CENTRE stops at the path point nearest to (x, z) (platforms); "end" -> the front stops 1 block before the end of the track
SERVICES = [
    ("West line",   ("Metro Central", -8, 0, "pos"),   ("Westfield West", -230, 1, "end")),
    ("Harbor line", ("Westfield", -241, 27, "pos"),    ("Harbor Terminus", -157, 122, "pos")),
    ("North line",  ("Metro Central", -8, 0, "pos"),   ("Northgate North", -46, -136, "end")),
    ("Sky line",    ("Northgate", -21, -150, "pos"),   ("Skyport", 103, -141, "pos")),
    ("East line",   ("Metro Central", -8, 0, "pos"),   ("Deepholm", 140, 40, "pos")),
    ("Fair line",   ("Deepholm", 140, 40, "pos"),      ("Fairground", 220, 0, "pos")),
    ("South line",  ("Metro Central", -8, 0, "pos"),   ("Atlantis", -8, 158, "end")),
]
def smooth(pts, w=4):
    out = []
    for i in range(len(pts)):
        lo, hi = max(0, i - w), min(len(pts) - 1, i + w); n = hi - lo + 1
        out.append((sum(p[0] for p in pts[lo:hi + 1]) / n, sum(p[1] for p in pts[lo:hi + 1]) / n, sum(p[2] for p in pts[lo:hi + 1]) / n))
    out[0] = pts[0]; out[-1] = pts[-1]
    return out
def resample(pts, step=1.0):
    out = [pts[0]]; acc = 0.0
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b)
        if d == 0: continue
        while acc + d >= step:
            t = (step - acc) / d; a = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t); out.append(a); d = math.dist(a, b); acc = 0.0
        acc += d
    if math.dist(out[-1], pts[-1]) > 0.01: out.append(pts[-1])
    return out

if __name__ == "__main__":
    res = []
    half = TRAIN / 2
    for name, A, B in SERVICES:
        # the path runs between the two nearest rail cells; for "pos" stops the route is cut at the platform-centre cell, for "end" stops it runs to the end of the track (the Metro crossing / line ends)
        ca, cb = nearest(A[1:3]), nearest(B[1:3]); path = bfs(ca, cb)
        if not path: print("NO PATH", name, ca, cb); continue
        pts = [(c[0] + 0.5, RAIL[c] + 1.1, c[1] + 0.5) for c in path]
        pts = resample(smooth(pts, 5), 1.0)
        L = len(pts) - 1
        # extend the path beyond "pos" stops (the rails continue there) so the cars behind/ahead of the centre are on the line: the runtime extrapolates along the end tangent
        sA = 0.0 if A[3] == "pos" else half + 1.0
        sB = float(L) if B[3] == "pos" else L - half - 1.0
        res.append(dict(name=name, stopA=A[0], stopB=B[0], L=L, sA=sA, sB=sB, pts=[[round(p[0], 2), round(p[1], 2), round(p[2], 2)] for p in pts]))
        ys = [p[1] for p in pts]
        print(f"{name:12s} {A[0]:14s} -> {B[0]:16s} length {L:4d} y {min(ys):.1f}..{max(ys):.1f}  sA={sA:.1f} sB={sB:.1f}")
    # the Underworld Line: hub (-8,0) along the subway to the tangent point T(22,0), then the helix (uw_path.py); stops at the hub and the four stations
    import uw_path as UP
    cells, ys, ss, _ = UP.build_path()
    raw = [(x + 0.5, 45.1, 0.5) for x in range(-8, 22)] + [(c[0] + 0.5, y + 1.1, c[1] + 0.5) for c, y in zip(cells, ys)]
    upts = resample(smooth(raw, 6), 1.0); L = len(upts) - 1
    def near(x, z, y): return min(range(len(upts)), key=lambda i: (upts[i][0] - x) ** 2 + (upts[i][2] - z) ** 2 + (upts[i][1] - y) ** 2 * 4)
    stops = [dict(name=UP.STOPS[0][0], s=0.0)]
    for k in range(1, 5):
        px, pz = UP.pos(UP.STOPS[k][1]); i = near(px + 0.5, pz + 0.5, UP.LEVELS[k] + 1.1); stops.append(dict(name=UP.STOPS[k][0], s=float(i)))
    res.append(dict(name="Underworld Line", stopA=stops[0]["name"], stopB=stops[-1]["name"], L=L, sA=0.0, sB=stops[-1]["s"], stops=stops, acc=3.0, vmax=14.0, dwellA=20, dwellMid=12, dwellB=25,
                    pts=[[round(p[0], 2), round(p[1], 2), round(p[2], 2)] for p in upts]))
    print(f"Underworld Line: length {L}, stops {[(d['name'], d['s']) for d in stops]}")
    # the Atlantis lift: a cabin on a vertical path down the glass shaft (x-10..-6, z173..177) from the causeway end (y64 deck) to the dome gate (y28 floor)
    top, bot = 64.05, 28.05; n = int(round(top - bot))
    res.append(dict(name="Atlantis Lift", stopA="Atlantis Landing", stopB="Atlantis", L=n, sA=0.0, sB=float(n), entity="cw:lift_cab", deck=[-9, -7, 63, 174, 176], cars=1, acc=1.5, vmax=5.0, dwellA=19, period=60, fixedYaw=True, manual=True,
                    buttons=[dict(x=-10, y=65, z=172, kind="call", stop=0), dict(x=-6, y=65, z=172, kind="call", stop=0), dict(x=-10, y=29, z=181, kind="call", stop=1), dict(x=-6, y=29, z=181, kind="call", stop=1),
                             dict(x=-9, y=66, z=175, kind="send", stop=0), dict(x=-7, y=66, z=175, kind="send", stop=0), dict(x=-9, y=30, z=175, kind="send", stop=1), dict(x=-7, y=30, z=175, kind="send", stop=1)],
                    pts=[[-7.5, round(top - k, 2), 175.5] for k in range(n + 1)]))
    print(f"{'Atlantis Lift':12s} Atlantis Landing -> Atlantis          length {n:4d}")
    # the Grand Tour: elevated line to every area; generated by tour_build.py from tour_stops.py (tools/tour_service.json) - rebuild with `PYTHONPATH=pylibs python3 tour_build.py all`
    tour = HERE + "/tour_service.json"
    if __import__("os").path.exists(tour):
        svc = json.load(open(tour)); res.append(svc)
        print(f"{'Grand Tour':12s} {svc['stopA']} -> {svc['stopB']}  length {svc['L']:4d}, {len(svc['stops'])} stops")
    json.dump(dict(train=dict(cars=CARS, car_len=CAR_LEN, gap=GAP), services=res), open(sys.argv[1], "w"))
