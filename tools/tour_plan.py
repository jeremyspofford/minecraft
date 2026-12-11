#!/usr/bin/env python3
"""Grand Tour planner: stops (tour_stops.py) -> horizontal alignment (Hermite spline with prescribed headings at stations, curvature tuned) -> vertical profile
(lowest profile above terrain/structure clearance with grade <= GRADE, level station sections, rounded crests, optional hills) -> sampled path + checks.
No Minecraft access: everything comes from the offline obstacle model (tour_obst.py).   Needs numpy.
usage:  python3 tour_plan.py [png out.png]"""
import os, sys, math, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import tour_obst as O

HS = 21.0              # half length of a station straight (platform 31 long sits in the middle)
GRADE = float(os.environ.get("TOUR_GRADE", "0.12"))   # design grade (0.12 = 1:8.3; the first version used 0.17 = 1:5.9); hard limit 0.20.  tour2: lowered because the deck now follows the LOWER of the pitched and the level car (visible gap under the car ~ 5 x grade); env TOUR_GRADE for studies
GRADE_HARD = 0.20
RMIN, RTARGET = 12.0, 22.0
CLR = 8                # deck top above the highest block under the swath
NATM = 14              # extra clearance over natural land that came from the surveys (trees are not in the surveys)
STH = 16               # station platform above the local ground (length of the stairs)
HILL_MAX = 18          # highest crest above the ground-hugging profile
DIRV = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}
DS = 0.5               # horizontal sample step (blocks)

def load_obst():
    return O.Obst()

class Model:
    """cached derived layers of the obstacle model"""
    def __init__(self):
        self.o = O.Obst(); t = self.o.top.astype(np.int32); self.top = t
        n = 9; r = n // 2
        pad = np.pad(t, r, constant_values=-999)
        lm = np.full(t.shape, 10 ** 6, np.int32)
        for dx in range(n):
            for dz in range(n): lm = np.minimum(lm, pad[dx:dx + t.shape[0], dz:dz + t.shape[1]])
        self.lmin = lm                                                     # local ground proxy (erosion): structures/trees stick out of it
        own = self.o.own; names = self.o.owners
        code = {n_: i for i, n_ in enumerate(names)}
        self.is_nat = np.isin(own, [code["survey"]])
        self.natural = np.isin(own, [code["survey"], code["terrain"]])
        self.hard = np.isin(own, [code["zone:sky"], code["zone:maze"]])
        self.ship = own == code["zone:ship"]
        self.road = own == code["road"]
        self.tree = (own == code["tree"]) | (own == code["scan"])           # trees (trees.bin) and live-scanned vegetation / blocks above the known ground
        self.nogo = self.o.nogo > -999                                      # live-only features / signs / keep-out boxes: no ground-level tour part (the elevated deck may pass above)
        self.nonland = self.o.wet | self.o.paved                           # pack ponds / fountains and streets or plazas: not free ground
        self.gnd = self.o.ground.astype(np.int32)
    def ix(self, x, z): return int(round(x)) - O.X0, int(round(z)) - O.Z0
    def top_at(self, x, z):
        i, j = self.ix(x, z)
        if not (0 <= i < O.NX and 0 <= j < O.NZ): return 62
        v = int(self.top[i, j]); return 62 if v <= -999 else v
    def near_hard(self, x, z, r=3):
        i, j = self.ix(x, z)
        return bool(self.hard[max(0, i - r):i + r + 1, max(0, j - r):j + r + 1].any())
    def free(self, x, z):
        i, j = self.ix(x, z)
        if not (0 <= i < O.NX and 0 <= j < O.NZ): return False
        v = int(self.top[i, j])
        if v <= -999: return False
        if self.road[i, j] or self.hard[i, j] or self.ship[i, j] or self.tree[i, j]: return False
        if self.nogo[i, j]: return False
        if self.nonland[i, j]: return False                                # pond / fountain inside a structure piece, street or plaza paving (also where it ties with the terrain height)
        if self.natural[i, j]: return True                                 # bare terrain / sea bed: nothing built there
        x, z = i + O.X0, j + O.Z0
        if -288 <= x <= 271 and -224 <= z <= 223: return v <= int(self.gnd[i, j]) + 1       # designed area: exact natural height (pads are part of it)
        return v <= self.lmin[i, j] + 1                                    # islands / outside: local ground proxy

