#!/usr/bin/env python3
"""Roads + rails v2 ("real-world infrastructure")  ->  roads2.bin (same 7-byte column format as roads.bin) + profile plots + stats.   usage: transport2.py build
Rules (user, 2026-11-16): turns and grades must be GRADUAL; build the land up (cut/fill with gentle side slopes) beside the road instead of stepping the
road by one block every 10-20 blocks; bridges/tunnels where the change is abrupt.
 * alignment: the waypoint polyline of world_plan.py is rounded with circular arcs of a minimum radius (rail 45, highway 40, road 26, lane 14).
 * vertical profile: dynamic programming over the integer height of every path cell. A +-1 step needs a run of >= MINRUN cells since the previous step
   (rail 30, highway 18, road 14, lane 10), twice that when the direction reverses (crest/sag); steps only on straight cells and never on bridges.
   Earthwork cost keeps the road within ~4 blocks of the ground; deeper cuts become tunnels (rail + road), water becomes a bridge.
 * side slopes: fill 1:3, cut 1:2 down to the natural ground (so the land is built up beside the road).
 * road steps (1 block) are placed as stairs so they can be walked; rail steps use ascending rails.
type codes: 0 slope/shoulder grass, 1 dirt_path, 2 gravel, 3 gray concrete, 4 black concrete, 5 yellow, 6 white, 7 bridge deck, 8 rail bed, 9 tunnel floor, 10 tunnel wall,
 13 bridge railing, 14 pier, 16-19 gray road step stairs (asc E,W,S,N), 20-23 highway step stairs, 24-27 lane/track step stairs.   flag: 0 none else 1+rail_direction.
Needs numpy (PYTHONPATH=<pylibs>). Inside the Metro Central circle (r<=CITY_R) the OLD roads.bin entries are kept (the city was built around them)."""
import math, struct, sys
import numpy as np
sys.path.insert(0, ".")
import world_plan as W

CX, CZ, CITY_R = -8, 0, 76
raw = open("terrain_e.bin", "rb").read()
def E(x, z):
    if x < W.X0 or x > W.X1 or z < W.Z0 or z > W.Z1: return 0
    return (raw[(x - W.X0) * 448 + (z - W.Z0)] + 128) % 256 - 128
def ground(x, z): return 63 + max(E(x, z), 0)

KIND = {   # radius, minrun, ymax, tunnel allowed, half-width, shoulder
    "rail":    dict(R=45, minrun=30, ymax=74, tunnel=True,  half=1.5, shoulder=1.0, surf=8),
    "highway": dict(R=40, minrun=18, ymax=76, tunnel=False, half=4.0, shoulder=2.0, surf=4),
    "road":    dict(R=26, minrun=14, ymax=76, tunnel=True,  half=2.0, shoulder=2.0, surf=3),
    "lane":    dict(R=14, minrun=10, ymax=74, tunnel=False, half=1.0, shoulder=1.0, surf=2),
    "track":   dict(R=14, minrun=10, ymax=74, tunnel=False, half=1.0, shoulder=1.0, surf=1),
}
FILL_RATIO, CUT_RATIO = 3.0, 2.0

# ------------------------------------------------------------------ alignment
def fillet(pts, R):
    pts = [np.array(p, float) for p in pts]; out = [pts[0]]; minR = 1e9
    for i in range(1, len(pts) - 1):
        A, B, C = pts[i - 1], pts[i], pts[i + 1]
        ab, cb = A - B, C - B; la, lc = np.linalg.norm(ab), np.linalg.norm(cb); v1, v2 = ab / la, cb / lc
        ang = math.acos(max(-1.0, min(1.0, float(v1 @ v2))))             # interior angle
        if ang > math.pi - 0.03: out.append(B); continue
        phi = math.pi - ang; t = R * math.tan(phi / 2); tmax = 0.48 * min(la, lc)
        Re = R
        if t > tmax: t = tmax; Re = t / math.tan(phi / 2)
        minR = min(minR, Re)
        P1, P2 = B + v1 * t, B + v2 * t
        bis = (v1 + v2); bis /= np.linalg.norm(bis); Cc = B + bis * (Re / math.sin(ang / 2))
        a1 = math.atan2(*(P1 - Cc)[::-1]); a2 = math.atan2(*(P2 - Cc)[::-1]); da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        n = max(2, int(abs(da) * Re / 0.5))
        for k in range(n + 1):
            a = a1 + da * k / n; out.append(Cc + Re * np.array([math.cos(a), math.sin(a)]))
    out.append(pts[-1]); return [tuple(p) for p in out], (minR if minR < 1e8 else None)

