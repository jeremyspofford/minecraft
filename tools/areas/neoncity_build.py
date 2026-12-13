#!/usr/bin/env python3
"""Neon City: a cyberpunk city in the south-east desert.  Two avenues, sixteen towers with floors and lifts, a news tower with giant TVs, billboards on every street front, sky bridges, an elevated train, flying cars and puddles.
usage: PYTHONPATH=tools/pylibs python3 tools/areas/neoncity_build.py [preview]   -> out/neoncity_BP, out/neoncity_place_cmds.txt, neoncity_layout.json"""
from kit import *
sys.path.insert(0, HERE + "/../neon"); from designs import screen, lift, AD, SIGN, GLOW
OUT = HERE + "/out/neoncity_BP"; shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
g = Ground(HERE + "/data/hmap_desert.txt"); S = Scene(756, 560, 875, 679, 50, 165); T = Site(S, g, 2077); rng = T.rng; B, F = S.set, S.fill
CX, CZ, G, H = 813, 618, 69, 45; goals, lifts = {}, {}; COLS = ["pink", "cyan", "purple", "lime", "orange", "blue", "yellow", "red"]
T.pad(lambda x, z: max(abs(x - CX), abs(z - CZ)) - H, (758, 562, 872, 676), G, 12, lambda x, z: rng.choice(["gray_concrete"] * 4 + ["smooth_stone", "polished_andesite"]) if max(abs(x - CX), abs(z - CZ)) <= H else "sand", "sandstone", 30)
# ---------------------------------------------------------------- streets: two avenues (half width 5), ring street, alleys between the blocks
def street(x1, z1, x2, z2, along):
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            m = (x1 + x2) // 2 if along == "z" else (z1 + z2) // 2; a = abs((x if along == "z" else z) - m); k = z if along == "z" else x; half = ((x2 - x1) if along == "z" else (z2 - z1)) // 2
            B(x, G, z, "neon:cyan" if a == half else "yellow_concrete" if a == 0 and k % 6 < 3 else "black_concrete")
            if a not in (0, half) and rng.random() < .03: B(x, G, z, "light_blue_stained_glass"); B(x, G - 1, z, "neon:" + rng.choice(("purple", "blue", "pink")))             # puddles that shine