# ------------------------------------------------------------------------------------------------ entries
def entries():
    import importlib, tour_stops; importlib.reload(tour_stops)
    return [e for e in tour_stops.STOPS if e.get("enabled", True)]

def unit(v):
    n = math.hypot(*v); return (v[0] / n, v[1] / n) if n else (1.0, 0.0)

# ------------------------------------------------------------------------------------------------ station site search
TOWER_L = 11            # stair tower: 11 long (along the line) x 7 wide, beside the platform end
TOWER_W0, TOWER_W1 = 2, 10
def tower_cells(u, end, side, step=1):
    """tower footprint cells in station-local (l, w): `end` = +1 exit end / -1 entry end, side = +1 left / -1 right"""
    l0, l1 = (13, 17 + TOWER_L) if end > 0 else (-17 - TOWER_L, -13)
    return [(l, side * w) for l in range(l0, l1 + 1, step) for w in range(TOWER_W0, TOWER_W1 + 1, step)]

def site_eval(M, cx, cz, u, end, side, taken=()):
    px, pz = -u[1], u[0]
    cells = tower_cells(u, end, side, 1)
    ok = tot = 0; gl = []
    for (l, w) in cells:
        x, z = cx + u[0] * l + px * w, cz + u[1] * l + pz * w
        fr = M.free(x, z) and (int(round(x)), int(round(z))) not in taken
        tot += 1; ok += 1 if fr else 0
        i, j = M.ix(x, z)
        if fr and M.top[i, j] > 62: gl.append(int(M.top[i, j]))
    # platform / straight: no keep-out zone, and not too much structure directly under the platform
    bad = 0
    for l in range(-26, 27, 3):
        for w in range(-6, 7, 3):
            x, z = cx + u[0] * l + px * w, cz + u[1] * l + pz * w
            i, j = M.ix(x, z)
            if 0 <= i < O.NX and 0 <= j < O.NZ and (M.hard[i, j] or M.ship[i, j]): bad += 1
    return ok / tot, (max(gl) - min(gl)) if gl else 99, (min(gl) if gl else 63), bad, len(gl) / tot

def find_site(M, st, radius=14, taken=()):
    u = DIRV[st["facing"]]; best = None; radius = st.get("r", radius)
    if st.get("lock"): radius = 0
    cands = sorted(((dx, dz) for dx in range(-radius, radius + 1, 2) for dz in range(-radius, radius + 1, 2)), key=lambda d: d[0] * d[0] + d[1] * d[1])
    if st.get("along") is not None:                                         # slide only along the track direction (keeps a chain of stops on one straight guideway)
        a = int(st["along"]); cands = sorted(((u[0] * t, u[1] * t) for t in range(-a, a + 1)), key=lambda d: d[0] * d[0] + d[1] * d[1])
    for (dx, dz) in cands:
        cx, cz = st["x"] + dx, st["z"] + dz
        for end in (1, -1):
            for side in (1, -1):
                f, slope, g, bad, land = site_eval(M, cx, cz, u, end, side, taken)
                score = f - 0.03 * max(0, slope - 3) - 0.02 * bad - 0.003 * (dx * dx + dz * dz) ** 0.5 + 0.3 * land
                cand = dict(x=cx, z=cz, end=end, side=side, free=f, slope=slope, ground=g, land=land, bad=bad, moved=(dx, dz))
                if f >= 0.995 and slope <= 4 and bad == 0 and land >= 0.97: return cand
                if best is None or score > best[0]: best = (score, cand)
    return best[1]

