#!/usr/bin/env python3
"""GRAND TOUR builder.  usage (one command rebuilds everything from tour_stops.py):
    PYTHONPATH=tools/pylibs python3 tools/tour_build.py all [outdir=/var/tmp/tour_pack]
  steps: obstacle model (tour_obst.py, cached) -> plan (tour_plan.py) -> structures (track, trestle pylons, stations with stair towers, name boards, lights) as Scene pieces tour_<i>_<j>
         -> tools/tour_service.json (read by trains_data.py) -> tools/tour_signs.txt -> <outdir>/CLEARANCE.txt, TABLE.txt, tour_plan.json, place_cmds.txt, teleports -> walk BFS of every station
  `all` = obst (if the cache is missing) + plan + build + checks.   `check` = only the plan numbers.   Needs numpy."""
import os, sys, math, json, re, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import tour_plan as TP, tour_obst as O, scene as S
from bldg import stair

DIRV = TP.DIRV
LETTER = {(0, -1): "N", (0, 1): "S", (1, 0): "E", (-1, 0): "W"}
def slab(mat, top=False): return f'{mat}_slab ["minecraft:vertical_half"="{"top" if top else "bottom"}"]'
BED, BEDS = "polished_blackstone", slab("polished_blackstone")
RIM, RIMS = "quartz_block", slab("quartz")
BEAM, PYL = "light_gray_concrete", "light_gray_concrete"
PLAT, YEL = "smooth_stone", "yellow_concrete"
LAMP = "sea_lantern"
TSTEP = "stone_brick_stairs"; TFLOOR = "stone_bricks"
CAR_L, CAR_W = 5.2, 1.7
DECK_BOTH = os.environ.get("TOUR_DECK", "both") != "pitched"                                         # tour2: the deck is the lower envelope of the pitched car AND the level car (robust whether or not the client shows the tilt)
CAR_LEN, CAR_WID, CAR_H, CAR_PITCH = 10.0, 3.0, 3.3, 11.0   # train car box (collision box 3.0 x 3.3, model 10 long), car spacing (length + gap) of the service

FONT = {"A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110", "E": "111100110100111", "F": "111100110100100", "G": "011100101101011",
        "H": "101101111101101", "I": "111010010010111", "J": "001001001101010", "K": "101101110101101", "L": "100100100100111", "M": "101111111101101", "N": "111101101101101",
        "O": "010101101101010", "P": "110101110100100", "Q": "010101101110011", "R": "110101110101101", "S": "011100010001110", "T": "111010010010010", "U": "101101101101111",
        "V": "101101101101010", "W": "101101111111101", "X": "101101010101101", "Y": "101101010010010", "Z": "111001010100111", "0": "111101101101111", "1": "010110010010111",
        "2": "110001010100111", "3": "110001010001110", "4": "101101111001001", "5": "111100110001110", "6": "011100111101111", "7": "111001010010010", "8": "111101111101111",
        "9": "111101111001110", "-": "000000111000000", ".": "000000000000010"}
def text_width(t): return sum(2 if c == " " else 3 for c in t) + (len(t) - 1)
def text_cols(t):
    """list of columns (3 wide per letter, 1 gap): each a 5-tuple of 0/1 from top to bottom"""
    cols = []
    for ci, c in enumerate(t):
        if c == " ": cols += [(0,) * 5] * 2
        else:
            g = FONT.get(c, "000000000000000")
            for x in range(3): cols.append(tuple(int(g[r * 3 + x]) for r in range(5)))
        if ci != len(t) - 1: cols.append((0,) * 5)
    return cols