street(CX - H, CZ - 5, CX + H, CZ + 5, "x"); street(CX - 5, CZ - H, CX + 5, CZ + H, "z"); F(CX - 4, G, CZ - 4, CX + 4, G, CZ + 4, "black_concrete")
# ---------------------------------------------------------------- towers: 16 lots of 16 x 16
WALL = ["black_concrete", "gray_concrete", "deepslate_tiles", "polished_blackstone", "cyan_terracotta", "blue_terracotta"]; GLASS = ["purple_stained_glass", "cyan_stained_glass", "blue_stained_glass", "magenta_stained_glass", "black_stained_glass", "light_blue_stained_glass"]
KIND = ["ramen", "arcade", "hotel", "robot shop", "market", "garage", "lab", "club", "cinema", "gym", "library", "bank", "studio", "diner", "pet shop", "offices"]
tops = {}
def tower(n, x1, z1, d, floors, col):                                             # d = side of the front door; floor height 6
    x2, z2 = x1 + 15, z1 + 15; wall, gl = WALL[n % len(WALL)], GLASS[(n * 5 + 1) % len(GLASS)]; top = floors * 6; mx, mz = x1 + 7, z1 + 7; dx, dz = DXZ[d]
    for k in range(floors):
        y = G + k * 6; F(x1, y + 1, z1, x2, y + 6, z2, wall); F(x1 + 1, y + 1, z1 + 1, x2 - 1, y + 5, z2 - 1, "air")
        if k:
            for a in range(2, 14):
                if a % 5 == 0: continue
                for y1 in (y + 2, y + 3, y + 4): B(x1 + a, y1, z1, gl); B(x1 + a, y1, z2, gl); B(x1, y1, z1 + a, gl); B(x2, y1, z1 + a, gl)
        F(x1, y, z1, x2, y, z2, "polished_andesite" if k == 0 else "gray_concrete") if k else F(x1, y, z1, x2, y, z2, "polished_blackstone_bricks")
        for a in (4, 11): [B(x1 + a, y + 6, z1 + b, "neon:" + col) for b in (4, 11)]
        if k and k % 2 == 0: F(x1 - 0, y, z1, x2, y, z1, "neon:" + col); F(x1, y, z2, x2, y, z2, "neon:" + col); F(x1, y, z1, x1, y, z2, "neon:" + col); F(x2, y, z1, x2, y, z2, "neon:" + col)
        if k: furnish(n, k, x1, y, z1)
    R = G + top; F(x1, R, z1, x2, R, z2, "gray_concrete"); F(x1, R + 1, z1, x2, R + 1, z2, wall); F(x1 + 1, R + 1, z1 + 1, x2 - 1, R + 4, z2 - 1, "air"); [F(x, G + 1, z, x, R + 2, z, "neon:" + col) for x in (x1, x2) for z in (z1, z2)]
    # front door, with a lit frame
    ex, ez = (mx if dx == 0 else (x2 if dx > 0 else x1)), (mz if dz == 0 else (z2 if dz > 0 else z1))
    for s in (-2, -1, 0, 1, 2):
        x, z = ex + (s if dx == 0 else 0), ez + (s if dz == 0 else 0); F(x, G + 1, z, x, G + 4, z, "air" if abs(s) < 2 else "neon:" + col); B(x, G + 4, z, "neon:" + col)
    goals[KIND[n]] = (ex - dx * 2, G + 1, ez - dz * 2)
    for s in (-5, 5):                                                              # shop windows
        for t in (-1, 0, 1): x, z = ex + (s + t if dx == 0 else 0), ez + (s + t if dz == 0 else 0); F(x, G + 2, z, x, G + 4, z, "light_blue_stained_glass")
    # lift in the corner away from the door
    lx = x1 + 2 if dx > 0 or dx == 0 else x2 - 2; lz = z1 + 2 if dz > 0 or dz == 0 else z2 - 2; f = "E" if lx == x1 + 2 else "W"; px = lx - DXZ[f][0]
    F(px, G + 1, lz, px, R + 3, lz, wall); B(px, R + 4, lz, "neon:" + col); ys = [G + 6 * k + 2 for k in range(floors + 1)]; lift(S, px, ys, lz, f); lifts[KIND[n]] = [[lx, y - 1, lz] for y in ys]; [F(lx, y - 1, lz, lx + DXZ[f][0], y + 1, lz, "air") for y in ys]
    shop(n, x1, z1, d); tops[n] = (x1, z1, R, col)
    # screens on the front and one side
    cxw, czw = ex + dx, ez + dz; L = {"N": (-1, 0), "S": (1, 0), "E": (0, -1), "W": (0, 1)}[d]; left = lambda w: (cxw - L[0] * (w // 2), czw - L[1] * (w // 2)); zf = 0
    name = {1: "arcade", 2: "hotel", 12: "news"}.get(n)
    x, z = left(6); screen(S, x, G + 6, z, d, "sign", SIGN[name]) if name else None
    for i, y in enumerate(range(G + 10, R - 3, 12)):
        x, z = left(4 if i % 2 else 12); kinds = [("ad", (n * 3 + i) % 10)] if i % 2 else [("ad", (n * 3 + i) % 10), ("tv", 0), ("ad", (n * 3 + i + 5) % 10)]
        for q, (k, dsn) in enumerate(kinds): screen(S, x + L[0] * 4 * q, y, z + L[1] * 4 * q, d, k, dsn)
def furnish(n, k, x1, y, z1):
    c = ("purple", "cyan", "black", "blue")[(n + k) % 4]; t = (n + k) % 4
    if t == 0: [(F(x1 + 5, y + 1, z1 + b, x1 + 8, y + 1, z1 + b, slab("polished_blackstone", True)), B(x1 + 6, y + 2, z1 + b, 'neon:tv_small ["minecraft:cardinal_direction"="south"]'), B(x1 + 6, y + 1, z1 + b + 1, stair("quartz", "S"))) for b in (5, 9)]
    elif t == 1: F(x1 + 5, y + 1, z1 + 12, x1 + 10, y + 1, z1 + 12, f"{c}_wool"); F(x1 + 5, y + 1, z1 + 8, x1 + 10, y + 1, z1 + 8, "gray_carpet"); screen(S, x1 + 9, y + 2, z1 + 2, "S", "tv") if False else F(x1 + 6, y + 1, z1 + 5, x1 + 9, y + 1, z1 + 5, "polished_blackstone"); [B(x1 + 6 + i, y + 2, z1 + 5, 'neon:tv_small ["minecraft:cardinal_direction"="south"]') for i in (0, 3)]
    elif t == 2: [(F(x1 + a, y + 1, z1 + 9, x1 + a, y + 1, z1 + 11, f"{c}_wool"), B(x1 + a, y + 1, z1 + 11, "white_wool"), B(x1 + a + 1, y + 1, z1 + 11, "barrel"), B(x1 + a + 1, y + 2, z1 + 11, "neon:" + COLS[(n + a) % 8])) for a in (4, 8, 12)]
    else: [F(x1 + a, y + 1, z1 + 5, x1 + a, y + 3, z1 + 10, "bookshelf") if n % 2 else F(x1 + a, y + 1, z1 + 5, x1 + a, y + 3, z1 + 10, "iron_block") for a in (6, 10)]; [B(x1 + a, y + 2, z1 + b, "neon:lime") for a in (6, 10) for b in (6, 8) if n % 2 == 0]
def shop(n, x1, z1, d):                                                            # ground floors; the middle aisle (x and z 6..8) stays free
    y = G + 1; tv = lambda x, yy, z, f="south": B(x1 + x, yy, z1 + z, f'neon:tv_small ["minecraft:cardinal_direction"="{f}"]'); k = KIND[n]
    if k in ("ramen", "diner", "club"): [F(x1 + a, y, z1 + 3, x1 + a, y, z1 + 5, "red_wool" if k != "club" else "purple_wool") for a in (10, 13)]; F(x1 + 11, y, z1 + 3, x1 + 12, y, z1 + 5, slab("dark_oak", True)); F(x1 + 10, y, z1 + 11, x1 + 13, y, z1 + 11, "polished_blackstone"); B(x1 + 11, y + 1, z1 + 11, "campfire") if False else tv(11, y + 1, 11, "north"); [F(x1 + 3 + i, G, z1 + 10 + j, x1 + 3 + i, G, z1 + 10 + j, "neon:" + COLS[(i + j) % 8]) for i in range(3) for j in range(3)] if k == "club" else F(x1 + 3, y, z1 + 11, x1 + 5, y, z1 + 11, "barrel"); B(x1 + 3, y, z1 + 13, "jukebox")
    elif k in ("arcade", "cinema"): [(B(x1 + a, y, z1 + b, "polished_blackstone"), B(x1 + a, y + 1, z1 + b, 'neon:slot ["minecraft:cardinal_direction"="%s"]' % f)) for a, f in ((4, "west"), (5, "east"), (11, "west"), (12, "east")) for b in (4, 5, 10, 11)]
    elif k in ("robot shop", "pet shop", "lab"): [(B(x1 + a, y, z1 + b, "white_concrete"), B(x1 + a, y + 1, z1 + b, f"{c}_concrete"), B(x1 + a, y + 2, z1 + b, "quartz_block"), B(x1 + a, y - 1, z1 + b, "neon:cyan")) for a, b, c in ((4, 5, "red"), (11, 5, "blue"), (4, 11, "orange"), (11, 11, "lime"))]
    elif k == "garage": F(x1 + 10, y, z1 + 4, x1 + 12, y, z1 + 10, "orange_concrete"); F(x1 + 10, y + 1, z1 + 6, x1 + 12, y + 1, z1 + 8, "black_stained_glass"); F(x1 + 10, y, z1 + 4, x1 + 12, y, z1 + 4, "neon:white"); F(x1 + 3, y, z1 + 12, x1 + 5, y, z1 + 12, "barrel"); B(x1 + 5, y, z1 + 11, "anvil")
    elif k == "bank": F(x1 + 10, y, z1 + 10, x1 + 13, y, z1 + 10, "gold_block"); F(x1 + 10, y + 1, z1 + 11, x1 + 13, y + 1, z1 + 11, "iron_bars"); F(x1 + 3, y, z1 + 11, x1 + 5, y, z1 + 11, "emerald_block")
    elif k == "library": [F(x1 + a, y, z1 + b, x1 + a, y + 2, z1 + b + 2, "bookshelf") for a in (4, 11) for b in (4, 10)]
    else: F(x1 + 10, y, z1 + 11, x1 + 13, y, z1 + 11, "quartz_block"); tv(11, y + 1, 11, "north"); F(x1 + 4, y, z1 + 11, x1 + 4, y, z1 + 12, "cyan_wool"); [F(x1 + a, y, z1 + 4, x1 + a, y + 1, z1 + 5, c) for a, c in ((11, "melon_block"), (13, "pumpkin"))] if k == "market" else None
XS = (CX - 41, CX - 23, CX + 8, CX + 26); ZS = (CZ - 41, CZ - 23, CZ + 8, CZ + 26); FLO = [5, 8, 6, 4, 7, 13, 11, 6, 6, 10, 14, 8, 4, 7, 9, 5]; n = 0
for j, z in enumerate(ZS):
    for i, x in enumerate(XS):
        tower(n, x, z, ("E" if i < 2 else "W") if i in (1, 2) else ("S" if j == 1 else "N" if j == 2 else "E" if i == 0 else "W"), FLO[n], COLS[(n * 3) % 8]); n += 1
# ---------------------------------------------------------------- the outer towers open on the alleys: pave these and light them
for a in (CX - 24, CX + 25): F(a, G, CZ - 43, a, G, CZ + 43, "neon:purple")
for b in (CZ - 24, CZ + 25): F(CX - 43, G, b, CX + 43, G, b, "neon:purple")
# ---------------------------------------------------------------- news tower on the crossing: four giant screens above the street, standing on legs
for sx in (-1, 1):
    for sz in (-1, 1): F(CX + sx * 6, G + 1, CZ + sz * 6, CX + sx * 6, G + 13, CZ + sz * 6, "iron_block"); B(CX + sx * 6, G, CZ + sz * 6, "iron_block"); [B(CX + sx * 6, G + y, CZ + sz * 6, "neon:pink") for y in (3, 8)]
F(CX - 6, G + 14, CZ - 6, CX + 6, G + 14, CZ + 6, "black_concrete"); F(CX - 6, G + 15, CZ - 6, CX + 6, G + 25, CZ + 6, "black_concrete"); F(CX - 6, G + 26, CZ - 6, CX + 6, G + 26, CZ + 6, "neon:cyan"); [B(CX + a, G + 14, CZ + b, "neon:white") for a in (-3, 3) for b in (-3, 3)]
for d, (sx, sz) in {"N": (6, -7), "S": (-6, 7), "E": (7, 6), "W": (-7, -6)}.items():
    ux, uz = {"N": (-1, 0), "S": (1, 0), "E": (0, -1), "W": (0, 1)}[d]
    for q in range(3):
        for r in range(3): screen(S, CX + sx + ux * 4 * q, G + 16 + 3 * r, CZ + sz + uz * 4 * q, d, "tv" if (q + r) % 2 == 0 else "ad", (q * 3 + r * 2 + ord(d)) % 10)
F(CX, G + 27, CZ, CX, G + 44, CZ, "iron_bars"); B(CX, G + 45, CZ, "neon:red"); [B(CX + a, G + 34, CZ + b, "neon:red") for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
# ---------------------------------------------------------------- sky bridges between the inner towers (their floor 4) and an elevated train over the cross street
def bridge(x1, z1, x2, z2, y, c):
    F(x1, y, z1, x2, y, z2, "gray_concrete"); F(x1, y + 1, z1, x2, y + 3, z2, "air")
    for s in ((z1, z2) if x2 - x1 > z2 - z1 else (x1, x2)): (F(x1, y + 1, s, x2, y + 1, s, "light_blue_stained_glass"), F(x1, y, s, x2, y, s, "neon:" + c)) if x2 - x1 > z2 - z1 else (F(s, y + 1, z1, s, y + 1, z2, "light_blue_stained_glass"), F(s, y, z1, s, y, z2, "neon:" + c))
    if x2 - x1 > z2 - z1: F(x1 - 1, y + 1, z1 + 1, x1 - 1, y + 3, z2 - 1, "air"); F(x2 + 1, y + 1, z1 + 1, x2 + 1, y + 3, z2 - 1, "air")
    else: F(x1 + 1, y + 1, z1 - 1, x2 - 1, y + 3, z1 - 1, "air"); F(x1 + 1, y + 1, z2 + 1, x2 - 1, y + 3, z2 + 1, "air")
BY = G + 18; bridge(CX - 7, CZ + 18, CX + 7, CZ + 22, BY, "pink"); bridge(CX - 7, CZ - 22, CX + 7, CZ - 18, BY, "cyan")
goals["bridge south"] = (CX, BY + 1, CZ + 20)
for x in range(CX - H, CX + H + 1):
    if abs(x - CX) > 8: F(x, G + 10, CZ - 1, x, G + 10, CZ + 1, "light_gray_concrete"); B(x, G + 11, CZ, "iron_block"); B(x, G + 10, CZ - 1, "neon:blue") if x % 4 == 0 else None
    if abs(x - CX) in (14, 26, 38): F(x, G + 1, CZ, x, G + 9, CZ, "light_gray_concrete"); B(x, G + 4, CZ, "neon:yellow")
for x0 in (CX - 38, CX + 16): F(x0, G + 12, CZ - 1, x0 + 14, G + 14, CZ + 1, "white_concrete"); F(x0 + 1, G + 13, CZ - 1, x0 + 13, G + 13, CZ + 1, "black_stained_glass"); F(x0, G + 12, CZ - 1, x0 + 14, G + 12, CZ - 1, "neon:pink"); F(x0, G + 12, CZ + 1, x0 + 14, G + 12, CZ + 1, "neon:pink"); B(x0, G + 13, CZ, "neon:white"); B(x0 + 14, G + 13, CZ, "neon:red")
# ---------------------------------------------------------------- flying cars, rooftop signs and gardens, street stalls, lamps
def flyer(x, y, z, c, along):
    a, b = (2, 1) if along == "x" else (1, 2); F(x - a, y, z - b, x + a, y, z + b, f"{c}_concrete"); F(x - a + 1, y + 1, z - b + 1, x + a - 1, y + 1, z + b - 1, "black_stained_glass") if along == "x" or True else None
    for s, q in ((-1, "white"), (1, "red")): (F(x + s * a, y, z - b, x + s * a, y, z + b, "neon:" + q) if along == "x" else F(x - a, y, z + s * b, x + a, y, z + s * b, "neon:" + q))
    F(x, y - 1, z, x, y - 1, z, "neon:cyan")
for x, y, z, c, a in ((CX - 2, 30, CZ - 34, "yellow", "z"), (CX + 2, 38, CZ - 14, "red", "z"), (CX - 2, 26, CZ + 34, "white", "z"), (CX + 2, 44, CZ + 14, "purple", "z"), (CX - 30, 24, CZ + 2, "orange", "x"), (CX + 30, 33, CZ - 2, "lime", "x"), (CX + 18, 42, CZ + 2, "blue", "x"), (CX - 16, 36, CZ - 2, "pink", "x")): flyer(x, G + y, z, c, a)
for n, (x1, z1, R, col) in tops.items():
    if n % 3 == 0: F(x1 + 6, R + 1, z1 + 10, x1 + 12, R + 1, z1 + 12, "grass_block"); [B(x1 + a, R + 2, z1 + 11, b) for a, b in ((7, "flowering_azalea"), (10, "azalea"), (12, "flowering_azalea"))]
    elif n % 3 == 1: F(x1 + 9, R + 1, z1 + 9, x1 + 9, R + 12, z1 + 9, "iron_bars"); B(x1 + 9, R + 13, z1 + 9, "neon:red"); F(x1 + 11, R + 1, z1 + 11, x1 + 13, R + 2, z1 + 13, "iron_block")
    else: [B(x1 + 5 + a, R + (0 if max(a, b) else 0), z1 + 5 + b, "neon:lime" if a in (0, 7) or b in (0, 7) or (a == 3 and 1 < b < 6) else "gray_concrete") for a in range(8) for b in range(8)]
for s in (-1, 1):                                                                  # stalls under neon canopies at the kerb, inside the avenue edge
    for z, c in ((CZ - 36, "orange"), (CZ - 12, "lime"), (CZ + 12, "pink"), (CZ + 36, "cyan")):
        x = CX + s * 4
        if abs(z - CZ) > 6: F(x, G + 1, z - 1, x, G + 1, z + 1, "barrel"); [F(x, G + 1, z + t, x, G + 3, z + t, "dark_oak_fence") for t in (-2, 2)]; F(x - (s < 0), G + 4, z - 2, x + (s > 0), G + 4, z + 2, "neon:" + c)
for k in range(-40, 41, 10):
    if abs(k) > 8: [(F(CX + a, G + 1, CZ + b, CX + a, G + 4, CZ + b, "iron_bars"), B(CX + a, G + 5, CZ + b, "neon:" + COLS[(k // 10) % 8])) for a, b in ((k, 4), (k, -4))]
screen_x = CX - 3; F(CX - 6, G + 1, CZ + H, CX - 6, G + 12, CZ + H, "iron_block"); F(CX + 6, G + 1, CZ + H, CX + 6, G + 12, CZ + H, "iron_block"); F(CX - 6, G + 7, CZ + H, CX + 6, G + 11, CZ + H, "black_concrete"); screen(S, CX - 3, G + 8, CZ + H + 1, "S", "sign", SIGN["neoncity"]); screen(S, CX + 2, G + 8, CZ + H - 1, "N", "sign", SIGN["neoncity"]); F(CX - 6, G + 12, CZ + H, CX + 6, G + 12, CZ + H, "neon:pink")
goals.update({"south gate": (CX, G + 1, CZ + H), "west end": (CX - H + 1, G + 1, CZ + 2), "crossing": (CX, G + 1, CZ)})
S.save(OUT, "ncity"); os.replace(OUT + "/place_cmds.txt", HERE + "/out/neoncity_place_cmds.txt"); pack(OUT, "Neon City pieces", "c6b04f18-29da-4713-8e5f-b02d94e7a1"); json.dump({"lifts": lifts, "goals": goals}, open(HERE + "/neoncity_layout.json", "w"))
gg = {k: v for k, v in goals.items() if not k.startswith("bridge")}; seen = walkcheck(S, T, (CX, G + 1, CZ + H - 2), gg)
bad = [(n, p, [S.get(p[0], p[1] + d, p[2]) for d in (-1, 0, 1)]) for n, ps in lifts.items() for p in ps if not (air(S.get(*p)) and air(S.get(p[0], p[1] + 1, p[2])) and not air(S.get(p[0], p[1] - 1, p[2])))]
print("lift ground stops reached", all(tuple(ps[0]) in seen for ps in lifts.values()), [n for n, ps in lifts.items() if tuple(ps[0]) not in seen], "| blocked stops", bad[:4]); r = Walk(lambda x, y, z: "minecraft:stone" if S.get(x, y, z) == "void" else S.get(x, y, z), jump=False).reach(tuple(lifts[KIND[9]][3]), 60000); print("bridge from the lift", tuple(goals["bridge south"]) in r, len(r))
topmap(S, HERE + "/out/neoncity_top.json")
if len(sys.argv) > 1:
    import castle_preview as cp
    C = {"neon:" + k: v for k, v in GLOW.items()}; C.update({"neon:sign": (255, 200, 80), "neon:ad": (255, 120, 60), "neon:tv": (80, 130, 255), "neon:lift": (90, 220, 200), "black_stained_glass": (40, 40, 52), "light_blue": (120, 190, 240), "purple_stained": (120, 60, 180), "cyan_stained": (50, 140, 160), "magenta": (170, 60, 160), "gray_concrete": (70, 74, 82), "black_concrete": (24, 24, 30), "cyan_terracotta": (80, 88, 90), "blackstone": (48, 44, 52), "blue_terracotta": (70, 58, 88), "sand": (224, 210, 164)})
    C.update(cp.COL); cp.COL.clear(); cp.COL.update(C); os.makedirs(HERE + "/out/pv_neoncity", exist_ok=True); cp.render(S, CX, CZ, G + 10, HERE + "/out/pv_neoncity", R=58, s=6)