# ------------------------------------------------------------------------------------------------ horizontal alignment
def hermite(p0, p1, m0, m1, n=400):
    t = np.linspace(0, 1, n)[:, None]
    h00 = 2 * t ** 3 - 3 * t ** 2 + 1; h10 = t ** 3 - 2 * t ** 2 + t; h01 = -2 * t ** 3 + 3 * t ** 2; h11 = t ** 3 - t ** 2
    p0, p1, m0, m1 = (np.asarray(a, float) for a in (p0, p1, m0, m1))
    pos = h00 * p0 + h10 * m0 + h01 * p1 + h11 * m1
    d1 = (6 * t ** 2 - 6 * t) * p0 + (3 * t ** 2 - 4 * t + 1) * m0 + (-6 * t ** 2 + 6 * t) * p1 + (3 * t ** 2 - 2 * t) * m1
    d2 = (12 * t - 6) * p0 + (6 * t - 4) * m0 + (-12 * t + 6) * p1 + (6 * t - 2) * m1
    cr = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]; sp = np.hypot(d1[:, 0], d1[:, 1])
    kappa = np.abs(cr) / np.maximum(sp ** 3, 1e-9)
    return pos, kappa

def build_alignment(ents, sites):
    """control points with tangent headings -> list of segments; returns dense polyline (N,2), index of each entry's centre, per-segment info"""
    ctrl = []                                                               # dict(p, t(unit or None), entry index, role)
    for k, e in enumerate(ents):
        if e["kind"] == "stop":
            s = sites[k]; u = DIRV[e["facing"]]
            ctrl.append(dict(p=(s["x"] - u[0] * HS, s["z"] - u[1] * HS), t=u, k=k, role="E"))
            ctrl.append(dict(p=(s["x"], s["z"]), t=u, k=k, role="S"))
            ctrl.append(dict(p=(s["x"] + u[0] * HS, s["z"] + u[1] * HS), t=u, k=k, role="X"))
        else:
            ctrl.append(dict(p=(e["x"], e["z"]), t=DIRV[e["facing"]] if e.get("facing") else None, k=k, role="V"))
    n = len(ctrl)
    for i, c in enumerate(ctrl):                                            # headings at free via points: bisector
        if c["t"] is None:
            a = unit((ctrl[i][ "p"][0] - ctrl[i - 1]["p"][0], c["p"][1] - ctrl[i - 1]["p"][1])) if i > 0 else None
            b = unit((ctrl[i + 1]["p"][0] - c["p"][0], ctrl[i + 1]["p"][1] - c["p"][1])) if i < n - 1 else None
            c["t"] = unit((a[0] + b[0], a[1] + b[1])) if a and b else (a or b)
    pts, kap, seginfo, cidx = [], [], [], []
    for i in range(n - 1):
        c0, c1 = ctrl[i], ctrl[i + 1]; chord = math.dist(c0["p"], c1["p"])
        straight = c0["k"] == c1["k"] and c0["role"] != "V"
        best = None
        for a in ((1.0,) if straight else (0.55, 0.7, 0.85, 1.0, 1.15, 1.3, 1.5, 1.75, 2.0, 2.4)):
            pos, kappa = hermite(c0["p"], c1["p"], np.asarray(c0["t"]) * chord * a, np.asarray(c1["t"]) * chord * a)
            r = 1.0 / max(kappa.max(), 1e-6)
            score = min(r, RTARGET * 2) - 0.6 * abs(a - 1.0)
            if best is None or score > best[0]: best = (score, a, pos, kappa, r)
        _, a, pos, kappa, r = best
        seginfo.append(dict(i=i, a=a, rmin=r, chord=chord, a_role=c0["role"] + c1["role"], k0=c0["k"], k1=c1["k"]))
        pts.append(pos if i == 0 else pos[1:]); kap.append(kappa if i == 0 else kappa[1:])
        cidx.append(len(np.concatenate(pts)) - 1)
    P = np.concatenate(pts); K = np.concatenate(kap)
    # arc length and uniform resampling
    d = np.hypot(np.diff(P[:, 0]), np.diff(P[:, 1])); s = np.concatenate([[0], np.cumsum(d)])
    su = np.arange(0, s[-1], DS)
    Pu = np.stack([np.interp(su, s, P[:, 0]), np.interp(su, s, P[:, 1])], 1)
    Ku = np.interp(su, s, K)
    # arc length (resampled) of each control point
    cs = [0.0] + [float(s[ci]) for ci in cidx]
    return Pu, Ku, su, ctrl, cs, seginfo

