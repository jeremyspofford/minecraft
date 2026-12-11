#!/usr/bin/env python3
"""Roads + rails -> roads_data (7 bytes per column: int16 x, int16 z, uint8 y, uint8 type, uint8 flag) + preview + stats.   usage: transport.py build
Rails: level through the hills (smoothed, slope <= 1/8), TUNNEL where ground is >=5 above the rail, BRIDGE over water.  Roads: hug the ground (smoothed), bridge over water.
type codes (JS placer): 0 shoulder(grass) 1 dirt_path 2 gravel 3 gray_concrete(road) 4 black_concrete(highway) 5 yellow marking 6 white marking 7 bridge deck
  8 rail bed(gravel) 9 tunnel floor 10 tunnel wall 11 tunnel ceiling 12 tunnel ceiling+lantern 13 bridge railing 14 bridge pier 15 portal stone
flag: 0 none, else 1+rail_direction (the rail block is placed on top of this column).   Needs numpy: PYTHONPATH=<pylibs>."""
import math, sys, base64, struct
import numpy as np
sys.path.insert(0, ".")
import world_plan as W

raw = open("terrain_e.bin", "rb").read()
def E(x, z):
    if x < W.X0 or x > W.X1 or z < W.Z0 or z > W.Z1: return 0
    return (raw[(x - W.X0) * 448 + (z - W.Z0)] + 128) % 256 - 128

def chaikin(pts, it=2):
    for _ in range(it):
        out = [pts[0]]
        for (ax, az), (bx, bz) in zip(pts, pts[1:]):
            out += [(0.75 * ax + 0.25 * bx, 0.75 * az + 0.25 * bz), (0.25 * ax + 0.75 * bx, 0.25 * az + 0.75 * bz)]
        out.append(pts[-1]); pts = out
    return pts

def cells(pts, trim_start=0, trim_end=0):
    """4-connected cell path along a polyline"""
    path = []
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        n = int(max(abs(bx - ax), abs(bz - az)) * 2) + 1
        for k in range(n):
            c = (int(round(ax + (bx - ax) * k / n)), int(round(az + (bz - az) * k / n)))
            if not path or c != path[-1]:
                if path and abs(c[0] - path[-1][0]) + abs(c[1] - path[-1][1]) == 2: path.append((c[0], path[-1][1]))
                if not path or c != path[-1]: path.append(c)
    return path[trim_start: len(path) - trim_end if trim_end else None]

def smooth(a, w):
    a = np.asarray(a, float); k = w // 2
    pad = np.concatenate([np.full(k, a[0]), a, np.full(k, a[-1])])
    return np.convolve(pad, np.ones(w) / w, mode="valid")

def relax(y, per):                                  # limit slope to `per` blocks of rise per step, both directions
    y = list(y)
    for _ in range(3):
        for i in range(1, len(y)): y[i] = min(max(y[i], y[i - 1] - per), y[i - 1] + per)
        for i in range(len(y) - 2, -1, -1): y[i] = min(max(y[i], y[i + 1] - per), y[i + 1] + per)
    return y

CLS = {"highway": dict(half=4, surf=4, shoulder=2), "road": dict(half=2, surf=3, shoulder=2), "lane": dict(half=1, surf=2, shoulder=1), "track": dict(half=1, surf=1, shoulder=1)}
out = {}                                            # (x,z) -> (prio, y, type, flag)
stats = dict(rail_len=0, tunnel=0, bridge=0, road_len=0, road_bridge=0)
def put(x, z, prio, y, typ, flag=0):
    k = (x, z)
    if k not in out or prio < out[k][0]: out[k] = (prio, y, typ, flag)

def lateral(path, i):
    a, b = path[max(0, i - 2)], path[min(len(path) - 1, i + 2)]
    dx, dz = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dz) or 1
    return -dz / L, dx / L