class Tour:
    def __init__(self, R, outdir):
        self.R = R; self.M = R["M"]; self.out = outdir
        self.sc = S.Scene(-210, -230, 430, 540, 20, 138); self.cat = {}; self.warn = []           # (tour2: z up to 540; the old box ended at z480 and silently dropped the deck cells z481..487 of the Verdant approach); self.cat = {}
        self.P = R["P"] + 0.5                                   # block-cell centres
        self.su = R["su"]; n = len(self.P)
        self.Y = np.interp(self.su, self.su[::2], R["y"][: len(self.su[::2])])
        self.stations = R["stations"]; self.warn = []; self.reserved = set()
    # ------------------------------------------------------------------ helpers
    def put(self, x, y, z, b, cat):
        if not (self.sc.x1 <= x <= self.sc.x2 and self.sc.z1 <= z <= self.sc.z2 and self.sc.y0 <= y <= self.sc.y1): self.warn.append("block outside the scene box dropped: %s" % ((x, y, z),)); return
        self.sc.set(int(x), int(y), int(z), b); self.cat[(int(x), int(y), int(z))] = cat
    def fillc(self, x1, y1, z1, x2, y2, z2, b, cat):
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for z in range(min(z1, z2), max(z1, z2) + 1):
                for y in range(min(y1, y2), max(y1, y2) + 1): self.put(x, y, z, b, cat)
    def ground_min(self, x, z, r=1):
        return min(self.M.top_at(x + dx, z + dz) for dx in range(-r, r + 1) for dz in range(-r, r + 1))
    # ------------------------------------------------------------------ station geometry in local integer cells
    def prep_stations(self):
        for st in self.stations:
            ent, site = st["ent"], st["site"]; u = DIRV[ent["facing"]]; p = (-u[1], u[0])
            cx, cz = site["x"], site["z"]; i = int(round(st["s"] / TP.DS))
            T = int(math.ceil(self.Y[max(0, i - 40):i + 41].max() - 1e-6)); st["T"] = T
            st.update(u=u, p=p, cx=cx, cz=cz)
    def cell(self, st, l, w): return st["cx"] + st["u"][0] * l + st["p"][0] * w, st["cz"] + st["u"][1] * l + st["p"][1] * w

    # ------------------------------------------------------------------ the guideway
    def track(self):
        P, Y, su = self.P, self.Y, self.su; n = len(P)
        def pos(s):
            i = s / TP.DS; i0 = int(math.floor(i)); i0 = max(0, min(n - 2, i0)); f = i - i0
            return P[i0] * (1 - f) + P[i0 + 1] * f, Y[i0] * (1 - f) + Y[i0 + 1] * f
        bed = {}; owner = {}
        us = np.arange(-CAR_L - 0.3, CAR_L + 0.31, 0.25); vs = np.arange(-CAR_W - 0.3, CAR_W + 0.31, 0.25)     # the car box swept over every pose (both ends, both sides) with a margin
        UU, VV = np.meshgrid(us, vs, indexing="ij"); UU = UU.ravel(); VV = VV.ravel()
        KX, KZ, KB, KS = [], [], [], []
        for s in np.arange(1.0, su[-1] - 1.0, 0.5):
            (pa, ya), (pb, yb), (pp, yp) = pos(max(0, s - 3)), pos(min(su[-1] - 0.6, s + 3)), pos(s)
            d = np.array([pb[0] - pa[0], pb[1] - pa[1]]); h = np.hypot(*d)
            if h < 1e-6: continue
            f2 = d / h; slope = (yb - ya) / h; l2 = np.array([-f2[1], f2[0]])
            x = pp[0] + f2[0] * UU + l2[0] * VV; z = pp[1] + f2[1] * UU + l2[1] * VV
            bot = yp + 0.1 + (np.minimum(0.0, slope * UU) if DECK_BOTH else slope * UU)      # DECK_BOTH: lower of the PITCHED car's floor (tilts with the slope) and the LEVEL car's floor (no tilt in the client)
            KX.append(np.floor(x).astype(np.int32)); KZ.append(np.floor(z).astype(np.int32)); KB.append(bot); KS.append(np.full(len(bot), s))
        KX = np.concatenate(KX).astype(np.int64); KZ = np.concatenate(KZ).astype(np.int64); KB = np.concatenate(KB); KS = np.concatenate(KS)
        key = (KX + 100000) * 1000000 + (KZ + 100000); order = np.lexsort((KB, key)); key, KB, KS, KX, KZ = key[order], KB[order], KS[order], KX[order], KZ[order]
        first = np.concatenate([[True], key[1:] != key[:-1]])                        # lowest bottom per column (sorted by key, then bottom)
        for kx, kz, b, sv in zip(KX[first].tolist(), KZ[first].tolist(), KB[first].tolist(), KS[first].tolist()): bed[(kx, kz)] = b; owner[(kx, kz)] = sv
        self.bed = {k: math.floor((v - 0.05) * 2) / 2 for k, v in bed.items()}; self.bed_s = owner
        # rim: cells within 2.7 of the path that are not bed
        rim = {}
        offs = [(dx, dz) for dx in range(-3, 4) for dz in range(-3, 4) if dx * dx + dz * dz <= 7.3]
        for i in range(0, n, 2):
            cx0, cz0 = int(math.floor(P[i][0])), int(math.floor(P[i][1]))
            for dx, dz in offs:
                k = (cx0 + dx, cz0 + dz)
                if k not in self.bed and k not in rim: rim[k] = i
        self.rim = {}
        for k, i in rim.items():
            best = None
            for dx in range(-2, 3):
                for dz in range(-2, 3):
                    t = self.bed.get((k[0] + dx, k[1] + dz))
                    if t is not None and (best is None or t < best): best = t
            if best is not None and any(((k[0] + dx, k[1] + dz) in self.bed) for dx in (-1, 0, 1) for dz in (-1, 0, 1)): self.rim[k] = best; self.bed_s[k] = i * TP.DS
        # pylons along the path
        self.pylons = []
        spacing = 13; last = -99; i = 8
        idx = len(P) - 1
        sta = [(st["s"] - 28, st["s"] + 28) for st in self.stations]
        s_cur = 6.0
        while s_cur < su[-1] - 4:
            if any(a <= s_cur <= b for a, b in sta): s_cur += 4; continue                       # stations carry their own bents
            best = None
            for ds in sorted(range(-8, 9), key=abs):
                s_try = s_cur + ds
                if s_try < 2 or s_try > su[-1] - 2 or any(a <= s_try <= b for a, b in sta): continue
                pp, yy = pos(s_try)
                pa_, pb_ = pos(s_try - 2)[0], pos(s_try + 2)[0]; dxz = (pb_[0] - pa_[0], pb_[1] - pa_[1]); hh = math.hypot(*dxz) or 1
                lat = (-dxz[1] / hh, dxz[0] / hh)
                sup = self.find_support(pp[0], pp[1], lat, 11)
                if sup is not None: best = (s_try, int(math.floor(pp[0])), int(math.floor(pp[1])), sup); break
            if best is None:
                self.warn.append("no free pylon cell near s=%.0f (%.0f,%.0f)" % (s_cur, *pos(s_cur)[0])); s_cur += spacing; continue
            self.pylons.append(best); s_cur = best[0] + spacing
        self.pylon_s = [p[0] for p in self.pylons]
        # deck + beam layout (computed first; PLACED AFTER the pylons so that a pylon cell never replaces a deck slab / the car's floor level)
        mat_cache = {}; self.bed_dy = {}; layout = []
        import bisect
        ps_sorted = sorted(self.pylon_s + [0, su[-1]])
        for key, T in list(self.bed.items()) + [(k, t) for k, t in self.rim.items()]:
            is_rim = key in self.rim and key not in self.bed
            Tn = T; x, z = key
            if abs(Tn - round(Tn)) < 1e-6: dy = int(round(Tn)) - 1; blk = RIM if is_rim else BED
            else: dy = int(math.floor(Tn)); blk = RIMS if is_rim else BEDS
            sd = self.bed_s.get(key, 0.0)
            j = bisect.bisect(ps_sorted, sd); span = ps_sorted[min(j, len(ps_sorted) - 1)] - ps_sorted[max(j - 1, 0)]
            thick = 1 + (span > 20) + (span > 32)
            self.bed_dy[key] = (dy, thick); layout.append((x, z, dy, blk, thick, is_rim))
        # pylons
        for (s_, x, z, sup) in self.pylons:
            pp, yy = pos(s_); d = np.array([pos(s_ + 2)[0][0] - pos(s_ - 2)[0][0], pos(s_ + 2)[0][1] - pos(s_ - 2)[0][1]])
            dy, thick = self.bed_dy.get((x, z), (int(yy) - 1, 1)); ytop = dy - thick; along_x = abs(d[0]) > abs(d[1])
            kind, legs = sup
            for (lx, lz) in legs: self.fillc(lx - 1, max(22, self.ground_min(lx, lz, 1) - 2), lz - 1, lx + 1, ytop - 1, lz + 1, PYL, "pylon")
            if kind == "c": self.pylon_cap(x, z, ytop, along_x)
            else:
                pts = [(x - 3 * (0 if along_x else 1) * 0, z)]
                allx = [lx for lx, lz in legs] + [x]; allz = [lz for lx, lz in legs] + [z]
                if along_x: self.cap_line([(x, min(allz) - 3), (x, max(allz) + 3)], ytop, True)
                else: self.cap_line([(min(allx) - 3, z), (max(allx) + 3, z)], ytop, False)
        for (x, z, dy, blk, thick, is_rim) in layout:
            self.put(x, dy, z, blk, "deck")
            for t in range(1, thick + 1):
                self.put(x, dy - t, z, LAMP if (is_rim and t == 1 and (x * 3 + z * 5) % 11 == 0) else BEAM, "beam")
    def free3(self, x, z): return (not self.M.near_hard(x, z, 4)) and all(self.M.free(x + dx, z + dz) and (x + dx, z + dz) not in self.reserved for dx in (-1, 0, 1) for dz in (-1, 0, 1))
    def find_support(self, cx, cz, lat, amax=10):
        """supports for a point of the guideway: ('c', [(x,z)]) centre column, ('p', [(xa,za),(xb,zb)]) two legs astride (portal), ('s', [(x,z)]) one offset leg with a long cap beam; None if nothing is free"""
        x, z = int(round(cx)), int(round(cz))
        if self.free3(x, z): return ("c", [(x, z)])
        for a in range(4, amax + 1):
            pa = (int(round(cx + lat[0] * a)), int(round(cz + lat[1] * a))); pb = (int(round(cx - lat[0] * a)), int(round(cz - lat[1] * a)))
            if self.free3(*pa) and self.free3(*pb): return ("p", [pa, pb])
        for a in range(3, amax + 1):
            for sg in (1, -1):
                pa = (int(round(cx + sg * lat[0] * a)), int(round(cz + sg * lat[1] * a)))
                if self.free3(*pa): return ("s", [pa])
        return None
    def cap_line(self, pts_xz, y, thick_dir_is_x, cat="pylon"):
        (xa, za), (xb, zb) = pts_xz[0], pts_xz[-1]; n_ = max(abs(xa - xb), abs(za - zb))
        for t in range(n_ + 1):
            cx_ = int(round(xa + (xb - xa) * t / max(n_, 1))); cz_ = int(round(za + (zb - za) * t / max(n_, 1)))
            for d in (-1, 0, 1):
                self.put(cx_ + (d if thick_dir_is_x else 0), y, cz_ + (0 if thick_dir_is_x else d), BEAM, cat)
    def pylon_cap(self, x, z, ytop, along_x):
        if along_x: self.fillc(x - 1, ytop, z - 3, x + 1, ytop, z + 3, BEAM, "pylon")
        else: self.fillc(x - 3, ytop, z - 1, x + 3, ytop, z + 1, BEAM, "pylon")

    # ------------------------------------------------------------------ stations
    def station(self, st):
        sc = self.sc; T = st["T"]; u = st["u"]; p = st["p"]; side = st["site"]["side"]; end = st["site"]["end"]
        c = lambda l, w: self.cell(st, l, w)
        def put(l, w, y, b, cat="station"):
            x, z = c(l, w); self.put(x, y, z, b, cat)
        # reserve the stair tower footprint so that no bent / pylon is placed inside it
        _tu = (end * u[0], end * u[1])
        for l in range(13, 30):
            for w in range(1, 12):
                self.reserved.add((st["cx"] + _tu[0] * l + p[0] * side * w, st["cz"] + _tu[1] * l + p[1] * side * w))
        # platform floor + beam + bents
        for l in range(-16, 17):
            for w in range(-6, 7):
                if abs(w) <= 1: continue                                          # the guideway itself is generated by track()
                if abs(l) <= 15 or abs(w) <= 3:
                    put(l, w, T - 1, YEL if abs(w) == 2 and abs(l) <= 15 else PLAT)
                    put(l, w, T - 2, BEAM)
        def column(x, z, ytop): self.fillc(x - 1, max(22, self.ground_min(x, z, 1) - 2), z - 1, x + 1, ytop, z + 1, PYL, "pylon")
        for l0 in (-10, 0, 10):                                                   # bents under the platform: legs astride / centre column / one offset leg, each with a cap beam across the platform
            done = False
            for dl in (0, 2, -2, 4, -4, 6, -6, 8, -8, 10, -10):
                l = l0 + dl
                if abs(l) > 18: continue
                cxl, czl = c(l, 0); sup = self.find_support(cxl, czl, st["p"], 10)
                if sup is None: continue
                for (xx, zz) in sup[1]: column(xx, zz, T - 3)
                st.setdefault("bents", []).append(l)
                for w in range(-6 if sup[0] != "s" else -6, 7):
                    for ll in (l - 1, l, l + 1): put(ll, w, T - 3, BEAM, "pylon")
                if sup[0] in ("p", "s"):                                              # cap out to the legs
                    for (xx, zz) in sup[1]:
                        dw = (xx - cxl) * st["p"][0] + (zz - czl) * st["p"][1]
                        for w in range(min(0, int(dw)), max(0, int(dw)) + 1):
                            for ll in (l - 1, l, l + 1): put(ll, w, T - 3, BEAM, "pylon")
                done = True; break
            if not done: self.warn.append("station %s: no free cell for the platform bent near l=%d" % (st["ent"]["name"], l0))
        for l in (-12, -4, 4, 12):                                                # floor lights
            for w in (-4, 4): put(l, w, T - 1, LAMP)
        # canopy
        L2 = max(16, (text_width(st["ent"]["short"]) + 2) // 2 + 1)
        for l in range(-L2, L2 + 1):
            for w in range(-6, 7):
                lamp = (l % 8 == 4 and w in (-4, 0, 4)) and abs(l) <= 15
                put(l, w, T + 5, LAMP if lamp else RIMS, "canopy")
        for l in (-14, -7, 0, 7, 14):
            for w in (-6, 6):
                for y in range(T, T + 5): put(l, w, y, PYL, "canopy")
        # name boards on both sides
        txt = st["ent"]["short"]; cols = text_cols(txt); tw = len(cols); x0 = -(tw + 2) // 2
        for sig in (1, -1):
            for ci in range(tw + 2):
                lcol = (x0 + ci) * (1 if sig == 1 else -1) if False else (x0 + ci) * sig
                for r in range(7):
                    y = T + 12 - r
                    if r in (0, 6): b = LAMP
                    elif 1 <= ci <= tw and cols[ci - 1][r - 1]: b = "white_concrete"
                    else: b = "blue_concrete"
                    put(lcol, 6 * sig, y, b, "board")
        # stair tower: frame (tl, tw) = (distance away from the platform along the track direction `end`, distance from the track axis on `side`)
        tu = (end * u[0], end * u[1]); ts = side
        def ct(l, w): return st["cx"] + tu[0] * l + p[0] * ts * w, st["cz"] + tu[1] * l + p[1] * ts * w
        st["ct"] = ct; st["tu"] = tu
        def tput(l, w, y, b, cat="tower"):
            x, z = ct(l, w)
            if w in (2, 10) and not self.M.free(x, z): return                  # edge rails / floor strips are dropped where the column is built over
            if self.cat.get((x, y, z)) in ("deck", "beam", "station"): return   # never replace the guideway / platform itself
            self.put(x, y, z, b, cat)
        def foot_info(rem):
            cells = [ct(l, w) for l in range(17 + rem, 20 + rem) for w in range(3, 10)]
            fr = [self.M.free(x, z) and self.M.top_at(x, z) > 62 for x, z in cells]
            tops = [self.M.top_at(x, z) for (x, z), f in zip(cells, fr) if f]
            return (sum(fr) / len(fr), (max(tops) + 1) if tops else 64)
        best = None
        for rem in range(1, 9):
            frac, G = foot_info(rem); H = T - G
            if H < rem or (H - rem) % 2: continue
            half = (H - rem) // 2
            pairs = max(0, -(-half // 8)) if half else 0
            if half and pairs == 0: continue
            score = frac - 0.002 * rem
            if best is None or score > best[0]: best = (score, rem, G, H, half, pairs, frac)
        if best is None:
            self.warn.append("station %s: no stair decomposition for H=%d" % (st["ent"]["name"], T - foot_info(1)[1])); best = (0, 1, foot_info(1)[1], T - foot_info(1)[1], 0, 0, 0)
        _, rem, G, H, half, pairs, frac = best
        hs = []
        for i in range(pairs): hs.append(half // pairs + (1 if i < half % pairs else 0))
        flights = [h for h in hs for _ in (0, 1)] + [rem]
        if frac < 0.9: self.warn.append("station %s: stair foot area only %.0f%% free land" % (st["ent"]["name"], frac * 100))
        st["G"] = G; st["flights"] = flights; F = T
        asc_back = (-tu[0], -tu[1]); asc_fwd = tu
        for w in (3, 4, 5): tput(16, w, T - 1, PLAT); tput(16, w, T - 2, BEAM)                                  # platform extension (lane A)
        def rails(l, y):
            for wr in (10, 6, 2):
                if wr == 2 and False: continue
                tput(l, wr, y + 1, "iron_bars"); tput(l, wr, y + 2, "iron_bars")
        for k, hk in enumerate(flights):
            laneA = (k % 2 == 0); ws = (3, 4, 5) if laneA else (7, 8, 9)
            if laneA:
                for t in range(1, hk + 1):
                    for w in ws: tput(16 + t, w, F - t, self.stair_blk("stone_brick", asc_back))
                    for wr in (2, 6): tput(16 + t, wr, F - t + 1, "iron_bars"); tput(16 + t, wr, F - t + 2, "iron_bars")
                Fl = F - hk; l0, l1 = 17 + hk, 19 + hk
                for l in range(l0, l1 + 1):
                    for w in range(2, 11): tput(l, w, Fl - 1, TFLOOR)
                self.posts(ct, l0, l1, Fl - 2)
                if k != len(flights) - 1:
                    for w in range(2, 11): tput(l1 + 1, w, Fl, "iron_bars"); tput(l1 + 1, w, Fl + 1, "iron_bars")
                    for l in range(l0, l1 + 1):
                        for wr in (10, 2): tput(l, wr, Fl, "iron_bars"); tput(l, wr, Fl + 1, "iron_bars")
            else:
                hp = flights[k - 1]
                for t in range(1, hk + 1):
                    for w in ws: tput(17 + hp - t, w, F - t, self.stair_blk("stone_brick", asc_fwd))
                    for wr in (10, 6): tput(17 + hp - t, wr, F - t + 1, "iron_bars"); tput(17 + hp - t, wr, F - t + 2, "iron_bars")
                Fl = F - hk; l0, l1 = 14 + (hp - hk), 16 + (hp - hk)
                for l in range(l0, l1 + 1):
                    for w in range(2, 11): tput(l, w, Fl - 1, TFLOOR)
                self.posts(ct, l0, l1, Fl - 2)
                for w in range(2, 11): tput(l0 - 1, w, Fl, "iron_bars"); tput(l0 - 1, w, Fl + 1, "iron_bars")
                for l in range(l0, l1 + 1):
                    for wr in (10, 2): tput(l, wr, Fl, "iron_bars"); tput(l, wr, Fl + 1, "iron_bars")
            F = Fl
        foot_l0 = 17 + flights[-1]; st["foot_l"] = foot_l0 + 1; st["F_end"] = F
        for l in (foot_l0, foot_l0 + 2):
            for w in (3, 9): tput(l, w, F - 1, LAMP)
        # paved plaza around the stair foot (only on free land, flush with the foot landing)
        for l in range(foot_l0 - 3, foot_l0 + 6):
            for w in range(0, 13):
                x, z = ct(l, w); g = self.M.top_at(x, z)
                if g > 62 and abs(g - (G - 1)) <= 2 and self.M.free(x, z) and (l > foot_l0 + 2 or l < foot_l0 or w < 3 or w > 9):
                    self.put(x, G - 1, z, TFLOOR, "pad")
                    for yy in range(g, G - 1): self.put(x, yy, z, TFLOOR, "pad")
        for l in range(-15, 16):                                                                                  # rails at the platform's outer edges
            for sig in (1, -1):
                if l % 7 != 0: put(l, 6 * sig, T, "iron_bars", "station")
        for l0 in (-19, 19):                                                                                       # end bents under the straight beyond the platform
            ok = False
            for dl in (0, 2, -2, 4, -4, 6, -6, 8, 10):
                cxl, czl = c(l0 + dl, 0); sup = self.find_support(cxl, czl, st["p"], 12)
                if sup is None: continue
                for (xx, zz) in sup[1]: column(xx, zz, T - 3)
                st.setdefault("bents", []).append(l0 + dl)
                for (xx, zz) in sup[1]:
                    dw = (xx - cxl) * st["p"][0] + (zz - czl) * st["p"][1]
                    for w in range(min(-2, int(dw)), max(2, int(dw)) + 1):
                        for ll in (l0 + dl - 1, l0 + dl, l0 + dl + 1): put(ll, w, T - 3, BEAM, "pylon")
                ok = True; break
            if not ok: self.warn.append("station %s: no free cell for the end bent near l=%d" % (st["ent"]["name"], l0))
    def stair_blk(self, mat, asc): return stair(mat, LETTER[(int(asc[0]), int(asc[1]))])
    def posts(self, ct, l0, l1, ytop):
        for l in (l0, l1):
            for w in (3, 9):
                x, z = ct(l, w); base = max(22, self.M.top_at(x, z) - 1)
                if ytop > base and self.M.free(x, z): self.fillc(x, base, z, x, ytop, z, PYL, "tower")

    # ------------------------------------------------------------------ outputs
    def service(self):
        sts = self.stations; sA = sts[0]["s"]; sB = sts[-1]["s"]
        i0, i1 = int(round(sA / 1.0)), int(round(sB / 1.0)); P1 = self.P[::2]; Y1 = self.Y[::2]
        pts = [[round(float(P1[i][0]), 2), round(float(Y1[i] + 0.1), 2), round(float(P1[i][1]), 2)] for i in range(i0, i1 + 1)]
        # level the station sections to the exact deck height
        for st in sts:
            for i in range(int(round(st["s"])) - int(TP.HS), int(round(st["s"])) + int(TP.HS) + 1):
                if i0 <= i <= i1: pts[i - i0][1] = round(st["T"] + 0.1, 2)
        stops = [dict(name=st["ent"]["name"], s=round(st["s"] - sA, 2)) for st in sts]
        L = len(pts) - 1
        return dict(name="Grand Tour", stopA=stops[0]["name"], stopB=stops[-1]["name"], L=L, sA=0.0, sB=float(stops[-1]["s"]), stops=stops, acc=3.0, vmax=18.0, dwellA=25, dwellMid=10, dwellB=25, pts=pts)


# ------------------------------------------------------------------------------------------------ car proof: no block inside the car, level and pitched; visible gap under the car
def _pose(P, d):
    """car pose at path distance d (blocks, 1-block spacing points, extrapolated along the end tangents like trains.js posAt): origin, horizontal heading, slope angle"""
    n = len(P)
    def at(dd):
        if dd <= 0: k = min(4, n - 1); v = P[0] - P[k]; v = v / (np.linalg.norm(v) or 1); return P[0] - v * dd
        if dd >= n - 1: k = max(0, n - 5); v = P[n - 1] - P[k]; v = v / (np.linalg.norm(v) or 1); return P[n - 1] + v * (dd - (n - 1))
        i = int(math.floor(dd)); f = dd - i; return P[i] * (1 - f) + P[i + 1] * f
    a, b, p = at(d - 3), at(d + 3), at(d)
    hx, hz = b[0] - a[0], b[2] - a[2]; h = math.hypot(hx, hz) or 1.0
    return p, (hx / h, hz / h), math.atan2(b[1] - a[1], h)

def car_axes(hd, alpha):
    ca, sa = math.cos(alpha), math.sin(alpha); hx, hz = hd
    f = np.array([ca * hx, sa, ca * hz]); up = np.array([-sa * hx, ca, -sa * hz]); lat = np.array([-hz, 0.0, hx])
    return np.array([f, up, lat])

def box_hits(Q, HY, c, A, hh, eps=0.02):
    """Q: (N,3) block-shape CENTRES (cubes shrunk by eps; slabs are half-height: HY = half height per block), box centre c, rows of A = box axes, hh half extents -> bool (N,) intersects"""
    d = Q - c; N = len(Q); sep = np.zeros(N, bool); E = np.eye(3)
    axes = [A[i] for i in range(3)] + [E[i] for i in range(3)] + [np.cross(A[i], E[j]) for i in range(3) for j in range(3)]
    for L in axes:
        nl = np.linalg.norm(L)
        if nl < 1e-9: continue
        L = L / nl; rb = sum(hh[i] * abs(A[i] @ L) for i in range(3)); rc = (0.5 - eps) * (abs(L[0]) + abs(L[2])) + (HY - eps) * abs(L[1])
        sep |= np.abs(d @ L) > rb + rc
    return ~sep

def car_proof(tb, svc, outdir):
    """level car and pitched car (trains.js pose: yaw + pitch from the points d+-3) at every 0.5 block along the line, two cars 11 apart, whole box 10 x 3 x 3.3 above the origin, against EVERY tour block;
    plus the visible gap between the car floor and the deck top under it (level / pitched)"""
    P = np.array(svc["pts"], float); L = len(P) - 1
    cells = np.array(list(tb.cat.keys()), dtype=np.int32); Qall = cells + 0.5; HYall = np.full(len(cells), 0.5); skip = set()
    for i, (x, y, z) in enumerate(cells.tolist()):                              # slabs are half-height blocks (the deck steps in half-slabs): lower half unless "top"
        b = tb.sc.get(x, y, z)
        if "_slab" in b: HYall[i] = 0.25; Qall[i, 1] = y + (0.75 if '"top"' in b else 0.25)
        if "iron_bars" in b: skip.add(i)                                          # 2 px thin rails on the platform / stair edges (lateral >= 1.94): not a collision for the 3.0 wide car
    buckets = collections.defaultdict(list)
    for i, (x, y, z) in enumerate(cells.tolist()):
        if i not in skip: buckets[(x >> 3, z >> 3)].append(i)
    top = dict(tb.rim); top.update(tb.bed)                                        # deck top per column (bed wins over rim)
    parts = [(0.25, np.array([CAR_LEN / 2, 0.25, 1.25])), (0.5 + (CAR_H - 0.5) / 2, np.array([CAR_LEN / 2, (CAR_H - 0.5) / 2, CAR_WID / 2]))]     # chassis + bogies (2.5 wide, 0.5 high) and the body above it (3.0 wide, up to 3.3)
    res = {"level": dict(hit=0, ex=[], gaps=[], pmax=[]), "pitched": dict(hit=0, ex=[], gaps=[], pmax=[])}
    steps = np.arange(-CAR_PITCH, L + CAR_PITCH + 0.01, 0.5); worst = {}
    us = np.arange(-4.75, 4.76, 0.5); vs = np.arange(-1.25, 1.26, 0.5)
    for d in steps:
        o, hd, alpha = _pose(P, d)
        near = [i for bx in range(int((o[0] - 9)) >> 3, (int(o[0] + 9) >> 3) + 1) for bz in range(int((o[2] - 9)) >> 3, (int(o[2] + 9) >> 3) + 1) for i in buckets.get((bx, bz), ())]
        if near:
            idx = np.array(near); Q = Qall[idx]; HY = HYall[idx]; m = (Q[:, 1] > o[1] - 6) & (Q[:, 1] < o[1] + 7); Q = Q[m]; HY = HY[m]
        else: Q = np.zeros((0, 3)); HY = np.zeros(0)
        for mode, al in (("level", 0.0), ("pitched", alpha)):
            A = car_axes(hd, al)
            if len(Q) and any(box_hits(Q, HY, o + A[1] * hc, A, hhp).any() for hc, hhp in parts):
                res[mode]["hit"] += 1
                if len(res[mode]["ex"]) < 5: res[mode]["ex"].append((round(float(d), 1), tuple(np.round(o, 1).tolist())))
            g = []; ca = math.cos(al)
            for u in us:
                for v in vs:
                    x = o[0] + hd[0] * u * math.cos(alpha) - hd[1] * v; z = o[2] + hd[1] * u * math.cos(alpha) + hd[0] * v
                    t = top.get((int(math.floor(x)), int(math.floor(z))))
                    if t is None: continue
                    g.append((o[1] + u * math.sin(al)) - t)
            if g: res[mode]["gaps"].append(g); res[mode]["pmax"].append(max(g)); res[mode].setdefault("where", []).append((max(g), float(d), round(math.tan(alpha), 3), tuple(np.round(o, 0).astype(int).tolist())))
    lines = []
    for mode in ("level", "pitched"):
        r = res[mode]; allg = np.concatenate([np.array(g) for g in r["gaps"]]); pm = np.array(r["pmax"])
        lines.append("9) car proof, %-7s car (box %.0fx%.1fx%.1f = chassis 2.5 wide below 0.5 + body 3.0 wide above, poses every 0.5 block incl. +-%.0f past the ends = both cars of the train): poses with a tour block inside the box: %d of %d %s" % (mode, CAR_LEN, CAR_WID, CAR_H, CAR_PITCH, r["hit"], len(steps), r["ex"]))
        ww = sorted(r["where"], reverse=True); lines.append("   worst gap poses (gap, path index, slope, x y z): %s" % ([tuple(round(v, 2) if isinstance(v, float) else v for v in w) for w in ww[:1] + ww[40:160:40]],))
        lines.append("   visible gap car floor -> deck top (%s car): min %.2f, max %.2f, mean %.2f block; per-pose max: mean %.2f, p95 %.2f; poses with a gap > 1.0 block: %d%% (>1.5: %d%%)" % (mode, allg.min(), allg.max(), allg.mean(), pm.mean(), np.percentile(pm, 95), 100 * (pm > 1.0).mean(), 100 * (pm > 1.5).mean()))
    return res, lines

# ------------------------------------------------------------------------------------------------ checks and outputs
def load_pack_solids(box):
    """every placed/staged pack piece whose xz box meets `box` (x1,z1,x2,z2) -> list of (fam, name, x0,y0,z0, solid[sx,sy,sz])"""
    out = []
    for fam, name, x, y, z, path, extra in O.pack_pieces():
        if not os.path.exists(path): continue
        sx, sy, sz, solid, idx, pal = O.load_struct(path)
        if x + sx < box[0] or x > box[2] or z + sz < box[1] or z > box[3]: continue
        out.append((fam, name, x, y, z, solid))
    return out

def clearance(tb, outdir, svc=None):
    lines = []; M = tb.M
    cells = np.array(list(tb.cat.keys()), dtype=np.int32); cats = np.array([tb.cat[tuple(c)] for c in cells.tolist()])
    box = (cells[:, 0].min(), cells[:, 2].min(), cells[:, 0].max(), cells[:, 2].max())
    packs = load_pack_solids(box); lines.append("tour blocks: %d (bbox x %d..%d z %d..%d y %d..%d); pack pieces checked: %d" % (len(cells), box[0], box[2], box[1], box[3], cells[:, 1].min(), cells[:, 1].max(), len(packs)))
    lines.append("0) tour blocks dropped because they fell outside the scene box: %d" % sum(1 for w in tb.warn if w.startswith("block outside")))
    # 1. overlap with solid blocks of any placed/staged structure piece; blocks at or below the local ground proxy are 'embedded in the ground' (pylon feet, pads), the rest are real conflicts
    conf = collections.Counter(); emb = collections.Counter(); real = []
    lm = M.lmin
    for fam, name, x0, y0, z0, solid in packs:
        sx, sy, sz = solid.shape
        m = (cells[:, 0] >= x0) & (cells[:, 0] < x0 + sx) & (cells[:, 1] >= y0) & (cells[:, 1] < y0 + sy) & (cells[:, 2] >= z0) & (cells[:, 2] < z0 + sz)
        if not m.any(): continue
        c = cells[m]; hit = solid[c[:, 0] - x0, c[:, 1] - y0, c[:, 2] - z0]
        if not hit.any(): continue
        cc = c[hit]; cat_hit = cats[m][hit]
        for (x, y, z), ct_ in zip(cc.tolist(), cat_hit.tolist()):
            if ct_ in ("deck", "beam", "canopy", "board", "station") or not M.free(x, z): conf[(fam + ":" + name, ct_)] += 1; real.append((x, y, z, ct_, name))
            else: emb[(fam + ":" + name, ct_)] += 1
    lines.append("1) overlap of tour blocks with solid blocks of placed/staged structure pieces: %d cells embedded in the ground layer of free columns (pylon feet / pads: expected), %d REAL conflicts (elevated blocks inside a structure, or ground-level blocks in a column that is not free)" % (sum(emb.values()), sum(conf.values())))
    for k, v in sorted(conf.items(), key=lambda kv: -kv[1])[:25]: lines.append("     REAL %-28s %-8s %d" % (k[0], k[1], v))
    lines.append("     examples: %s" % real[:8])
    # 1b. trees (from trees.bin, not part of any pack): blocks placed inside a tree's volume would cut it
    trees_hit = collections.Counter(); tree_ex = []
    for (x, y, z), ct_ in zip(cells.tolist() and [tuple(c) for c in cells.tolist()], cats.tolist()):
        if M.o.owner(x, z) == "tree" and y <= M.top_at(x, z) and ct_ not in ("deck", "beam", "canopy", "board"):
            trees_hit[ct_] += 1; tree_ex.append((x, y, z, ct_)) if len(tree_ex) < 6 else None
    lines.append("1b) tour blocks inside tree volumes (trees.bin): %s %s" % (dict(trees_hit), tree_ex))
    # 2. car envelope (4 cells above every bed cell) against structures and terrain / trees, and head room
    env_bad = 0; env_ex = []
    for (x, z), T in tb.bed.items():
        dy, thick = tb.bed_dy.get((x, z), (None, 1))
        if dy is None: continue
        top = M.top_at(x, z) if (x, z) else 62
        if top >= dy + 1: env_bad += 1; env_ex.append((x, z, top, dy)) if len(env_ex) < 8 else None
    lines.append("2) car envelope (bed cell + 4 above) meets terrain/structure/tree top: %d bed cells %s" % (env_bad, env_ex))
    pb = [(x0, y0, z0, solid) for fam, name, x0, y0, z0, solid in packs]
    pk = 0; pk_ex = []
    for (x, z), T in tb.bed.items():
        dy, thick = tb.bed_dy.get((x, z), (None, 1))
        if dy is None: continue
        for (x0, y0, z0, solid) in pb:
            sx, sy, sz = solid.shape
            if x0 <= x < x0 + sx and z0 <= z < z0 + sz:
                ya, yb = max(dy + 1, y0), min(dy + 5, y0 + sy)
                if ya < yb and solid[x - x0, ya - y0:yb - y0, z - z0].any(): pk += 1; pk_ex.append((x, z)) if len(pk_ex) < 5 else None; break
    lines.append("   car envelope against pack solids: %d bed cells %s" % (pk, pk_ex))
    # 3. under-clearance: lowest beam block vs highest obstacle under the guideway (not for station towers)
    mins = []; low = []
    for (x, z), (dy, thick) in tb.bed_dy.items():
        top = M.top_at(x, z); c = (dy - thick) - top
        mins.append(c)
        if c < 4: low.append((x, z, top, dy - thick))
    lines.append("3) clearance under the beam: min %d blocks, mean %.1f; cells with < 4 free blocks below the beam: %d %s" % (min(mins), sum(mins) / len(mins), len(low), low[:6]))
    # 4. deck inside terrain (non-pylon blocks at or below the ground)
    inside = [(int(c[0]), int(c[1]), int(c[2]), ct) for c, ct in zip(cells.tolist(), cats.tolist()) if ct in ("deck", "beam", "canopy", "board") and c[1] <= M.top_at(c[0], c[2])]
    lines.append("4) deck/beam/canopy blocks at or below the terrain/structure top: %d %s" % (len(inside), inside[:6]))
    # 5. floating check: connected components must touch the ground
    cs = set(map(tuple, cells.tolist())); seen = set(); floating = []
    for c0 in cs:
        if c0 in seen: continue
        comp = [c0]; seen.add(c0); q = [c0]; touch = False
        while q:
            x, y, z = q.pop()
            if y <= M.top_at(x, z) + 1: touch = True
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        n = (x + dx, y + dy, z + dz)
                        if n in cs and n not in seen: seen.add(n); q.append(n); comp.append(n)
        if not touch: floating.append((len(comp), comp[0]))
    lines.append("5) connected components: %d floating (not touching the ground): %s" % (len(floating), floating[:5]))
    # 6. continuity of the bed along the path: every path sample must have a deck cell under it that is not above the car floor (deck top <= path y - 0.05) and not more than 2.0 below it
    gaps = 0; gap_ex = []
    n = len(tb.P)
    for i in range(0, n, 1):
        x, z = int(math.floor(tb.P[i][0])), int(math.floor(tb.P[i][1]))
        T = tb.bed.get((x, z))
        if T is None or T > tb.Y[i] + 0.1 - 0.05 + 1e-6 or tb.Y[i] - T > 2.0: gaps += 1; gap_ex.append((i, x, z, T, round(float(tb.Y[i]), 1))) if len(gap_ex) < 5 else None
    lines.append("6) path samples (every 0.5 block, %d) without a deck cell under the car floor (deck top <= floor - 0.05) or with the deck more than 2.0 below it: %d %s" % (n, gaps, gap_ex))
    zc = [(int(c[0]), int(c[1]), int(c[2]), ct_) for c, ct_ in zip(cells.tolist(), cats.tolist()) if (M.hard[c[0] - O.X0, c[2] - O.Z0] or (M.ship[c[0] - O.X0, c[2] - O.Z0] and c[1] < 105))]
    lines.append("8) tour blocks inside keep-out zones (Sky pillars / Sky Lift / maze) or below y105 inside the ship swath: %d %s" % (len(zc), zc[:6]))
    # 10. live-only features (fixes/*/*.txt cells, entrance signs, hand-listed keep-outs: Metro Park pond lights, Market plaza gantry, Port Liana lighthouse, Sandport marquee): no tour block on their cells / protected columns
    live = O.live_fix_cells(); sg = O.sign_cells(); ng = M.o.nogo
    on_cell = [(x, y, z, ct_) for (x, y, z), ct_ in zip(map(tuple, cells.tolist()), cats.tolist()) if (x, y, z) in live]
    colmax = {}
    for (x, y, z) in live: colmax[(x, z)] = max(colmax.get((x, z), -999), y + 1)
    for (nm, bx1, bz1, bx2, bz2, yt) in O.KEEPOUT_BOXES:
        for xx in range(bx1, bx2 + 1):
            for zz in range(bz1, bz2 + 1): colmax[(xx, zz)] = max(colmax.get((xx, zz), -999), yt)
    on_col = [(x, y, z, ct_) for (x, y, z), ct_ in zip(map(tuple, cells.tolist()), cats.tolist()) if colmax.get((x, z), -999) >= y and ct_ not in ("deck", "beam", "canopy", "board", "station")]
    on_sign = [(x, y, z, ct_) for (x, y, z), ct_ in zip(map(tuple, cells.tolist()), cats.tolist()) if (x, z) in sg and y <= sg[(x, z)]]
    lines.append("10) live-fix cells (%d non-air cells of fixes/*, %d signs) overwritten by tour blocks: %d %s; ground-level tour blocks (pylon/tower/pad) inside the exact protected columns (live-fix columns up to their top, keep-out boxes): %d %s; on sign cells: %d %s" % (len(live), len(sg), len(on_cell), on_cell[:4], len(on_col), on_col[:4], len(on_sign), on_sign[:4]))
    cp = None
    if svc is not None:
        cp, cl = car_proof(tb, svc, outdir); lines += cl
    for w in tb.warn: lines.append("   warning: " + w)
    open(outdir + "/CLEARANCE.txt", "w").write("\n".join(lines) + "\n"); print("\n".join(lines))
    ps = sorted(tb.pylon_s); spans = [b - a for a, b in zip(ps, ps[1:])]
    lines.append("7) pylon spacing: %d supports on the line (+ station bents), spans > 20: %d, > 32: %d, > 48: %d, max %.0f" % (len(tb.pylons), sum(1 for v in spans if v > 20), sum(1 for v in spans if v > 32), sum(1 for v in spans if v > 48), max(spans)))
    P_ = tb.P; long_ = []
    for a, b in zip(ps, ps[1:]):
        if b - a > 32:
            ia = min(len(P_) - 1, int(a / TP.DS)); ib = min(len(P_) - 1, int(b / TP.DS)); im = (ia + ib) // 2
            long_.append("s=%.0f..%.0f (%.0f blocks, from (%d,%d) to (%d,%d), deck y %.0f) over %s" % (a, b, b - a, P_[ia][0], P_[ia][1], P_[ib][0], P_[ib][1], tb.Y[im], tb.M.o.owner(P_[im][0], P_[im][1])))
    lines.append("   spans > 32 blocks (the beam is 3 thick there, plus the 1 thick deck): " + "; ".join(long_))
    open(outdir + "/CLEARANCE.txt", "a").write("\n".join(lines[-2:]) + "\n"); print("\n".join(lines[-2:]))
    return dict(overlap=sum(conf.values()), live=len(on_cell) + len(on_col) + len(on_sign), env=env_bad + pk, floating=len(floating), gaps=gaps, inside=len(inside), minclear=min(mins), car=cp)

def walk_check(tb, outdir):
    res = []
    for st in tb.stations:
        c = lambda l, w: tb.cell(st, l, w); ct = st["ct"]; side = st["site"]["side"]
        sx, sz = ct(st["foot_l"], 6); gx, gz = c(0, side * 3)
        def get(x, y, z, st=st):                                              # only this station's own blocks (+-34 along the line, +-14 across)
            dl = (x - st["cx"]) * st["u"][0] + (z - st["cz"]) * st["u"][1]; dw = (x - st["cx"]) * st["p"][0] + (z - st["cz"]) * st["p"][1]
            return tb.sc.get(x, y, z) if abs(dl) <= 34 and abs(dw) <= 14 else "void"
        W = S.Walk(get, jump=False); seen = W.reach((sx, st["G"], sz), limit=300000)
        ok = (gx, st["T"], gz) in seen
        plat = [(c(l, w)[0], st["T"], c(l, w)[1]) for l in range(-15, 16) for w in (-5, -4, -3, -2, 2, 3, 4, 5)]
        n_ok = sum(1 for q in plat if q in seen)
        # the foot cell must be on the ground: the block under it is the paved foot landing, and the cell below that is solid ground
        res.append((st["ent"]["name"], ok, n_ok, len(plat), len(seen))); st["walk"] = ok
    lines = ["%-18s foot -> platform, no jumping, only this station's blocks: %s ; platform cells reachable %d/%d (reach set %d)" % (a, "OK" if b else "FAIL", c_, d, e) for a, b, c_, d, e in res]
    open(outdir + "/WALK.txt", "w").write("\n".join(lines) + "\n"); print("\n".join(lines)); return res

def outputs(tb, outdir):
    sts = tb.stations; svc = tb.service()
    json.dump(svc, open(HERE + "/tour_service.json", "w")); sA = sts[0]["s"]
    table = []; tp = []; signs = []
    for k, st in enumerate(sts):
        e = st["ent"]; x, z = tb.cell(st, 0, st["site"]["side"] * 3); fx, fz = st["ct"](st["foot_l"] + 3, 6)
        out_dir = LETTER[(st["tu"][0], st["tu"][1])]
        table.append((k, e["name"], round(st["s"] - sA), st["T"], (st["cx"], st["cz"]), st["G"], st["flights"], e.get("note", "")))
        tp.append("%-18s platform /tp @s %d %d %d    ground (stair foot) /tp @s %d %d %d" % (e["name"], x, st["T"], z, fx, st["G"], fz))
        l2, l3, l4 = e["sign"] if e.get("sign") else ("Grand Tour stop", "%d, %d, %d" % (st["cx"], st["T"], st["cz"]), "Stairs up")
        signs.append("|".join(map(str, ["Tour " + e["name"], fx, st["G"] - 1, fz, out_dir, "spruce", e["short"][:15], l2, l3, l4])))
    open(HERE + "/tour_signs.txt", "w").write("\n".join(signs) + "\n")
    lines = ["Grand Tour: %d stops, line length %d blocks, deck y %.0f..%.0f, max grade 1:%.1f, min radius %.1f" % (len(sts), svc["L"], tb.Y.min(), tb.Y.max(), 1 / np.abs(np.diff(tb.R["y"])).max(), 1 / tb.R["K"].max())]
    lines.append("%-3s %-18s %6s %5s %-12s %4s %-14s" % ("#", "stop", "s", "deck", "platform xz", "gnd", "stair flights"))
    for (k, n, s, T, c, G, fl, note) in table: lines.append("%-3d %-18s %6d %5d %-12s %4d %-14s" % (k, n, s, T, "%d,%d" % c, G, fl))
    legs = []
    for a, b in zip(sts, sts[1:]): legs.append("%s -> %s %d blocks" % (a["ent"]["name"], b["ent"]["name"], round(b["s"] - a["s"])))
    lines += ["", "legs: " + "; ".join(legs), "", "teleports:"] + tp
    # time estimate from the runtime profile
    acc, vmax = svc["acc"], svc["vmax"]; tt = 0.0; ss = [s["s"] for s in svc["stops"]]
    for a, b in zip(ss, ss[1:]):
        D = b - a; da = vmax * vmax / (2 * acc)
        tt += (2 * math.sqrt(D / acc) if D < 2 * da else 2 * vmax / acc + (D - 2 * da) / vmax)
    period = 2 * tt + svc["dwellA"] + svc["dwellB"] + 2 * (len(ss) - 2) * svc["dwellMid"]
    lines.append("ride one way (without dwell) %.0f s, full period (A->B->A with %d s dwell at the middle stops) %.0f s" % (tt, svc["dwellMid"], period))
    open(outdir + "/TABLE.txt", "w").write("\n".join(lines) + "\n"); print("\n".join(lines))
    json.dump(dict(stops=[dict(name=t[1], s=t[2], deck_y=t[3], cx=t[4][0], cz=t[4][1], ground=t[5], flights=t[6]) for t in table], length=svc["L"]), open(outdir + "/tour_plan.json", "w"))

def write_readme(tb, outdir):
    sts = tb.stations; svc = json.load(open(HERE + "/tour_service.json"))
    L = ["# Grand Tour (elevated coaster line to every area)", "",
         "One shuttle line, %d stops, %d blocks, an elevated guideway on pylons with a station at each area. Generated from `tools/tour_stops.py` by `tools/tour_build.py`; the train service" % (len(sts), svc["L"]),
         "(`Grand Tour`) is written to `tools/tour_service.json` and merged by `tools/trains_data.py` (same car entity, boarding and timetable code as the other lines).", "",
         "## Add an area (one line + one rebuild)", "",
         "1. Edit `tools/tour_stops.py`: add `stop(\"Name\", x, z, \"E\", short=\"NAME\")` where the line should visit (order = order along the line; `via(x, z, facing)` lines steer around mountains/buildings; `enabled=False` keeps a planned stop in the file; `lock=True` = exactly this site, `along=N` = slide only along the track, `r=N` = search radius, `sign=(l2,l3,l4)` = text of the stair-foot sign).",
         "2. `python3 tools/tour_obst.py build && PYTHONPATH=tools/pylibs python3 tools/tour_build.py all /var/tmp/tour_pack2` (obstacle model: every pack's place_cmds.txt listed in tour_obst.PACKS, the live fixes fixes/*/*.txt, entrance signs, hand-listed keep-outs; then plan, build, checks). Read `CLEARANCE.txt` (must show 0 REAL conflicts, 0 floating, 0 keep-out, 0 live-fix cells, car proof 0 poses with a block inside the box for the level AND the pitched car) and `WALK.txt` (all OK). It also rewrites `tools/tour_service.json`, `tools/tour_signs.txt` and this file.",
         "3. Train data: `cd tools && PYTHONPATH=pylibs python3 trains_data.py /var/tmp/trains_all.json` (appends the Grand Tour to the other services), then only the data module (NOT trains_pack.py, which rewrites the whole resource pack): `python3 -c \"import json;d=json.load(open('/var/tmp/trains_all.json'));open('claude-chat-bridge-pack/scripts/trains_data.js','w').write('// generated by tools/trains_pack.py from trains_data.py\\nexport const TRAINS = '+json.dumps(d,separators=(',',':'))+';\\n')\"`, then add-on update; place the new pieces (`<outdir>/place_cmds.txt`, tour pieces LAST) and the signs (`tools/tour_signs.txt`, job `claude:sign`).", "",
         "## Design rules (checked by the generator)", "",
         "- grade design limit %.2f (1:%.1f; hard limit 0.20; generated line max 1:%.1f), curve radius >= 12 (generated line min %.1f), stations level, every station straight 42 blocks, platforms 31 blocks (neighbouring stops may share one straight: Stonecross / Labyrinth / Fairground)." % (TP.GRADE, 1 / TP.GRADE, 1 / np.abs(np.diff(tb.R["y"])).max(), 1 / tb.R["K"].max()),
         "- deck height = highest block (terrain, trees, roads, every placed/staged structure piece, the live-only features, keep-out zones) under the car swath + 8, +14 over unsurveyed natural land (trees); hills are added in open stretches.",
         "- track: dark bed under the car, half-slab steps; the deck top is the LOWER of (a) the floor of the car pitched along the slope (the cw:train_car tilts through the entity property cw:pitch and the client animation of cw_trains_RP >= 1.0.5) and (b) the floor of a LEVEL car (in case the client shows no tilt): no car block can be inside the deck either way (checked with a 3D box test, 0.5 block steps, both cars, whole line). The price is a visible gap between car floor and deck (see CLEARANCE.txt, 9). Quartz rim, light-gray beam; pylons every ~13 blocks only on free ground (portal frames astride roads/structures), none on live-only features.",
         "- stations: platform + canopy + glowing name board, stair tower (switchback, lit, railed) down to a paved foot, no-jump walk BFS verified.", "- options per stop in tour_stops.py: `y=` minimum deck height, `lock=True`, `r=`, `along=`, `sign=`, `enabled=False`; `via(x, z, facing)` shapes the line.", "", "## Stops", ""]
    L.append("| # | stop | deck y | platform (x z) | teleport (platform) | teleport (stair foot) |"); L.append("|---|---|---|---|---|---|")
    for k, st in enumerate(sts):
        x, z = tb.cell(st, 0, st["site"]["side"] * 3); fx, fz = st["ct"](st["foot_l"] + 3, 6)
        L.append("| %d | %s | %d | %d %d | `/tp @s %d %d %d` | `/tp @s %d %d %d` |" % (k, st["ent"]["name"], st["T"], st["cx"], st["cz"], x, st["T"], z, fx, st["G"], fz))
    L += ["", "Ride: right-click a car on the platform, sneak to leave. Console: `scriptevent claude:train status | force <index of 'Grand Tour'> | off`."]
    open(HERE + "/tour_README.md", "w").write("\n".join(L) + "\n")

def build(outdir="/var/tmp/tour_pack"):
    os.makedirs(outdir, exist_ok=True)
    if not os.path.exists(O.CACHE): O.build()
    R = TP.plan(verbose=True); TP.report(R)
    tb = Tour(R, outdir); tb.prep_stations(); tb.track()
    for st in tb.stations: tb.station(st)
    tb.pylon_s = sorted(tb.pylon_s + [st["s"] + d for st in tb.stations for d in st.get("bents", [])] + [0, tb.su[-1]])
    return tb

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    out = sys.argv[2] if len(sys.argv) > 2 else "/var/tmp/tour_pack"
    if cmd == "obst": O.build()
    elif cmd == "check": R = TP.plan(); TP.report(R)
    else:
        tb = build(out); print("pylons", len(tb.pylons), "cells", len(tb.cat))
        res = {}
        res["walk"] = walk_check(tb, out); res["clear"] = clearance(tb, out, tb.service())
        outputs(tb, out)
        if cmd == "all":
            tb.sc.save(out, "tour")
            TP.png(tb.R, out + "/tour_route.png")
            write_readme(tb, out)
            print("saved", out)