# ------------------------------------------------------------------------------------------------ vertical profile
def cone_lo(lo, g, ds):
    f = lo.copy(); b = lo.copy()
    for i in range(1, len(lo)): f[i] = max(lo[i], f[i - 1] - g * ds)
    for i in range(len(lo) - 2, -1, -1): b[i] = max(lo[i], b[i + 1] - g * ds)
    return np.maximum(f, b)

def smooth(y, w):
    k = np.ones(2 * w + 1) / (2 * w + 1); yp = np.pad(y, w, mode="edge"); return np.convolve(yp, k, "valid")

def profile(M, P, su, flats, ds=1.0, hills_on=True, log=None):
    """P at DS spacing; returns y (deck top, float) at ds=1 spacing aligned with su[::2] plus clearance info.  flats = [(s_a, s_b, min_y)]"""
    step = int(round(ds / DS)); Pq = P[::step]; n = len(Pq); sq = su[::step]
    offs = [(dx, dz) for dx in range(-4, 5) for dz in range(-4, 5) if dx * dx + dz * dz <= 12.5]
    offw = [(dx, dz) for dx in range(-9, 10) for dz in range(-9, 10) if dx * dx + dz * dz <= 72]
    insta = np.zeros(n, bool)
    for (sa_, sb_, ym_) in flats: insta[max(0, int(sa_ / ds) - 2):min(n, int(sb_ / ds) + 3)] = True
    ymin = np.zeros(n); hardflag = np.zeros(n, bool); shipflag = np.zeros(n, bool)
    for i, (x, z) in enumerate(Pq):
        xi, zi = int(round(x)) - O.X0, int(round(z)) - O.Z0; m = -999
        for dx, dz in (offw if insta[i] else offs):
            a, b = xi + dx, zi + dz
            if 0 <= a < O.NX and 0 <= b < O.NZ:
                v = int(M.top[a, b])
                if v <= -999: continue
                if M.is_nat[a, b]: v += NATM
                if M.hard[a, b]:                                              # keep-out zones are avoided by routing, not climbed
                    if not insta[i] or dx * dx + dz * dz <= 42: hardflag[i] = True
                    continue
                if M.ship[a, b]: shipflag[i] = True
                m = max(m, v)
        ymin[i] = max(m, 62) + CLR
    lo = ymin.copy(); sec = []
    for (sa, sb, ym) in flats:
        a, b = int(round(sa / ds)), int(round(sb / ds)); a = max(a, 0); b = min(b, n - 1); sec.append([a, b, ym])
    for it in range(30):                                                    # flats: all cells of a station straight at one (integer) height >= every constraint inside
        for a, b, ym in sec: lo[a:b + 1] = math.ceil(max(ym, lo[a:b + 1].max(), ymin[a:b + 1].max()) - 1e-9)
        y = cone_lo(lo, GRADE, ds); ch = False
        for a, b, ym in sec:
            v = y[a:b + 1].max()
            if v > lo[a:b + 1].max() + 1e-9: lo[a:b + 1] = math.ceil(v - 1e-9); ch = True
        if not ch: break
    base = cone_lo(lo, GRADE, ds)
    # airtime hills: between two stations raise a crest as high as the grade allows from both neighbouring station decks (peak = min(deck_a + g*d_a, deck_b + g*d_b, base + HILL_MAX)),
    # the grade cone then draws the lift hill and the drop; only added where there is room (free run >= 90 blocks outside the station margins)
    lo2 = lo.copy(); hills = []
    if hills_on:
        keep = np.zeros(n, bool)
        for a_, b_, ym in sec: keep[max(0, a_ - 10):min(n, b_ + 11)] = True
        i = 0; runs = []
        while i < n:
            if keep[i]: i += 1; continue
            j = i
            while j < n and not keep[j]: j += 1
            if i > 0 and j < n and j - i >= 90: runs.append((i, j))
            i = j
        for (i0, i1) in runs:
            L = i1 - i0; nh = 1 + (L > 280) + (L > 460)
            for h in range(nh):
                c = int(i0 + (h + 0.5) * L / nh)
                ya, yb = base[i0 - 1], base[min(n - 1, i1)]
                peak = min(ya + GRADE * (c - i0 + 1), yb + GRADE * (i1 - c), base[c] + HILL_MAX) - 0.6
                if peak - base[c] >= 4: lo2[c - 2:c + 3] = np.maximum(lo2[c - 2:c + 3], peak); hills.append((c, round(float(peak), 1), round(float(base[c]), 1)))
        base = cone_lo(lo2, GRADE, ds)
    # rounded crests / valleys: smooth, then lift back above the (hard) minimum and re-limit the grade; stations stay level
    y = base.copy()
    for it in range(8):
        ys = smooth(y, 8)
        for a_, b_, ym in sec: ys[a_:b_ + 1] = y[a_:b_ + 1]                  # keep flats
        y = cone_lo(np.maximum(ys, lo), GRADE, ds)
        for a_, b_, ym in sec: y[a_:b_ + 1] = y[a_:b_ + 1].max()
    y = cone_lo(np.maximum(y, lo), GRADE, ds)
    for a_, b_, ym in sec: lo[a_:b_ + 1] = math.ceil(y[a_:b_ + 1].max() - 1e-9)
    y = cone_lo(np.maximum(y, lo), GRADE, ds)
    for a, b, ym in sec: y[a:b + 1] = lo[a:b + 1]                          # exact integer station decks (hills never reach them)
    profile.hills = hills
    return y, ymin, hardflag, shipflag, sec

