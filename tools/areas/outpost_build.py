#!/usr/bin/env python3
"""Galaxy Outpost: a desert spaceport with domed houses, a cantina, a docking bay with a freighter you can board, star fighters, a walking machine and a crashed star cruiser (own names and designs).
usage: PYTHONPATH=tools/pylibs python3 tools/areas/outpost_build.py [preview]   -> out/outpost_BP, out/outpost_place_cmds.txt"""
from kit import *
sys.path.insert(0, HERE + "/../neon"); from designs import screen, lift, AD
OUT = HERE + "/out/outpost_BP"; shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
g = Ground(HERE + "/data/hmap_desert.txt"); S = Scene(770, 452, 880, 560, 50, 110); T = Site(S, g, 21); rng = T.rng; CX, CZ, G = 820, 510, 68
P = lambda u, y, v, b: S.set(CX + u, G + y, CZ + v, b)
F = lambda u1, y1, v1, u2, y2, v2, b: S.fill(CX + u1, G + y1, CZ + v1, CX + u2, G + y2, CZ + v2, b)
goals = {}; SANDY = ["smooth_sandstone"] * 6 + ["cut_sandstone", "sandstone"]; HULL = ["light_gray_concrete"] * 5 + ["gray_concrete", "white_concrete", "polished_andesite"]
T.pad(lambda x, z: math.hypot(x - CX, z - CZ) - 37, (CX - 48, CZ - 48, CX + 48, CZ + 48), G, 10, lambda x, z: rng.choice(["sand"] * 7 + ["sandstone", "smooth_sandstone", "coarse_dirt"]) if math.hypot(x - CX, z - CZ) < 38 else "sand", "sandstone")
def road(pts, w=2):
    for x, z in line([(CX + a, CZ + b) for a, b in pts], .5):
        for a in range(-w, w + 1):
            for b in range(-w, w + 1):
                if a * a + b * b <= w * w + 1: S.set(round(x) + a, G, round(z) + b, rng.choice(["smooth_sandstone", "smooth_sandstone", "cut_sandstone", "gravel"]))
road([(0, 38), (0, -24)], 3); road([(-30, 2), (34, 2)], 2); road([(0, -10), (-10, -10)]); road([(0, -12), (8, -14)]); road([(0, 20), (12, 20)]); road([(0, 22), (-14, 22)])
def dome(u, v, r, d, name, floor="smooth_sandstone", wall=2):           # round house: straight wall, then a dome; door towards d
    for a in range(-r, r + 1):
        for b in range(-r, r + 1):
            q = math.hypot(a, b)
            if q > r + .4: continue
            P(u + a, 0, v + b, floor)
            for y in range(1, wall + r + 1):
                k = math.hypot(q, max(0, y - wall) * 1.15); P(u + a, y, v + b, rng.choice(SANDY) if r - .65 < k <= r + .4 else "air") if k <= r + .4 else None
    dx, dz = DXZ[d]
    for k in range(r - 1, r + 2):
        for s in (-1, 0, 1):
            for y in (1, 2, 3): P(u + dx * k + dz * s, y, v + dz * k + dx * s, "air")
        if k == r + 1:
            for s in (-2, 2): F(u + dx * k + dz * s, 1, v + dz * k + dx * s, u + dx * k + dz * s, 3, v + dz * k + dx * s, "cut_sandstone")
            for s in range(-2, 3): P(u + dx * k + dz * s, 4, v + dz * k + dx * s, "cut_sandstone")
    P(u, wall + r - 2, v, "glowstone" if r < 7 else "sea_lantern"); goals[name] = (CX + u + dx * (r - 2), G + 1, CZ + v + dz * (r - 2))
# ---- cantina
dome(-17, -12, 9, "E", "cantina", "brown_terracotta", 3)
for a in range(-3, 4):
    for b in range(-3, 4):
        if 2.4 < math.hypot(a, b) < 3.6 and not (b == 0 and a > 0): P(-18 + a, 1, -12 + b, "polished_blackstone"); P(-18 + a, 2, -12 + b, "smooth_stone_slab") if (a + b) % 2 else None
