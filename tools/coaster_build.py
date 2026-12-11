#!/usr/bin/env python3
"""Leviathan coaster (Pier 63): builds the TRACK (rails, ties, spine, chain lift, lattice towers, lights) and the boarding STATION into a Scene, from the path in coaster_path.py.
boardwalk_build.coaster()/station() call into this module (the rest of Pier 63 is built by boardwalk_build itself).
Principle: every block that belongs to the track is placed under the LOWER ENVELOPE of the car swath, i.e. its top is never higher than the lowest car point above that block column
(the swath is computed from the real car cubes + the same pose maths as coaster.js, including pitch and bank), and it never replaces an existing block.  tools/coaster_clearance.py then re-checks everything
from scratch with oriented boxes, for every 0.25 block of path and all 5 cars.
Block roles:  rail (white quartz, red concrete on the brake run, slabs = half steps)  |  slot between the rails (air; chain on the lift hill; red spine with glowing sea lanterns below)  |  ties (gray, every 2 blocks)
              |  towers: two light-gray legs 2 blocks outside the rails with iron-bar lattice, glowing sea lanterns in the legs."""
import math, os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import coaster_path as CP

DECK = 65
ROLES = {}                                                  # (x,y,z) -> role (read by coaster_clearance.py)
LAST = {}                                                   # statistics of the last build
RAIL, RAIL_SLAB, BRAKE_RAIL = "quartz_block", 'quartz_slab ["minecraft:vertical_half"="bottom"]', "red_concrete"
SPINE, TIE, LEG, BAR, LIGHT = "red_concrete", "gray_concrete", "light_gray_concrete", "iron_bars", "sea_lantern"
REPLACEABLE = ("lantern", "spruce_fence", "cobblestone_wall")
AIRISH = ("void", "air", "minecraft:air", "water", "minecraft:water")
_bed = None

def seabed(x, z):
    """natural sea-bed top under (x,z) from the live scans (tools/pier_seabed.json), min over the 3x3 neighbourhood (pile holes read low = legs just go deeper)"""
    global _bed
    if _bed is None:
        _bed = json.load(open(os.path.join(HERE, "pier_seabed.json")))
    v = 27
    best = None
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            i, j = x + dx - _bed["x1"], z + dz - _bed["z1"]
            if 0 <= i < _bed["nx"] and 0 <= j < _bed["nz"]:
                b = _bed["bed"][j][i]; best = b if best is None else min(best, b)
    return best if best is not None else v

def car_cubes():
    g = json.load(open(os.path.join(HERE, "cw_trains_RP/models/entity/cw_coaster_car.geo.json")))["minecraft:geometry"][0]
    out = []
    for b in g["bones"]:
        for c in b.get("cubes", []):
            o, s = c["origin"], c["size"]; out.append(((o[0] / 16, o[1] / 16, o[2] / 16), (s[0] / 16, s[1] / 16, s[2] / 16)))
    return out

def swath(trk, sc, ds=0.1, margin=0.09, res=0.1):
    """lower envelope env[x,z] (min y of any car point over that block column, inf = never) and the 3D swath occupancy (x,y,z) of the single car over the whole loop.
    One car swept over the whole closed loop = the union of what the 5-car train covers."""
    cubes = car_cubes(); pl = []
    for (o, sz) in cubes:
        n = [max(2, int(math.ceil((sz[i] + 2 * margin) / res)) + 1) for i in range(3)]
        xs = np.linspace(o[0] - margin, o[0] + sz[0] + margin, n[0]); ys = np.linspace(o[1] - margin, o[1] + sz[1] + margin, n[1]); zs = np.linspace(o[2] - margin, o[2] + sz[2] + margin, n[2])
        g = np.stack(np.meshgrid(xs, ys, zs, indexing="ij"), -1).reshape(-1, 3); pl.append(g)
    P = np.concatenate(pl)                                                   # (M,3) model x (right), y (up), z (back)
    ox, oy, oz = sc.x1, sc.y0, sc.z1; nx, ny, nz = sc.x2 - sc.x1 + 1, sc.H, sc.z2 - sc.z1 + 1
    env = np.full((nx, nz), np.inf); occ = np.zeros((nx, ny, nz), bool)
    s = 0.0
    while s < trk.L:
        pos, Rt, U, F = trk.basis(s)
        W = np.array(pos)[None, :] + P[:, 0:1] * np.array(Rt)[None, :] + P[:, 1:2] * np.array(U)[None, :] + P[:, 2:3] * (-np.array(F))[None, :]
        ix = np.floor(W[:, 0]).astype(int) - ox; iy = np.floor(W[:, 1]).astype(int) - oy; iz = np.floor(W[:, 2]).astype(int) - oz
        ok = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny) & (iz >= 0) & (iz < nz)
        np.minimum.at(env, (ix[ok], iz[ok]), W[ok, 1]); occ[ix[ok], iy[ok], iz[ok]] = True
        s += ds
    return env, occ, (ox, oy, oz)

