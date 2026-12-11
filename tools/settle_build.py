#!/usr/bin/env python3
"""Hamlets, villages and towns -> .mcstructure pieces (64x64 max each) + place_cmds.txt + placed.json (for the preview).
usage: settle_build.py <outdir> [name ...]
Growth model: the roads (v2 corridors) pass through every settlement centre. Candidate building sites sit on a jittered lattice around the centre; each site faces the
nearest street cell (the building is rotated so its door looks at it) and gets a footpath to that street. Bigger/denser near the centre, barns, fields and a windmill at
the edge. Everything that is not a lot / path / field stays `void` (terrain, roads, existing trees untouched). Lots are levelled to their median ground."""
import json, math, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import world_plan as W
import bldg, bldg2, town_station
from mcstruct import Struct
from bldg2 import RB

HERE = os.path.dirname(os.path.abspath(__file__))
raw = open(os.path.join(HERE, "terrain_e.bin"), "rb").read()
def E(x, z): return 0 if (x < W.X0 or x > W.X1 or z < W.Z0 or z > W.Z1) else (raw[(x - W.X0) * 448 + (z - W.Z0)] + 128) % 256 - 128
roads = {}
ROADS_BIN = os.environ.get("ROADS_BIN", "roads3.bin"); PROF_JSON = os.environ.get("PROF_JSON", "profiles3.json")
rr = open(os.path.join(HERE, ROADS_BIN), "rb").read()
for i in range(0, len(rr), 7):
    x, z, y, t, f = struct.unpack("<hhBBB", rr[i:i + 7]); roads[(x, z)] = (y, t, f)
prof = json.load(open(os.path.join(HERE, PROF_JSON)))
KEEP_OUT = [(-86, -78, 70, 78), (108, -168, 124, -152), (-225, 107, -105, 159), (-181, 160, -105, 197)]    # Metro Central tiles; the Sky Lift base (x114..118, z-163..-159)
METRO_BOX = KEEP_OUT[0]                         # the Metro Central tiles (placed after the settlements) cover this square: no lots there
ROUTE_CLASS = {n: c for n, p, c in W.ROADS}
HEIGHT = 48
HOUSE_STYLES = ["timber", "brick", "whitewash", "stone", "cottage", "terracotta"]
CFG = {   # target counts of ordinary lots, lattice spacing, reach (multiple of the nominal radius)
    "hamlet":  dict(n=5,  spacing=11, reach=2.4),
    "village": dict(n=14, spacing=11, reach=2.8),
    "town":    dict(n=36, spacing=11, reach=2.3),
}
REASON = {}
def why(k): REASON[k] = REASON.get(k, 0) + 1; return False
OTHER = set()      # columns used (any non-void block, +1 margin) by settlements generated earlier: later ones must not touch them (overlapping pieces erase each other's walls)

def draw_building(st, name, ox, oz, rot, w, d, G, rng, style):
    rb = RB(st, ox, oz, w, d, rot)
    with rb:
        if name in ("cottage", "house"): bldg.house(rb, 0, 0, w, d, style, G, rng)
        elif name == "tall": bldg2.house_tall(rb, 0, 0, w, d, style, G, rng, floors=2)
        elif name == "tall3": bldg2.house_tall(rb, 0, 0, w, d, style, G, rng, floors=3)
        elif name == "barn": bldg2.barn(rb, 0, 0, w, d, G, rng)
        elif name == "church": bldg2.church(rb, 0, 0, w, d, G, rng)
        elif name == "windmill": bldg2.windmill(rb, 0, 0, G, rng)
        elif name == "well": bldg2.well(rb, 0, 0, G)
        elif name == "stall": bldg2.stall(rb, 0, 0, G, rng.choice(["red", "blue", "yellow", "lime", "orange"]))
        elif name == "hall": bldg2.house_tall(rb, 0, 0, w, d, "stone", G, rng, floors=3)
        elif name == "station": bldg2.station_house(rb, 0, 0, w, d, G, rng)
    return rb