def build_rail(name, pts):
    path = cells(chaikin(pts))
    G = np.array([63 + max(E(x, z), 0) for x, z in path]); wet = np.array([E(x, z) <= -1 for x, z in path])
    y = np.array(relax(smooth(np.minimum(G, 63 + 7), 41), 1 / 8.0))
    y = np.round(np.maximum(y, 64)).astype(int)
    tun = (G - y) >= 5
    for _ in range(4): tun = np.convolve(tun.astype(int), np.ones(3, int), "same") > 0      # grow tunnel mask slightly so portals sit on slopes
    tun &= ~wet
    n = len(path)
    for i, (x, z) in enumerate(path):
        nx, nz = lateral(path, i)
        for d in np.arange(-7, 7.01, 0.5):
            cx, cz = int(round(x + nx * d)), int(round(z + nz * d)); ad = abs(d); prio = ad
            if tun[i]:
                if ad <= 2.5: put(cx, cz, prio, y[i], 9)
                elif ad <= 3.5: put(cx, cz, prio, y[i], 10)
            elif wet[i] or (E(cx, cz) <= -1 and ad <= 3):
                if ad <= 2.5: put(cx, cz, prio, y[i], 7)
                elif ad <= 3.5: put(cx, cz, prio, y[i], 13)
            else:
                if ad <= 1.5: put(cx, cz, prio, y[i], 8)
                elif ad <= 4.5:                                   # embankment / cutting slopes blend back to the ground
                    nat = 63 + E(cx, cz); t = (ad - 1.5) / 3.0
                    put(cx, cz, prio, int(round(y[i] + (nat - y[i]) * t)), 0)
        if wet[i] and i % 10 == 0:
            for sx in (-2, 2):
                cx, cz = int(round(x + nx * sx)), int(round(z + nz * sx)); put(cx, cz, -1, y[i], 14)
        stats["rail_len"] += 1; stats["tunnel"] += int(tun[i]); stats["bridge"] += int(wet[i])
    # rail blocks on the centre columns: shape from neighbours
    def side(a, b): return ((b[0] > a[0]) - (b[0] < a[0]), (b[1] > a[1]) - (b[1] < a[1]))
    for i, c in enumerate(path):
        p = path[i - 1] if i > 0 else None; q = path[i + 1] if i + 1 < n else None
        s = set()
        if p: s.add(side(c, p))
        if q: s.add(side(c, q))
        if len(s) < 2 and (p or q): s = {side(c, (q or p)), tuple(-v for v in side(c, (q or p)))}
        N, S, Ee, Ww = (0, -1), (0, 1), (1, 0), (-1, 0)
        if s == {N, S}: sh = 0
        elif s == {Ee, Ww}: sh = 1
        elif s == {S, Ee}: sh = 6
        elif s == {S, Ww}: sh = 7
        elif s == {N, Ww}: sh = 8
        elif s == {N, Ee}: sh = 9
        else: sh = 0
        if sh in (0, 1) and q and p is not None:                 # slopes: this cell ascends toward the higher neighbour
            up = None
            if y[i + 1] == y[i] + 1 and i + 1 < n: up = side(c, q)
            elif y[i - 1] == y[i] + 1 and i > 0: up = side(c, p)
            if up: sh = {Ee: 2, Ww: 3, N: 4, S: 5}.get(up, sh)
        cur = out.get(c)
        typ = cur[2] if cur else 8
        out[c] = (-5, int(y[i]), typ if typ in (7, 9, 8) else 8, 1 + sh)

def build_road(name, pts, cls):
    cfg = CLS[cls]; path = cells(chaikin(pts))
    G = np.array([63 + max(E(x, z), 0) for x, z in path]); wet = np.array([E(x, z) <= -1 for x, z in path])
    y = np.round(np.maximum(np.array(relax(smooth(G, 17), 1 / 3.0)), 64)).astype(int)
    for i, (x, z) in enumerate(path):
        nx, nz = lateral(path, i); half, sh = cfg["half"], cfg["shoulder"]
        for d in np.arange(-(half + sh + 3), half + sh + 3.01, 0.5):
            cx, cz = int(round(x + nx * d)), int(round(z + nz * d)); ad = abs(d); prio = 10 + ad
            if wet[i] and ad <= half + 1:
                put(cx, cz, prio, y[i], 7 if ad <= half else 13)
            elif ad <= half:
                typ = cfg["surf"]
                if cls == "highway":
                    if abs(d) < 0.5: typ = 5
                    elif abs(abs(d) - half) < 0.5: typ = 6
                put(cx, cz, prio, y[i], typ)
            elif ad <= half + sh: put(cx, cz, prio, y[i], 2 if cls != "track" else 1)
            else:
                nat = 63 + E(cx, cz); t = (ad - half - sh) / 3.0
                put(cx, cz, prio, int(round(y[i] + (nat - y[i]) * t)), 0)
        if wet[i] and i % 8 == 0:
            for sx in (-half + 1, half - 1):
                cx, cz = int(round(x + nx * sx)), int(round(z + nz * sx)); put(cx, cz, 5, y[i], 14)
        stats["road_len"] += 1; stats["road_bridge"] += int(wet[i])

TRIM = {}   # nothing trimmed yet: routes run centre to centre; the settlement builders will cut their own approaches
for name, pts, cls in W.ROADS: build_road(name, pts, cls)
for name, pts in W.RAIL: build_rail(name, pts)

ents = sorted((k[0], k[1], v[1], v[2], v[3]) for k, v in out.items())
blob = b"".join(struct.pack("<hhBBB", x, z, y, t, f) for x, z, y, t, f in ents)
open("roads.bin", "wb").write(blob)
print(f"columns {len(ents)} ({len(blob)} bytes) | rail steps {stats['rail_len']} (tunnel {stats['tunnel']}, bridge {stats['bridge']}) | road steps {stats['road_len']} (bridge {stats['road_bridge']})")
if len(sys.argv) > 1 and sys.argv[1] == "build":
    from PIL import Image
    img = np.zeros((448, 560, 3), np.uint8)
    for ix in range(560):
        for iz in range(448):
            v = E(ix + W.X0, iz + W.Z0)
            img[iz, ix] = (40, 90, 170) if v < 0 else ((235, 235, 240) if v > 78 else ((140, 135, 130) if v > 40 else (150, 195, 110)))
    col = {0: None, 1: (150, 110, 70), 2: (170, 170, 170), 3: (90, 90, 90), 4: (40, 40, 40), 5: (240, 200, 40), 6: (240, 240, 240), 7: (200, 160, 60), 8: (110, 80, 50),
           9: (200, 0, 200), 10: (200, 0, 200), 11: (200, 0, 200), 12: (255, 80, 255), 13: (255, 150, 0), 14: (255, 150, 0)}
    for x, z, y, t, f in ents:
        c = col.get(t)
        if c: img[z - W.Z0, x - W.X0] = c
    for x, z, y, t, f in ents:
        if f: img[z - W.Z0, x - W.X0] = (255, 0, 0) if t not in (9, 10, 11, 12) else (255, 0, 255)
    Image.fromarray(img).resize((1120, 896), Image.NEAREST).save("transport_preview.png"); print("preview written")