def bres(a, b):
    """cells on the straight line a->b (inclusive), 4-connected"""
    (x0, z0), (x1, z1) = a, b; cells = [(x0, z0)]
    dx, dz = x1 - x0, z1 - z0; n = max(abs(dx), abs(dz))
    last = (x0, z0)
    for k in range(1, 2 * n + 1):
        c = (round(x0 + dx * k / (2 * n) + 1e-9), round(z0 + dz * k / (2 * n) + 1e-9))
        if c != last:
            if c[0] != last[0] and c[1] != last[1]: cells.append((c[0], last[1]))
            cells.append(c); last = c
    return cells

def coaster(sc, data, keep_out=None, rng=None):
    """-> (number of placed blocks, keep-out conflicts)"""
    ROLES.clear(); LAST.clear()
    trk = CP.Track(data); N = trk.N; st = trk.step
    env, occ, (ox, oy, oz) = swath(trk, sc)
    placed = {}; blocked = []; replaced = []
    def free(x, y, z):
        if (x, y, z) in placed: return False
        return sc.get(x, y, z) in AIRISH
    def fits(x, y, z, h=1.0):
        """block cell (x,y,z) of height h (bottom-aligned) lies entirely under the swath envelope of its column"""
        if not (sc.x1 <= x <= sc.x2 and sc.z1 <= z <= sc.z2): return False
        e = env[x - ox, z - oz]
        return e == np.inf or y + h <= e + 0.02
    def put(x, y, z, b, role, h=1.0, force=False):
        if not (sc.x1 <= x <= sc.x2 and sc.z1 <= z <= sc.z2 and sc.y0 <= y <= sc.y1): return False
        if (x, y, z) in placed: return False
        if not free(x, y, z) and not force:
            old = sc.get(x, y, z).replace("minecraft:", "")
            if old in REPLACEABLE and role in ("rail", "spine", "tie", "chain"): replaced.append((x, y, z, old))                 # pier lamp posts / lanterns / bollards in the way of the low track: the track takes the cell
            else: blocked.append((x, y, z, b, old)); return False
        if not fits(x, y, z, h): blocked.append((x, y, z, b, "swath")); return False
        placed[(x, y, z)] = b; ROLES[(x, y, z)] = role; return True
    def cell(px, pz): return (int(math.floor(px)), int(math.floor(pz)))
    lift0, lift1 = data["sections"]["lift"]; brake0 = data["sections"]["brake"][0]
    # ---- frames: fine samples (every 0.25) of the path -> centre, right normal, 3 lateral cells
    fr = []
    ns = int(trk.L / 0.25)
    for j in range(ns):
        s = j * 0.25; pos, Rt, U, F = trk.basis(s)
        h = math.hypot(F[0], F[2]); fx, fz = F[0] / h, F[2] / h; nxr, nzr = -fz, fx            # right normal (horizontal)
        fr.append((s, pos, (fx, fz), (nxr, nzr)))
    def lift_s(s): return lift0 * st <= s <= lift1 * st
    def brake_s(s): return s >= brake0 * st
    # ---- rails: per side the top of every visited cell = min over visits of floor_half(envelope)
    rail_top = {}; rail_seq = {1: [], -1: []}; centre_seq = []; rail_s = {}; rail_x = {}
    for (s, pos, f, n) in fr:
        for side in (1, -1):
            c = cell(pos[0] + side * 1.0 * n[0], pos[2] + side * 1.0 * n[1]); e = env[c[0] - ox, c[1] - oz]
            top = math.floor(2 * (e + 0.02)) / 2.0 if e != np.inf else None
            if top is None: continue
            rail_top[c] = min(rail_top.get(c, 1e9), top); rail_s.setdefault(c, s); rail_x.setdefault(c, pos[0])
            if not rail_seq[side] or rail_seq[side][-1] != c: rail_seq[side].append(c)
        c0 = cell(pos[0], pos[2])
        if not centre_seq or centre_seq[-1][0] != c0: centre_seq.append((c0, s))
    # ---- place rail columns: top block (slab on half steps) + risers down to the lower neighbour (so steep stairs have no gaps)
    for side in (1, -1):
        seq = rail_seq[side]; Ls = len(seq)
        for k, c in enumerate(seq):
            T = rail_top[c]; low = min(T, rail_top[seq[(k - 1) % Ls]], rail_top[seq[(k + 1) % Ls]])
            ytop = int(math.floor(T)); half = (T - ytop) > 0.25                                  # half step: slab at y=ytop on a full block below
            col_top_full = ytop - 1
            bottom = int(math.floor(low)) - 1 if low < T else col_top_full                          # riser down to the lower neighbour so steep stair-steps have no gaps
            brake = brake_s(rail_s[c]) and rail_x[c] < -74.5                                    # red rails on the brake run before the station platform (white inside the station)
            for y in range(bottom, col_top_full + 1): put(c[0], y, c[1], BRAKE_RAIL if brake else RAIL, "rail")
            if half: put(c[0], ytop, c[1], 'red_nether_brick_slab ["minecraft:vertical_half"="bottom"]' if brake else RAIL_SLAB, "rail", h=0.5)
    # ---- slot (air) + spine + chain: centre cells
    spine_y = {}
    for (c0, s) in centre_seq:
        pos, Rt, U, F = trk.basis(s)
        # lowest adjacent rail top
        tl = []
        for side in (1, -1):
            h = math.hypot(F[0], F[2]); fx, fz = F[0] / h, F[2] / h
            cc = cell(pos[0] + side * (-fz), pos[2] + side * fx); tl.append(rail_top.get(cc))
        tl = [t for t in tl if t is not None]
        if not tl: continue
        mt = min(tl); y_s = int(math.floor(mt)) - 2
        e = env[c0[0] - ox, c0[1] - oz]
        if e != np.inf: y_s = min(y_s, int(math.floor(e - 1e-6)) - 1)
        spine_y[c0] = min(spine_y.get(c0, 1e9), y_s)
    for q, (c0, s) in enumerate(centre_seq):
        if c0 not in spine_y: continue
        ys = spine_y[c0]
        light = (q % 14 == 7) and not lift_s(s)
        put(c0[0], ys, c0[1], LIGHT if light else SPINE, "light" if light else "spine")
        if lift_s(s):
            pos, Rt, U, F = trk.basis(s); axis = "x" if abs(F[0]) >= abs(F[2]) else "z"
            put(c0[0], ys + 1, c0[1], f'chain ["pillar_axis"="{axis}"]', "chain")
    # ---- ties every 2 blocks of path: across the three lateral cells, at the spine level (under the rails)
    tie_cells = set()
    for (s, pos, f, n) in fr:
        if abs(s / 2.0 - round(s / 2.0)) > 1e-6: continue
        cs = [cell(pos[0] + k * n[0], pos[2] + k * n[1]) for k in (-1, 0, 1)]
        if cs[1] not in spine_y: continue
        y = spine_y[cs[1]]
        for k, c in zip((-1, 1), (cs[0], cs[2])):
            if c in rail_top and y + 1 <= rail_top[c]: put(c[0], y, c[1], TIE, "tie"); tie_cells.add((c[0], y, c[1]))
    # ---- towers: legs 2 blocks outside the rails every ~8 blocks; skipped where the platform/pier already carries the track
    def column_free(x, y0, y1, z):
        return all(free(x, y, z) and fits(x, y, z) for y in range(y0, y1 + 1))
    def base_of(x, z, ytop):
        for y in range(ytop, sc.y0, -1):
            n = sc.get(x, y, z)
            if n not in AIRISH: return y + 1                                                  # something solid (deck planks) below: stand on it
        return seabed(x, z)                                                                   # in the water: down to the sea bed (a block into it)
    towers = []; skipped = 0; why = {}
    TS = 8.0; nt = int(trk.L / TS)
    st_x = (-76.0, -44.0)
    for ti in range(nt):
        placed_t = False
        for off in [0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7, 8, -8]:
            s = ti * TS + off * 0.5
            pos, Rt, U, F = trk.basis(s)
            if brake_s(s) and st_x[0] <= pos[0] <= st_x[1]: placed_t = True; break
            if st_x[0] <= pos[0] <= st_x[1] and 123 <= pos[2] <= 134: placed_t = True; break          # station: carried by the platform
            h = math.hypot(F[0], F[2]); fx, fz = F[0] / h, F[2] / h; n = (-fz, fx)
            c_l = cell(pos[0] - 2.0 * n[0], pos[2] - 2.0 * n[1]); c_r = cell(pos[0] + 2.0 * n[0], pos[2] + 2.0 * n[1]); c_0 = cell(pos[0], pos[2])
            if c_0 not in spine_y: why['nospine'] = why.get('nospine', 0) + 1; continue
            yb = spine_y[c_0]                                                                     # beam level = spine level
            row = bres(c_l, c_r)
            ok = True; bases = {}
            for c in (c_l, c_r):
                bs = base_of(c[0], c[1], yb)
                if yb - bs < 0: ok = False; why['low'] = why.get('low', 0) + 1; break
                bases[c] = bs
                if not column_free(c[0], bs, yb, c[1]): ok = False; why['col'] = why.get('col', 0) + 1; break
            if not ok: continue
            if not all(((c[0], yb, c[1]) in placed) or (free(c[0], yb, c[1]) and fits(c[0], yb, c[1])) for c in row): why['row'] = why.get('row', 0) + 1; continue
            # build
            hmax = max(yb - bases[c_l], yb - bases[c_r])
            for c in (c_l, c_r):
                for y in range(bases[c], yb + 1):
                    b = LIGHT if ((y - bases[c]) % 9 == 5 and y < yb - 1 and yb - bases[c] > 9) else LEG
                    put(c[0], y, c[1], b, "tower-light" if b == LIGHT else "tower")
            for c in row[1:-1]:
                if (c[0], yb, c[1]) not in placed: put(c[0], yb, c[1], SPINE, "beam")
            y0 = yb - 4; j = 0
            while y0 - 3 >= min(bases.values()) + 3 and len(row) >= 3:
                for c in row[1:-1]: put(c[0], y0, c[1], BAR, "lattice")
                inner = row[1:-1]
                if len(inner) >= 3:
                    diag = inner if j % 2 == 0 else inner[::-1]
                    for q, c in enumerate(diag[:3]): put(c[0], y0 + 1 + q, c[1], BAR, "lattice")
                y0 -= 4; j += 1
            towers.append((round(s, 1), c_l, c_r, hmax)); placed_t = True; break
        if not placed_t: skipped += 1
    # ---- commit
    n_new = 0
    for (x, y, z), b in placed.items():
        sc.set(x, y, z, b); n_new += 1
    # slot cells stay explicit air above the spine (clears old blocks on re-placement)
    for (c0, s) in centre_seq:
        if c0 in spine_y:
            y = spine_y[c0] + 1
            if (c0[0], y, c0[1]) not in placed and sc.get(c0[0], y, c0[1]) in AIRISH: sc.set(c0[0], y, c0[1], "air")
    LAST.update(blocks=n_new, towers=len(towers), towers_skipped=skipped, blocked=len(blocked), blocked_list=blocked[:20], replaced=replaced, rail_cells=len(rail_top), spine_cells=len(spine_y))
    print("  tower rejects:", why)
    print("  replaced pier furniture:", replaced)
    print(f"  coaster: {n_new} blocks, {len(towers)} towers ({skipped} sites skipped), {len(blocked)} placements blocked by existing blocks/swath {blocked[:6]}")
    conflicts = []
    if keep_out:
        for (x, y, z) in placed:
            for (bx1, by1, bz1, bx2, by2, bz2, name) in keep_out:
                if bx1 <= x <= bx2 and by1 <= y <= by2 and bz1 <= z <= bz2: conflicts.append((name, x, y, z))
    return n_new, conflicts