def build_settlement(s, outdir, rng):
    name, cx, cz, kind, R = s
    cfg = CFG[kind]
    SZ = min(128, int(2 * (R * cfg["reach"] + 24))); half = SZ // 2; tx0, tz0 = cx - half, cz - half
    G = 6; gy = 63
    st = Struct(SZ, HEIGHT, SZ); st.fill_all("void")
    occ = {c for c in OTHER if tx0 - 2 <= c[0] <= tx0 + SZ + 2 and tz0 - 2 <= c[1] <= tz0 + SZ + 2}
    for kx1, kz1, kx2, kz2 in KEEP_OUT:
        for x in range(max(tx0, kx1), min(tx0 + SZ, kx2 + 1)):
            for z in range(max(tz0, kz1), min(tz0 + SZ, kz2 + 1)): occ.add((x, z))
    for (x, z), (y, t, f) in roads.items():
        if abs(x - cx) <= half + 6 and abs(z - cz) <= half + 6:
            occ.add((x, z))
            if (f & 0x3f) > 0 or t in (8, 9, 10, 7, 13, 14) or 28 <= t <= 39:
                for dx in range(-3, 4):
                    for dz in range(-3, 4): occ.add((x + dx, z + dz))
    def inside(x, z, m=2): return tx0 + m <= x < tx0 + SZ - m and tz0 + m <= z < tz0 + SZ - m and W.X0 + 4 <= x <= W.X1 - 4 and W.Z0 + 4 <= z <= W.Z1 - 4     # nothing in the skirt zone
    def level(x1, z1, x2, z2):
        es = sorted(E(x, z) for x in range(x1, x2 + 1) for z in range(z1, z2 + 1))
        if es[0] < 0 or es[-1] - es[0] > 5: return None
        return es[len(es) // 2]
    # ---- street cells (road surfaces inside the reach); hamlets without a road get a dirt track
    scells = []
    for rn, p in prof.items():
        if rn not in ROUTE_CLASS: continue
        scells += [tuple(c) for c in p["path"] if math.hypot(c[0] - cx, c[1] - cz) <= R * cfg["reach"] + 6]
    if not scells:
        ang = ((sum(ord(c) for c in name) * 37) % 180) * math.pi / 180.0
        for k in range(-int(R * 1.2), int(R * 1.2) + 1):
            wob = 2.0 * math.sin(k * 0.22)
            c = (int(round(cx + math.cos(ang) * k - math.sin(ang) * wob)), int(round(cz + math.sin(ang) * k + math.cos(ang) * wob)))
            if inside(c[0], c[1], 3) and E(*c) >= 0 and (not scells or c != scells[-1]): scells.append(c)
        for c in scells:
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    q = (c[0] + dx, c[1] + dz)
                    if q in occ: continue
                    lx, lz = q[0] - tx0, q[1] - tz0
                    st.fill(lx, 0, lz, lx, G - 1, lz, "dirt"); st.set(lx, G + E(*q), lz, "dirt_path"); st.fill(lx, G + E(*q) + 1, lz, lx, HEIGHT - 1, lz, "air"); occ.add(q)
    placed = []
    def nearest(px, pz):
        best = None; bd = 1e9
        for c in scells:
            dd = (c[0] - px) ** 2 + (c[1] - pz) ** 2
            if dd < bd: bd, best = dd, c
        return best, math.sqrt(bd)
    def path_line(a, b):
        """footpath from a to b (world cells) at terrain level over free cells"""
        n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1]))) + 1
        for k in range(n + 1):
            c = (int(round(a[0] + (b[0] - a[0]) * k / n)), int(round(a[1] + (b[1] - a[1]) * k / n)))
            if c in roads or c in OTHER or not inside(c[0], c[1], 1) or E(*c) < 0: continue
            lx, lz = c[0] - tx0, c[1] - tz0; gl = G + E(*c)
            if st.get(lx, gl, lz) in ("void", "grass_block", "minecraft:grass_block"):
                st.set(lx, gl, lz, "dirt_path"); st.fill(lx, gl + 1, lz, lx, gl + 2, lz, "air")
    def place_at(btype, w, d, ext, P, style):
        Q, dist = nearest(*P)
        if Q is None or dist < 3: return why("no street")
        return place_facing(btype, w, d, ext, P, ((P[0] - Q[0]) / dist, (P[1] - Q[1]) / dist), Q, style, reserved=False)
    def place_facing(btype, w, d, ext, P, nout, Q, style, reserved=False):
        nx, nz = nout
        if abs(nz) >= abs(nx): rot = 0 if -nz > 0 else 2; rw, rd = w, d
        else: rot = 3 if -nx > 0 else 1; rw, rd = d, w
        mx, mz = int(round(P[0] - rw / 2)), int(round(P[1] - rd / 2))
        x1, z1, x2, z2 = mx - 1, mz - 1, mx + rw, mz + rd
        if rot == 0: z2 += ext
        elif rot == 2: z1 -= ext
        elif rot == 3: x2 += ext
        else: x1 -= ext
        if not (inside(x1, z1) and inside(x2, z2)): return why("outside")
        cells = [(x, z) for x in range(x1, x2 + 1) for z in range(z1, z2 + 1)]
        if any(c in occ for c in cells): return why("occupied")
        bl = level(x1, z1, x2, z2)
        if bl is None: return why("not flat")
        for c in cells: occ.add(c)
        GL = G + bl; lx, lz = mx - tx0, mz - tz0
        for (x, z) in cells:
            lx2, lz2 = x - tx0, z - tz0
            st.fill(lx2, 0, lz2, lx2, GL - 1, lz2, "dirt"); st.set(lx2, GL, lz2, "grass_block"); st.fill(lx2, GL + 1, lz2, lx2, HEIGHT - 1, lz2, "air")
        rb = draw_building(st, btype, lx, lz, rot, w, d, GL, rng, style)
        tx, tz = rb._t(w // 2, d + (5 if btype == "church" else 1)); door = (tx + mx, tz + mz)       # church: the door is on the bell tower, 4 beyond the nave
        if btype not in ("well", "stall"): path_line(door, Q)                # footpath from the door to the street
        ix, iz = rb._t(w // 2, d - 2) if btype in ("cottage", "house", "tall", "tall3", "hall") else rb._t(w // 2, d // 2)      # test goal: just inside the door
        placed.append((btype, x1, z1, x2, z2, door[0], door[1], 63 + bl, ix + mx, iz + mz)); return True
    station = None
    if kind == "town":
        station = town_station.plan_station(prof, [n for n, _ in W.RAIL], cx, cz, R)
        if station:
            lx_, lz_ = station["lat"]
            for c in station["cells"]:
                for k in range(-8, 9): occ.add((c[0] + lx_ * k, c[1] + lz_ * k))
    if station:
        used, used_by_side = town_station.draw_platforms(st, station, tx0, tz0, G, roads, E, occ)
        lx_, lz_ = station["lat"]; mid = station["cells"][len(station["cells"]) // 2]; ok_house = False; _before = dict(REASON)
        for side in (1, -1):
            if not used_by_side.get(side): continue                      # the house goes on the side that has a platform
            nout = (lx_ * side, lz_ * side)
            for along in (0, 6, -6, 12, -12):
                for extra in range(0, 12):
                    P = (mid[0] + station["axis"][0] * along + nout[0] * (8 + 4 + 4 + extra), mid[1] + station["axis"][1] * along + nout[1] * (8 + 4 + 4 + extra))
                    edge = (mid[0] + nout[0] * 7, mid[1] + nout[1] * 7)
                    if place_facing("station", 11, 7, 4, P, nout, edge, "stone", reserved=True): ok_house = True; break
                if ok_house: break
            if ok_house: break
        print('  station:', station['route'], 'axis', station['axis'], 'mid', mid, 'platform cells used', len(used), 'house placed', ok_house, {k: REASON.get(k, 0) - _before.get(k, 0) for k in REASON})
        pcell = None
        if used:
            cands = [c for c in used if abs(c[0] - mid[0]) + abs(c[1] - mid[1]) <= 8]
            pcell = min(cands or list(used), key=lambda c: abs(c[0] - mid[0]) + abs(c[1] - mid[1]) - (0.1 if c in used else 0)) if (cands or used) else None
        ymid = station["ys"][len(station["ys"]) // 2]
        placed.append(("platform", mid[0] - 14, mid[1] - 8, mid[0] + 14, mid[1] + 8, mid[0], mid[1], ymid, (pcell or mid)[0], (pcell or mid)[1]))
    sites = []
    for gx in range(tx0 + 6, tx0 + SZ - 6, 3):
        for gz in range(tz0 + 6, tz0 + SZ - 6, 3):
            x, z = gx + rng.randint(-1, 1), gz + rng.randint(-1, 1)
            if math.hypot(x - cx, z - cz) <= R * cfg["reach"] + 2: sites.append((x, z))
    sites.sort(key=lambda p: 0.55 * math.hypot(p[0] - cx, p[1] - cz) + 1.0 * nearest(p[0], p[1])[1] + rng.uniform(-3, 3))     # ribbon development along the streets first
    def try_sites(btype, w, d, ext, style, order, limit=400):
        for P in order[:limit]:
            if place_at(btype, w, d, ext, P, style): return True
        return False
    # ---- anchors
    if kind == "village": try_sites("church", 7, 11, 7, "stone", sites)
    if kind == "town": try_sites("church", 9, 15, 7, "stone", sites); try_sites("hall", 11, 9, 3, "stone", sites)
    if kind in ("village", "town"): try_sites("windmill", 5, 5, 3, "timber", sites[::-1])
    # ---- ordinary lots
    count = 0
    for P in sites:
        if count >= cfg["n"]: break
        t = math.hypot(P[0] - cx, P[1] - cz) / (R * cfg["reach"]); r = rng.random()
        if kind == "hamlet": cand = ("cottage", rng.randint(6, 7), rng.randint(6, 7), 3)
        elif kind == "village":
            if t < 0.4: cand = ("house", rng.randint(7, 9), rng.randint(7, 9), 3) if r < 0.85 else ("stall", 4, 3, 2)
            elif t < 0.8: cand = ("house", rng.randint(7, 9), rng.randint(7, 9), 3) if r < 0.75 else ("barn", 9, 13, 3)
            else: cand = ("barn", 9, 13, 3) if r < 0.35 else ("cottage", 7, 7, 3)
        else:
            if t < 0.3: cand = ("tall3" if r < 0.4 else "tall", rng.randint(8, 10), rng.randint(8, 9), 3)
            elif t < 0.7: cand = ("tall", rng.randint(8, 10), rng.randint(8, 9), 3) if r < 0.6 else ("house", rng.randint(8, 10), rng.randint(8, 9), 3)
            else: cand = ("house", rng.randint(8, 10), rng.randint(7, 9), 3) if r < 0.7 else ("barn", 9, 13, 3)
        if place_at(cand[0], cand[1], cand[2], cand[3], P, rng.choice(HOUSE_STYLES)): count += 1
    if kind in ("hamlet", "village"): try_sites("well", 3, 3, 1, "timber", sites, 400)
    # ---- lamp posts along the street near the centre
    for i in range(0, len(scells), 9):
        c = scells[i]
        if math.hypot(c[0] - cx, c[1] - cz) > R * 1.1 or kind == "hamlet": continue
        for dx, dz in ((4, 0), (-4, 0), (0, 4), (0, -4)):
            q = (c[0] + dx, c[1] + dz)
            if q in occ or not inside(q[0], q[1], 3) or E(*q) != 0: continue
            lx, lz = q[0] - tx0, q[1] - tz0
            st.fill(lx, 0, lz, lx, G - 1, lz, "dirt"); st.set(lx, G, lz, "polished_andesite"); st.fill(lx, G + 1, lz, lx, G + 4, lz, "oak_fence"); st.set(lx, G + 5, lz, "lantern"); occ.add(q); break
    # ---- fields at the edge
    if kind in ("village", "town"):
        nf = 0
        for k in range(160):
            a = rng.random() * 2 * math.pi; rr_ = R * (0.7 + 0.6 * rng.random())
            fx, fz = int(cx + math.cos(a) * rr_), int(cz + math.sin(a) * rr_); w, d = 9, 13
            if rng.random() < 0.5: w, d = d, w
            cells = [(x, z) for x in range(fx - 1, fx + w + 1) for z in range(fz - 1, fz + d + 1)]
            if any((not inside(c[0], c[1])) or c in occ or E(*c) != 0 for c in cells): continue
            for c in cells: occ.add(c)
            lx, lz = fx - tx0, fz - tz0
            for x in range(w):
                for z in range(d): st.fill(lx + x, 0, lz + z, lx + x, G - 1, lz + z, "dirt"); st.fill(lx + x, G + 1, lz + z, lx + x, HEIGHT - 1, lz + z, "air")
            bldg2.field(st, lx, lz, w, d, G, rng.choice(["wheat", "carrots", "potatoes"]), rng)
            placed.append(("field", fx, fz, fx + w, fz + d, fx, fz, 63, fx, fz)); nf += 1
            if nf >= (3 if kind == "village" else 5): break
    # ---- scattered trees
    for _ in range(int(R * R * 0.1)):
        x, z = cx + rng.randint(-int(R * 1.4), int(R * 1.4)), cz + rng.randint(-int(R * 1.4), int(R * 1.4))
        if (x, z) in occ or not inside(x, z, 3) or E(x, z) != 0: continue
        if any((x + dx, z + dz) in occ for dx in (-2, 0, 2) for dz in (-2, 0, 2)): continue
        lx, lz = x - tx0, z - tz0; h = rng.randint(4, 6)
        st.set(lx, G, lz, "grass_block"); st.fill(lx, G + 1, lz, lx, G + h, lz, "oak_log")
        for dy, r in ((h - 1, 2), (h, 2), (h + 1, 1)):
            st.fill(lx - r, G + dy, lz - r + (1 if r == 2 else 0), lx + r, G + dy, lz + r - (1 if r == 2 else 0), 'oak_leaves ["persistent_bit"=true]')
            if r == 2: st.fill(lx - r + 1, G + dy, lz - r, lx + r - 1, G + dy, lz + r, 'oak_leaves ["persistent_bit"=true]')
        st.set(lx, G + h, lz, "oak_log"); occ.add((x, z))
    used = 0
    for y in range(HEIGHT - 1, -1, -1):
        if any(st.cells[st.idx(x, y, z)] > 0 for x in range(SZ) for z in range(SZ)): used = y; break
    try:
        from PIL import Image
        S = 5; im = Image.new("RGB", (SZ * S, SZ * S), (120, 170, 95)); px = im.load()
        def col(nm):
            for k, c in (("water", (60, 110, 200)), ("sea_lantern", (255, 250, 200)), ("glass", (150, 200, 230)), ("grass", (95, 160, 75)), ("leaves", (40, 110, 45)), ("log", (110, 80, 50)),
                         ("quartz", (235, 230, 225)), ("brick", (170, 90, 70)), ("stone", (150, 150, 150)), ("andesite", (165, 165, 170)), ("terracotta", (190, 110, 60)),
                         ("concrete", (200, 200, 205)), ("planks", (150, 110, 70)), ("wool", (200, 60, 60)), ("path", (170, 140, 90)), ("dirt", (130, 95, 60)), ("gravel", (130, 130, 130)),
                         ("farmland", (100, 70, 40)), ("wheat", (200, 190, 80)), ("carrot", (220, 140, 60)), ("potato", (180, 160, 90)), ("hay", (220, 190, 70)), ("stairs", (150, 90, 60)),
                         ("slab", (160, 100, 70)), ("fence", (120, 90, 60)), ("lantern", (255, 220, 120))):
                if k in nm: return c
            return (200, 100, 200)
        for x in range(SZ):
            for z in range(SZ):
                for y in range(HEIGHT - 1, -1, -1):
                    i = st.cells[st.idx(x, y, z)]
                    if i > 0 and st.palette[i][0] != "minecraft:air":
                        c = col(st.palette[i][0]); sh = min(1.15, 0.7 + (y - 6) * 0.03); c = tuple(min(255, int(v * sh)) for v in c)
                        for dx in range(S):
                            for dz in range(S): px[x * S + dx, z * S + dz] = c
                        break
                else:
                    wx, wz = tx0 + x, tz0 + z
                    if (wx, wz) in roads:
                        for dx in range(S):
                            for dz in range(S): px[x * S + dx, z * S + dz] = (95, 95, 100) if roads[(wx, wz)][2] == 0 else (200, 40, 40)
        im.save(os.path.join(outdir, "preview_" + name.lower().replace(" ", "_") + ".png"))
    except Exception as ex:
        print("preview failed:", ex)
    pieces = []
    for pi_ in range(0, SZ, 64):
        for pj_ in range(0, SZ, 64):
            wx, wz = min(64, SZ - pi_), min(64, SZ - pj_)
            sub = Struct(wx, used + 2, wz); sub.palette = st.palette; sub.pidx = st.pidx; any_ = False
            for x in range(wx):
                for z in range(wz):
                    for y in range(used + 2):
                        v = st.cells[st.idx(pi_ + x, y, pj_ + z)]; sub.cells[sub.idx(x, y, z)] = v
                        if v >= 0: any_ = True
            if not any_: continue
            sname = "set_" + name.lower().replace(" ", "_") + (f"_{pi_ // 64}{pj_ // 64}" if SZ > 64 else "")
            sub.save(os.path.join(outdir, "structures", "cw", sname + ".mcstructure")); pieces.append((sname, (tx0 + pi_, gy - G, tz0 + pj_)))
    for x in range(SZ):                                                      # remember every column this settlement draws in (+1 margin) for the settlements generated after it
        for z in range(SZ):
            if any(st.cells[st.idx(x, y, z)] >= 0 for y in range(used + 2)):
                for dx in (-1, 0, 1):
                    for dz in (-1, 0, 1): OTHER.add((tx0 + x + dx, tz0 + z + dz))
    return pieces, len(placed), placed, (tx0, tz0, SZ)

if __name__ == "__main__":
    out = sys.argv[1]; want = {a.lower() for a in sys.argv[2:]}
    os.makedirs(os.path.join(out, "structures", "cw"), exist_ok=True)
    cmds = []; allp = {}
    from collections import Counter
    for s in W.SETTLEMENTS:
        if s[3] not in CFG: continue
        if want and s[0].lower() not in want: continue
        rng = random.Random(sum(ord(c) * (i + 1) for i, c in enumerate(s[0])))
        REASON.clear()
        pieces, n, placed, box = build_settlement(s, out, rng)
        for sname, (ox, oy, oz) in pieces: cmds.append(f"structure load cw:{sname} {ox} {oy} {oz}")
        allp[s[0]] = (placed, box)
        print(f"{s[0]:12s} {s[3]:8s} r{s[4]:2d}: {n:3d} items {dict(Counter(p[0] for p in placed))} | rejected {REASON}")
    open(os.path.join(out, "place_cmds.txt"), "w").write("\n".join(cmds) + "\n")
    json.dump({k: dict(placed=v[0], box=v[1]) for k, v in allp.items()}, open(os.path.join(out, "placed.json"), "w"))
    json.dump(sorted(OTHER), open(os.path.join(out, "occupied.json"), "w"))                    # every column any settlement draws in (+1 margin): later city builders keep clear of it