# ------------------------------------------------------------------------------------------------ main plan
def plan(verbose=True):
    M = Model(); ents = entries(); sites = {}; taken = set()          # taken: tower footprints of the stations planned so far (a later station must not build into them)
    for k, e in enumerate(ents):
        if e["kind"] == "stop":
            sites[k] = find_site(M, e, taken=taken)
            su_ = DIRV[e["facing"]]
            for (l, w) in tower_cells(su_, sites[k]["end"], sites[k]["side"]): taken.add((int(round(sites[k]["x"] + su_[0] * l - su_[1] * w)), int(round(sites[k]["z"] + su_[1] * l + su_[0] * w))))
            if verbose: print("site %-18s want (%d,%d) -> (%d,%d) tower free %.2f land %.2f slope %d ground %d end %s side %s bad %d" % (e["name"], e["x"], e["z"], sites[k]["x"], sites[k]["z"], sites[k]["free"], sites[k]["land"], sites[k]["slope"], sites[k]["ground"], "exit" if sites[k]["end"] > 0 else "entry", "L" if sites[k]["side"] == 1 else "R", sites[k]["bad"]))
    P, K, su, ctrl, cs, seginfo = build_alignment(ents, sites)
    # flats: station straights
    flats = []; st_list = []
    for ci, c in enumerate(ctrl):
        if c["role"] == "S":
            k = c["k"]; e = ents[k]; s0 = cs[ci]
            ground = sites[k]["ground"]
            ymn = max(ground + STH, e["y"] or 0)
            flats.append((s0 - HS, s0 + HS, ymn)); st_list.append(dict(k=k, name=e["name"], s=s0, site=sites[k], ent=e))
    y, ymin, hardflag, shipflag, sec = profile(M, P, su, flats)
    return dict(M=M, ents=ents, sites=sites, P=P, K=K, su=su, ctrl=ctrl, cs=cs, seginfo=seginfo, y=y, ymin=ymin, hard=hardflag, ship=shipflag, sec=sec, stations=st_list)