# ---------------------------------------------------------------------------------------------------------------- station
def station(sc, rng=None):
    """boarding station over the main pier: raised platform (stand on y70) both sides of the track corridor z127..129, canopy roof, queue rails, stairs up from the pier, lights.  The rails/slot/spine of the
    corridor are placed by coaster(); nothing is placed here inside z127..129 except the lamp posts of the pier that stood in the corridor being removed."""
    x1, x2, z1, z2 = -72, -46, 124, 133
    def sset(x, y, z, b): sc.set(x, y, z, b)
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if 127 <= z <= 129: continue
            edge = z in (126, 130)
            sset(x, 69, z, "yellow_concrete" if edge else ("smooth_stone" if (x + z) % 2 else "polished_andesite"))
        for z in (125, 131): sc.fill(x, 70, z, x, 73, z, "air")
    for x in range(x1 + 2, x2, 4):
        for z in (126, 130): sset(x, 69, z, "sea_lantern")                                                              # edge lights flush with the platform (never inside the car swath)
    for x in range(x1, x2 + 1):                                                                                          # queue rails: spruce fence along both outer edges, gaps at the stairs
        for z in (z1, z2):
            if z == z2 and -62 <= x <= -58: continue
            sc.fill(x, 70, z, x, 70, z, "spruce_fence")
    for x in (x1 + 1, x1 + 8, x1 + 17, x2 - 1):
        for z in (z1, z2): sc.fill(x, 66, z, x, 73, z, "white_concrete")
    for x in range(x1 - 1, x2 + 2):                                                                                      # canopy roof: striped wool, quartz slab trim, overhanging 1 block
        for z in range(z1 - 1, z2 + 2): sset(x, 74, z, "red_wool" if ((x - x1) // 2) % 2 else "white_wool")
        for z in (z1 - 2, z2 + 2): sset(x, 74, z, 'quartz_slab ["minecraft:vertical_half"="bottom"]')
    for x in range(x1 + 3, x2, 6):
        for z in (125, 131): sset(x, 73, z, 'lantern ["hanging"=true]')                                                  # over the platforms, not over the track corridor
    # stairs from the pier (south side, x -61..-59) up to the platform: 4 steps climbing north from y66 at z137 to y69 at z134
    from bldg import stair
    for i in range(4):
        for x in (-61, -60, -59):
            sc.set(x, DECK + 1 + i, 137 - i, stair("spruce", "N"))
            if i: sc.fill(x, DECK + 1, 137 - i, x, DECK + i, 137 - i, "spruce_planks")
    for x in (-62, -58):
        for i in range(4): sc.set(x, DECK + 2 + i, 137 - i, "spruce_fence")
    # marquee over the south face: LEVIATHAN in 3x5 block letters on a black board (red letters), sea lantern frame
    FONT = {"L": ["1..", "1..", "1..", "1..", "111"], "E": ["111", "1..", "11.", "1..", "111"], "V": ["1.1", "1.1", "1.1", "1.1", ".1."], "I": ["1", "1", "1", "1", "1"],
            "A": [".1.", "1.1", "111", "1.1", "1.1"], "T": ["111", ".1.", ".1.", ".1.", ".1."], "H": ["1.1", "1.1", "111", "1.1", "1.1"], "N": ["1.1", "111", "111", "111", "1.1"]}
    word = "LEVIATHAN"; wid = sum(len(FONT[c][0]) for c in word) + len(word) - 1
    xs = -59 - wid // 2
    for zz, flip in ((z2 + 1, False), (z1 - 1, True)):
        sc.fill(xs - 2, 75, zz, xs + wid + 1, 81, zz, "black_concrete")
        for x in range(xs - 2, xs + wid + 2):
            sset(x, 75, zz, "sea_lantern") if x % 3 == 0 else None; sset(x, 81, zz, "sea_lantern") if x % 3 == 0 else None
        cx = xs
        for ch in word:
            g = FONT[ch]
            for r, rowp in enumerate(g):
                for c, v in enumerate(rowp):
                    if v == "1":
                        x = cx + c if not flip else xs + wid - 1 - (cx - xs + c)
                        sset(x, 79 - r, zz, "red_concrete")
            cx += len(g[0]) + 1
    return (x1, x2, z1, z2)

def write_data(path, data):
    """scripts/coaster_data.js for the add-on: closed loop of `n` samples every `step` blocks (car origin), speed profile, time table (t[n] = full lap back to the stop), bank, sections"""
    n = data["n"]
    js = dict(step=round(data["step"], 6), spacing=CP.SPACING, ncars=CP.NCARS, n=n,
              pts=[[round(p[0], 3), round(p[1], 3), round(p[2], 3)] for p in data["pts"]], v=[round(x, 2) for x in data["v"]], t=[round(x, 3) for x in data["t"]],
              roll=[round(r, 2) for r in data["roll"]], lift=list(data["sections"]["lift"]), brake=list(data["sections"]["brake"]), station=[-72, -46, 124, 133], stop=[CP.STOP[0], 128.5])
    open(path, "w").write("// generated by tools/boardwalk_build.py -> coaster_build.write_data (tools/coaster_path.py); do not edit\nexport const COASTER = " + json.dumps(js, separators=(",", ":")) + ";\n")