def cells(pts):
    path = []
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        n = int(max(abs(bx - ax), abs(bz - az)) * 2) + 1
        for k in range(n):
            c = (int(round(ax + (bx - ax) * k / n)), int(round(az + (bz - az) * k / n)))
            if not path or c != path[-1]:
                if path and abs(c[0] - path[-1][0]) + abs(c[1] - path[-1][1]) == 2: path.append((c[0], path[-1][1]))
                if not path or c != path[-1]: path.append(c)
    return path

# ------------------------------------------------------------------ vertical profile (DP)
def profile(path, kind, y_start=None):
    K = KIND[kind]; n = len(path); minrun = K["minrun"]; RC = 2 * minrun
    ymin, ymax = 64, K["ymax"]; NY = ymax - ymin + 1
    G = np.array([ground(x, z) for x, z in path], float)
    wet = np.array([E(x, z) <= -1 for x, z in path])
    mv = [(path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1]) for i in range(n - 1)]
    canstep = np.zeros(n, bool)
    for i in range(1, n - 2):
        canstep[i] = (mv[i - 1] == mv[i] == mv[i + 1]) and not wet[i] and not wet[i + 1] and not wet[i - 1] and not wet[i + 2]
    lv = np.arange(ymin, ymax + 1)
    def cost(i):
        if wet[i]: return 2.0 + 0.3 * (lv - 64)
        d = lv - G[i]; c = np.where(d > 0, 0.45 * np.minimum(d, 6) ** 2 + 8.0 * np.maximum(d - 6, 0), 0.0)
        k = np.maximum(-d, 0)
        if K["tunnel"]: cut = np.where(k <= 4, 0.6 * k * k, 6.0 + 0.05 * k)
        else: cut = 0.6 * k * k + 4.0 * np.maximum(k - 6, 0) ** 2
        return c + np.where(d < 0, cut, 0.0)
    STEP = 14.0; INF = 1e15
    C = np.full((NY, 3, RC + 1), INF)
    y0 = 64 if y_start is None else int(y_start)
    C[y0 - ymin, 0, RC] = cost(0)[y0 - ymin]
    src = np.zeros((n, NY, 3, RC + 1), np.int32)
    flat = lambda y, d, r: (y * 3 + d) * (RC + 1) + r
    Y, D, R_ = np.meshgrid(np.arange(NY), np.arange(3), np.arange(RC + 1), indexing="ij")
    SRC_STAY_PREV = flat(Y, D, np.maximum(R_ - 1, 0))
    for i in range(n - 1):
        New = np.full_like(C, INF); S = np.zeros((NY, 3, RC + 1), np.int32)
        # stay: r -> r+1 (RC absorbs)
        New[:, :, 2:] = C[:, :, 1:RC]; S[:, :, 2:] = SRC_STAY_PREV[:, :, 2:]
        both = C[:, :, RC - 1] <= C[:, :, RC]
        stay_cap = np.minimum(C[:, :, RC - 1], C[:, :, RC])
        New[:, :, RC] = stay_cap
        S[:, :, RC] = np.where(both, flat(Y[:, :, 0], D[:, :, 0], RC - 1), flat(Y[:, :, 0], D[:, :, 0], RC))
        if RC == 1: pass
        if canstep[i]:
            # step up from level y to y+1 (new state dir=1, run=1); allowed from d in (0,1) with r>=minrun, d==2 with r>=RC(=2*minrun)
            for dirn, (dnew, okd) in ((+1, (1, (0, 1))), (-1, (2, (0, 2)))):
                best = np.full(NY, INF); bsrc = np.zeros(NY, np.int32)
                for d in range(3):
                    need = minrun if d in okd else RC
                    sub = C[:, d, need:]; arg = sub.argmin(axis=1); val = sub.min(axis=1)
                    upd = val < best; best = np.where(upd, val, best)
                    bsrc = np.where(upd, flat(np.arange(NY), d, arg + need), bsrc)
                if dirn == 1:
                    cand = best[:-1] + STEP; tgt = np.arange(1, NY); sr = bsrc[:-1]
                else:
                    cand = best[1:] + STEP; tgt = np.arange(0, NY - 1); sr = bsrc[1:]
                better = cand < New[tgt, dnew, 1]
                New[tgt[better], dnew, 1] = cand[better]; S[tgt[better], dnew, 1] = sr[better]
        New += cost(i + 1)[:, None, None]
        src[i + 1] = S; C = New
    fin = np.unravel_index(np.argmin(C), C.shape)
    ys = np.zeros(n, int); cur = flat(*fin)
    for i in range(n - 1, -1, -1):
        yy = cur // (3 * (RC + 1)); ys[i] = yy + ymin
        cur = int(src[i, yy, (cur // (RC + 1)) % 3, cur % (RC + 1)]) if i > 0 else cur
    return ys, G, wet, float(C.min())

# ------------------------------------------------------------------ rasterising
out = {}                                              # (x,z) -> (prio, y, type, flag)
stats = {}
def put(x, z, prio, y, typ, flag=0):
    k = (x, z)
    if k not in out or prio < out[k][0]: out[k] = (prio, y, typ, flag)

def tangent(path, i):
    a, b = path[max(0, i - 4)], path[min(len(path) - 1, i + 4)]
    dx, dz = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dz) or 1
    return dx / L, dz / L

STAIR_BASE = {3: 16, 4: 20, 2: 24, 1: 24}              # surface type -> first stair code (asc E,W,S,N)
ASC = {(1, 0): 0, (-1, 0): 1, (0, 1): 2, (0, -1): 3}

def build(name, wpts, kind, keep_start=None):
    K = KIND[kind]
    wpts = list(wpts)
    if wpts[0] == wpts[-1]:                            # closed loop: start/end at the middle of the first segment so every corner is rounded
        m = ((wpts[0][0] + wpts[1][0]) / 2, (wpts[0][1] + wpts[1][1]) / 2); wpts = [m] + wpts[1:-1] + [wpts[0], m]
    pts, minR = fillet(wpts, K["R"]); path = cells(pts)
    if keep_start is not None:                        # drop cells inside the old city circle (old data is kept there)
        while len(path) > 1 and math.hypot(path[0][0] - CX, path[0][1] - CZ) <= CITY_R: path.pop(0)
        while len(path) > 1 and math.hypot(path[-1][0] - CX, path[-1][1] - CZ) <= CITY_R: path.pop()
    n = len(path)
    y, G, wet, total = profile(path, kind, y_start=64)
    steps = [(i, int(y[i + 1] - y[i])) for i in range(n - 1) if y[i + 1] != y[i]]
    gaps = [b[0] - a[0] for a, b in zip(steps, steps[1:])]
    tun = np.zeros(n, bool)
    if K["tunnel"]:
        tun = (G - y) >= 5
        for _ in range(2): tun = np.convolve(tun.astype(int), np.ones(3, int), "same") > 0
        tun &= ~wet
        i = 0
        while i < n:                                   # a tunnel shorter than 20 cells is silly: leave it as an open cutting
            if tun[i]:
                j = i
                while j < n and tun[j]: j += 1
                if j - i < 20: tun[i:j] = False
                i = j
            else: i += 1
    stats[name] = dict(kind=kind, cells=n, minR=None if minR is None else round(minR, 1), steps=len(steps), min_gap=min(gaps) if gaps else None,
                       tunnel=int(tun.sum()), bridge=int(wet.sum()), fill_max=int(max(0, (y - G)[~wet].max())) if (~wet).any() else 0,
                       cut_max=int(max(0, (G - y)[~wet & ~tun].max())) if (~wet & ~tun).any() else 0)
    surf = K["surf"]; half, sh = K["half"], K["shoulder"]; edge = half + sh
    stair_at = {}                                      # path index -> asc dir for a stair block (roads only)
    if kind != "rail":
        for i, dy in steps:
            if dy > 0: j, d = i + 1, (path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1])
            else: j, d = i, (path[i][0] - path[i + 1][0], path[i][1] - path[i + 1][1])
            stair_at[j] = ASC[d]
    for i, (x, z) in enumerate(path):
        tx, tz = tangent(path, i); nx, nz = -tz, tx; yc = int(y[i])
        maxd = edge + 3.0 * 8 + 2
        base = 0 if kind == "rail" else 100
        for side in (-1, 1):
            quiet = 0
            for d in np.arange(0.0 if side == 1 else 0.5, maxd, 0.5):
                dd = d * side; cx, cz = int(round(x + nx * dd)), int(round(z + nz * dd)); ad = d
                nat = ground(cx, cz)
                if tun[i]:
                    if ad <= 2.5: put(cx, cz, base + ad, yc, 9)
                    elif ad <= 3.5: put(cx, cz, base + ad, yc, 10)
                    if ad > 3.5: break
                    continue
                if wet[i] and ad <= half + (1 if kind != "rail" else 2):
                    put(cx, cz, base + ad, yc, 7 if ad <= half + (0 if kind != "rail" else 1.5) else 13); continue
                if wet[i] and ad > half + 2: break
                if ad <= half:
                    typ = surf
                    if kind == "highway":
                        if ad < 0.5: typ = 5
                        elif abs(ad - half) < 0.5: typ = 6
                    if i in stair_at and kind != "rail": typ = {"road": 16, "highway": 20, "lane": 24, "track": 24}[kind] + stair_at[i]
                    put(cx, cz, base + ad, yc, typ)
                elif ad <= edge:
                    t2 = 2 if kind not in ("track",) else 1
                    if kind == "rail": t2 = 8 if ad <= 2.5 else 0
                    put(cx, cz, base + ad, yc, t2)
                else:                                    # side slopes down/up to the natural ground
                    s = ad - edge
                    ys_ = yc - s / FILL_RATIO if yc > nat else yc + s / CUT_RATIO
                    ys_ = int(round(ys_))
                    if yc > nat and ys_ > nat: put(cx, cz, base + 200 + ad, ys_, 0); quiet = 0
                    elif yc <= nat and ys_ < nat: put(cx, cz, base + 200 + ad, ys_, 0); quiet = 0
                    else:
                        quiet += 1
                        if quiet >= 3: break
        if wet[i] and i % 9 == 0:
            for sx in (-(half + 0.5), half + 0.5):
                cx, cz = int(round(x + nx * sx)), int(round(z + nz * sx)); put(cx, cz, base - 1, yc, 14)
    if kind == "rail":                                   # rail blocks: shape from neighbours + ascending on steps
        def side_(a, b): return ((b[0] > a[0]) - (b[0] < a[0]), (b[1] > a[1]) - (b[1] < a[1]))
        Nn, Ss, Ee, Ww = (0, -1), (0, 1), (1, 0), (-1, 0)
        for i, c in enumerate(path):
            p = path[i - 1] if i > 0 else None; q = path[i + 1] if i + 1 < n else None
            s = set()
            if p: s.add(side_(c, p))
            if q: s.add(side_(c, q))
            if len(s) < 2 and (p or q): s = {side_(c, (q or p)), tuple(-v for v in side_(c, (q or p)))}
            sh_ = {frozenset([Nn, Ss]): 0, frozenset([Ee, Ww]): 1, frozenset([Ss, Ee]): 6, frozenset([Ss, Ww]): 7, frozenset([Nn, Ww]): 8, frozenset([Nn, Ee]): 9}.get(frozenset(s), 0)
            if sh_ in (0, 1):
                if q and y[i + 1] == y[i] + 1: sh_ = {Ee: 2, Ww: 3, Nn: 4, Ss: 5}.get(side_(c, q), sh_)
                elif p and y[i - 1] == y[i] + 1: sh_ = {Ee: 2, Ww: 3, Nn: 4, Ss: 5}.get(side_(c, p), sh_)
            cur = out.get(c); typ = cur[2] if cur and cur[2] in (7, 9) else 8
            out[c] = (-5, int(y[i]), typ, 1 + sh_)
    return path, y, G, wet, tun

if __name__ == "__main__":
    import json, shutil, os
    old = open("roads_old.bin" if os.path.exists("roads_old.bin") else "roads.bin", "rb").read()
    if not os.path.exists("roads_old.bin"): shutil.copy("roads.bin", "roads_old.bin")
    # routes
    prof = {}
    for name, pts in W.RAIL: prof[name] = build(name, pts, "rail", keep_start=True)
    for name, pts, cls in W.ROADS: prof[name] = build(name, pts, cls, keep_start=True)
    ents = {k: v for k, v in out.items() if math.hypot(k[0] - CX, k[1] - CZ) > CITY_R}
    for i in range(0, len(old), 7):                    # keep the old data inside the city circle
        x, z, y, t, f = struct.unpack("<hhBBB", old[i:i + 7])
        if math.hypot(x - CX, z - CZ) <= CITY_R: ents[(x, z)] = (0, y, t, f)
    blob = b"".join(struct.pack("<hhBBB", x, z, v[1], v[2], v[3]) for (x, z), v in sorted(ents.items()))
    open("roads2.bin", "wb").write(blob)
    print(f"columns {len(ents)} ({len(blob)} bytes)  (old: {len(old)//7})")
    for k, v in stats.items(): print(f"  {k:14s} {v}")
    json.dump({k: dict(path=v[0], y=[int(a) for a in v[1]], G=[int(a) for a in v[2]], wet=[bool(a) for a in v[3]], tun=[bool(a) for a in v[4]]) for k, v in prof.items()}, open("profiles2.json", "w"))