F(-18, 1, -12, -18, 2, -12, "barrel"); P(-18, 3, -12, "brewing_stand"); P(-24, 1, -12, "jukebox"); [P(-24, 1, -12 + s, "noteblock") for s in (-1, 1)]
for a, b, c in ((-5, -5, "cyan_wool"), (-5, 5, "purple_wool"), (2, -6, "cyan_wool"), (2, 6, "purple_wool")): P(-17 + a, 1, -12 + b, c); P(-17 + a + 1, 1, -12 + b, "dark_oak_fence"); P(-17 + a + 1, 2, -12 + b, "brown_carpet"); P(-17 + a + 2, 1, -12 + b, c)
for a, b in ((-6, 0), (0, -7), (0, 7)): P(-17 + a, 4, -12 + b, "neon:purple" if a else "neon:cyan")
# ---- houses
for u, v, r, d, n in ((-14, 11, 5, "N", "house 1"), (-25, 9, 4, "N", "house 2"), (11, 10, 5, "N", "house 3"), (22, 9, 4, "N", "house 4"), (-9, -27, 5, "E", "workshop"), (-27, 25, 5, "N", "house 5")):
    dome(u, v, r, d, n); P(u - r + 2, 1, v, "barrel"); P(u + r - 2, 1, v + 1, "crafting_table" if n == "workshop" else "cyan_wool"); P(u, 1, v + r - 2 if d == "N" else v - r + 2, "chest [\"minecraft:cardinal_direction\"=\"north\"]" if d == "N" else "furnace")
# ---- docking bay 63: ring wall, open top, freighter on landing legs with a boarding ramp
BU, BV, BR = 20, -17, 14
for a in range(-BR - 1, BR + 2):
    for b in range(-BR - 1, BR + 2):
        q = math.hypot(a, b)
        if q <= BR + .5: P(BU + a, 0, BV + b, "smooth_stone" if q < BR - 1 and int(q) % 4 else "gray_concrete"); F(BU + a, 1, BV + b, BU + a, 16, BV + b, "air")
        if BR - 1 < q <= BR + .5: F(BU + a, 1, BV + b, BU + a, 5, BV + b, rng.choice(SANDY)); P(BU + a, 6, BV + b, "smooth_sandstone_slab")
for k in range(0, 12):                                                            # gate towards the main street
    a = math.atan2(3, -12); [F(BU + round(math.cos(a) * (BR - 1.5 + q)) + s, 1, BV + round(math.sin(a) * (BR - 1.5 + q)) + t, BU + round(math.cos(a) * (BR - 1.5 + q)) + s, 4, BV + round(math.sin(a) * (BR - 1.5 + q)) + t, "air") for q in (0, 1, 2, 3) for s in (0,) for t in (-1, 0, 1)]
for a in range(-9, 10):
    for b in range(-9, 10):
        q = math.hypot(a, b)
        if q > 9.3: continue
        u, v = BU + a, BV + b; P(u, 4, v, "light_gray_concrete" if q < 8.4 else "gray_concrete"); F(u, 5, v, u, 7, v, "air" if q < 8.2 else rng.choice(HULL)); P(u, 8, v, rng.choice(HULL)) if q < 8.9 else None; P(u, 9, v, rng.choice(HULL)) if q < 4.6 else None