def report(R):
    P, K, su, y, ymin = R["P"], R["K"], R["su"], R["y"], R["ymin"]
    L = su[-1]; print("line length %.0f blocks, %d stops" % (L, len(R["stations"])))
    rad = 1.0 / np.maximum(K, 1e-6)
    bad = np.where(rad < RMIN)[0]
    print("min radius %.1f (target %.0f) ; samples below %.0f: %d" % (rad.min(), RTARGET, RMIN, len(bad)))
    for si in R["seginfo"]:
        if si["rmin"] < RTARGET and si["a_role"] not in ("ES", "SX"):
            c0, c1 = R["ctrl"][si["i"]], R["ctrl"][si["i"] + 1]; nm = lambda c: (R["ents"][c["k"]].get("name") or "via") + "." + c["role"]
            print("   segment %d %s(%d,%d)->%s(%d,%d) radius %.1f chord %.0f a=%.2f" % (si["i"], nm(c0), c0["p"][0], c0["p"][1], nm(c1), c1["p"][0], c1["p"][1], si["rmin"], si["chord"], si["a"]))
    gr = np.abs(np.diff(y)); print("max grade %.3f (1:%.1f) ; y %.0f..%.0f ; height over ground mean %.0f" % (gr.max(), 1 / max(gr.max(), 1e-6), y.min(), y.max(), float((y - ymin).mean() + CLR)))
    if R["hard"].any(): idx = np.where(R["hard"])[0]; print("ERROR: path passes a keep-out zone (sky pillar / maze) at s=%s" % idx[:5])
    if R["ship"].any(): idx = np.where(R["ship"])[0]; print("ship lane under the track at s=%d..%d; min y there %.0f (needs >= 112)" % (idx[0], idx[-1], y[idx].min()))
    # self clearance: two parts of the line (more than 120 blocks apart along the line) must not come close horizontally unless one passes well above the other
    Pq = P[::8]; sq = su[::8]; yq = np.interp(sq, su[::2], y[: len(su[::2])]); close = []
    for i in range(len(Pq)):
        d = np.hypot(Pq[:, 0] - Pq[i, 0], Pq[:, 1] - Pq[i, 1]); m = (np.abs(sq - sq[i]) > 120) & (d < 20)
        for j in np.where(m)[0]:
            if j > i: close.append((round(float(sq[i])), round(float(sq[j])), round(float(d[j]), 1), round(float(abs(yq[i] - yq[j])), 1)))
    print("self-clearance: %d sample pairs closer than 20 blocks horizontally (s_a, s_b, dist, dy): %s" % (len(close), close[:8]))
    for s_ in R["stations"]: print("  %-18s s=%6.0f  deck y=%.0f" % (s_["name"], s_["s"], y[int(round(s_["s"]))]))

def png(R, out):
    from PIL import Image, ImageDraw
    o = R["M"].o; t = o.top.astype(float); s = 2
    img = Image.new("RGB", (O.NX // s, O.NZ // s)); px = img.load()
    for j in range(0, O.NZ - s, s):
        for i in range(0, O.NX - s, s):
            v = t[i:i + s, j:j + s].max()
            if v <= -999: c = (20, 20, 30)
            elif v < 62: c = (30, 70, 140)
            elif v <= 62: c = (50, 110, 190)
            else: h = min(1.0, (v - 62) / 90.0); c = (int(90 + 150 * h), int(140 + 90 * h * (1 - h * 0.5)), int(80 + 140 * h))
            px[i // s, j // s] = c
    d = ImageDraw.Draw(img); P = R["P"]; y = R["y"]
    T = lambda x, z: ((x - O.X0) / s, (z - O.Z0) / s)
    for i in range(0, len(P) - 4, 4):
        h = y[min(len(y) - 1, i // 2)]; c = (255, int(max(0, min(255, (h - 60) * 3))), 0)
        d.line([T(*P[i]), T(*P[i + 4])], fill=c, width=2)
    for st in R["stations"]:
        i = int(round(st["s"] / DS)); x, z = T(*P[i]); d.ellipse([x - 4, z - 4, x + 4, z + 4], outline=(255, 255, 255)); d.text((x + 5, z - 5), st["name"], fill=(255, 255, 255))
    img.save(out); print("png", out)

if __name__ == "__main__":
    R = plan(); report(R)
    if len(sys.argv) > 2 and sys.argv[1] == "png": png(R, sys.argv[2])