for s in (-1, 1): F(BU + s * 3, 4, BV - 15 + 2, BU + s * 4, 7, BV - 9, "light_gray_concrete") if False else F(BU + s * 4 - 1, 5, BV - 12, BU + s * 4 + 1, 7, BV - 8, "light_gray_concrete"); F(BU + s * 4, 6, BV - 12, BU + s * 4, 6, BV - 12, "red_concrete")
F(BU + 8, 5, BV - 3, BU + 11, 7, BV + 1, "gray_concrete"); F(BU + 7, 5, BV - 2, BU + 10, 7, BV, "air"); F(BU + 8, 4, BV - 3, BU + 11, 4, BV + 1, "gray_concrete"); F(BU + 11, 5, BV - 2, BU + 11, 6, BV, "light_blue_stained_glass"); P(BU + 9, 5, BV - 1, stair("quartz", "W")); goals["cockpit"] = (CX + BU + 8, G + 5, CZ + BV)
for a in range(-6, 7): P(BU + a, 6, BV + 9, "neon:cyan") if abs(a) > 1 else None
for a, b in ((-6, -5), (6, -5), (-6, 5), (6, 5)): F(BU + a, 1, BV + b, BU + a, 3, BV + b, "iron_block"); F(BU + a - 1, 1, BV + b, BU + a + 1, 1, BV + b, "gray_concrete")
for i in range(4): F(BU - 1, 4 - i, BV + 5 + i, BU + 1, 4 - i, BV + 5 + i, stair("polished_andesite", "N")); F(BU - 1, 5 - i, BV + 5 + i, BU + 1, 7, BV + 5 + i, "air")           # ramp down to the south
F(BU - 1, 8, BV + 5, BU + 1, 8, BV + 9, "light_gray_concrete")
F(BU - 3, 5, BV - 2, BU - 1, 5, BV - 2, "polished_blackstone"); P(BU - 2, 5, BV, "cyan_wool"); P(BU - 5, 5, BV - 4, "barrel"); P(BU - 4, 5, BV - 5, "barrel"); P(BU + 3, 5, BV - 5, "chest [\"minecraft:cardinal_direction\"=\"south\"]"); [P(BU + a, 8, BV + b, "sea_lantern") for a, b in ((0, 0), (-5, 0), (4, 3), (0, -5))]
goals["freighter"] = (CX + BU, G + 5, CZ + BV + 2); goals["bay"] = (CX + BU - 10, G + 1, CZ + BV + 5)
# ---- star fighters on pads
def fighter(u, v, c):
    for a in range(-6, 7):
        for b in range(-7, 8):
            if math.hypot(a, b) < 7.4: P(u + a, 0, v + b, "gray_concrete" if math.hypot(a, b) < 6.4 else "yellow_concrete")
    F(u, 2, v - 6, u, 2, v + 4, "white_concrete"); F(u - 1, 2, v - 1, u + 1, 3, v + 4, "white_concrete"); F(u, 4, v, u, 4, v + 1, "black_stained_glass"); P(u, 2, v - 7, c); P(u, 4, v + 2, c); F(u, 1, v - 3, u, 1, v - 3, "iron_bars"); F(u, 1, v + 2, u, 1, v + 2, "iron_block")
    for s in (-1, 1):
        for k in range(2, 6): P(u + s * k, 3 + k // 2, v + 3, "white_concrete"); P(u + s * k, 3 + k // 2, v + 4, c); P(u + s * k, 2 - (k > 4), v + 3, "white_concrete") if k < 5 else None
        F(u + s * 5, 5, v - 1, u + s * 5, 5, v + 3, "light_gray_concrete"); P(u + s * 5, 5, v - 2, "end_rod [\"facing_direction\"=2]"); P(u + s * 1, 3, v + 5, "neon:orange")
fighter(16, 26, "red_concrete"); fighter(30, 20 - 2, "blue_concrete") if False else None
# ---- the walker: four legs, body with a hall, ladder in the back leg
WU, WV = -16, 24
for a in (-3, 3):
    for b in (-5, 5): F(WU + a, 1, WV + b, WU + a, 8, WV + b, "light_gray_concrete"); F(WU + a - 1, 1, WV + b - 1, WU + a + 1, 1, WV + b + 1, "gray_concrete"); F(WU + a - 1, 5, WV + b, WU + a + 1, 5, WV + b, "gray_concrete")
F(WU - 4, 9, WV - 7, WU + 4, 14, WV + 7, "light_gray_concrete"); F(WU - 3, 10, WV - 6, WU + 3, 13, WV + 6, "air"); [F(WU + s * 4, 12, WV + k, WU + s * 4, 12, WV + k, "black_stained_glass") for s in (-1, 1) for k in (-4, -2, 0, 2, 4)]
F(WU - 2, 10, WV - 12, WU + 2, 13, WV - 8, "light_gray_concrete"); F(WU - 1, 11, WV - 11, WU + 1, 12, WV - 7, "air"); F(WU - 1, 12, WV - 12, WU + 1, 12, WV - 12, "red_stained_glass"); [F(WU + s, 10, WV - 14, WU + s, 10, WV - 13, "gray_concrete") for s in (-1, 1)]
F(WU - 1, 10, WV - 7, WU + 1, 10, WV - 7, stair("stone_brick", "N")); P(WU, 13, WV, "sea_lantern"); F(WU + 3, 1, WV + 6, WU + 3, 9, WV + 6, 'ladder ["facing_direction"=3]'); F(WU + 3, 9, WV + 5, WU + 3, 9, WV + 5, "light_gray_concrete"); F(WU + 3, 1, WV + 5, WU + 3, 9, WV + 5, "light_gray_concrete"); P(WU + 2, 10, WV + 1, "barrel"); P(WU - 2, 10, WV + 1, "cyan_wool")
# ---- market, antennas, lamps, robots
for k, c in enumerate(("orange", "cyan", "purple", "yellow")):
    v = -20 + k * 6 if k < 2 else 8 + (k - 2) * 6; u = -6 if k % 2 else 6
    if v in (-20, -14) and u > 0: u, v = -6, -19
    for a in (-1, 1):
        for b in (-1, 1): F(u + a, 1, v + b, u + a, 3, v + b, "dark_oak_fence")
    F(u - 1, 4, v - 1, u + 1, 4, v + 1, f"{c}_wool"); F(u, 1, v - 1, u, 1, v + 1, "barrel"); P(u, 2, v, rng.choice(["melon_block", "pumpkin", "amethyst_block"]))
for u, v, h in ((-30, -8, 12), (32, 6, 15), (4, 32, 9), (-22, -26, 10)):
    F(u, 1, v, u, h, v, "iron_block"); F(u, h + 1, v, u, h + 3, v, "iron_bars"); P(u, h + 4, v, "neon:red"); [P(u + a, h - 2, v + b, "end_rod [\"facing_direction\"=%d]" % f) for a, b, f in ((1, 0, 5), (-1, 0, 4), (0, 1, 3), (0, -1, 2))]
for u, v in ((-4, 34), (4, 26), (-4, 16), (4, 6), (-4, -4), (4, -8), (-4, -24), (12, 5), (-12, 5), (26, 5), (-24, 5)): F(u, 1, v, u, 2, v, "sandstone_wall"); P(u, 3, v, "neon:orange" if (u + v) % 3 else "neon:cyan")
def robot(u, v, c):
    P(u, 1, v, "white_concrete"); P(u, 2, v, c); P(u, 3, v, "quartz_block"); P(u, 4, v, "lever") if False else None
for u, v, c in ((3, 12, "blue_concrete"), (-3, 28, "orange_concrete"), (9, -7, "blue_concrete")): robot(u, v, c)
F(-5, 1, 37, -5, 8, 37, "iron_block"); F(5, 1, 37, 5, 8, 37, "iron_block"); F(-5, 9, 37, 5, 9, 37, "cut_sandstone"); screen(S, CX - 2, G + 5, CZ + 37, "S", "ad", AD["moon"]); F(-2, 5, 36, 1, 7, 36, "gray_concrete"); F(-4, 8, 37, 4, 8, 37, "cut_sandstone")
# ---- the crashed cruiser: a wedge nose-down in the dunes north of the town, hollow, open at the broken end
for i in range(0, 62):
    t = i / 61; x = CX - 34 + i; w = .5 + 8 * t; z0 = 463; top = 3 + 11 * t; tilt = -5 + 5 * t
    for b in range(-9, 10):
        if abs(b) > w: continue
        base = g.nat(x, z0 + b); y1 = round(G - 2 + tilt); h = round(top * (1 - abs(b) / (w + .7) * .75))
        for y in range(y1, y1 + h + 1):
            shell = y - y1 < 2 or y1 + h - y < 2 or abs(b) > w - 1.6 or i < 22
            S.set(x, y, z0 + b, rng.choice(HULL) if shell else "air")
        S.fill(x, max(y1 + h, base) + 1, z0 + b, x, y1 + h + 8, z0 + b, "air")
        if y1 + 2 <= base and not (i < 22): T.h[(x, z0 + b)] = y1 + 1
for i in range(30, 60, 6): S.set(CX - 34 + i, G - 2 + round(-5 + 5 * i / 61) + round(3 + 11 * i / 61) - 1, 463, "neon:cyan")
F(22, 9 + 2, -49, 25, 15, -45, "gray_concrete"); F(23, 13, -50, 24, 14, -50, "neon:cyan")
T.lane([(CX + 2, 473), (CX + 14, 473), (CX + 29, 470), (CX + 31, 464)], 2, ("sand", "sandstone"), y0=G, slope=.4, side=2, rim="sand", under="sandstone", skip=lambda x, z: z < 471 and x < CX + 28 and (x, z) in T.h and False)
goals.update({"gate": (CX, G + 1, CZ + 36), "center": (CX, G + 1, CZ + 2)})
S.save(OUT, "outp"); os.replace(OUT + "/place_cmds.txt", HERE + "/out/outpost_place_cmds.txt"); pack(OUT, "Galaxy Outpost pieces", "4f92ad07-5e3c-4b18-a6d0-8371ce95f2")
walkcheck(S, T, (CX, G + 1, CZ + 36), goals)
topmap(S, HERE + "/out/outpost_top.json")
if len(sys.argv) > 1:
    import castle_preview as cp
    cp.COL.update({"sandstone": (222, 206, 156), "sand": (224, 210, 164), "light_gray": (170, 172, 176), "gray_concrete": (84, 88, 94), "white_concrete": (236, 236, 232), "neon:": (90, 240, 255)}); os.makedirs(HERE + "/out/pv_outpost", exist_ok=True); cp.render(S, CX, CZ - 4, G, HERE + "/out/pv_outpost", R=50, s=6)
