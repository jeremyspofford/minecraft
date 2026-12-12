#!/usr/bin/env python3
"""Castle Stormhold (AtlantisMetro): moat, curtain wall with wall walk and weapons, four corner towers, gatehouse, bailey, keep (3 floors + roof), dungeon, secret tunnel, road to Highmoor.
usage: python3 castle_build.py   -> out/castle_pack (behaviour pack with the pieces), out/castle_pack/place_cmds.txt, out/layout.json, out/signs.txt, out/preview_*.png
Local coordinates: u = x - CX (east), v = z - CZ (south), gate on the south side.  G = ground block height; people stand on G + 1.
Weapons are blocks of the Fun Blocks add-on (tools/fun).  hmap_castle.txt = surface heights of the empty site (scriptevent claude:hmap, step 2)."""
import json, math, os, random, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + "/.."); sys.path.insert(0, HERE + "/../pylibs")
from scene import Scene, Walk
from bldg import stair, slab
CX, CZ, G = -240, -348, 68
OUT = HERE + "/out/castle_pack"; shutil.rmtree(HERE + "/out", ignore_errors=True); os.makedirs(OUT + "/structures/cw")
rng = random.Random(7)
HM = {}; CL = {}
for l in open(HERE + "/hmap_castle.txt"):
    m = re.search(r"z=(-?\d+) x1=(-?\d+) step=(\d+) ([-0-9,]+)\|(\S+)", l)
    if m:
        for k, y in enumerate(m[4].split(",")): HM[(int(m[2]) + k * int(m[3]), int(m[1]))] = int(y); CL[(int(m[2]) + k * int(m[3]), int(m[1]))] = m[5][k]
_raw = dict(HM)                                                 # tree tops and other spikes are not ground: take the median of the real ground around them
for (x, z), y in _raw.items():
    q = sorted(_raw[(x + a, z + b)] for a in range(-8, 9, 2) for b in range(-8, 9, 2) if (x + a, z + b) in _raw and CL[(x + a, z + b)] != "o")
    if q and (CL[(x, z)] == "o" or abs(y - q[len(q) // 2]) > 7): HM[(x, z)] = q[len(q) // 2]
def rawtop(x, z): return max(_raw.get((x - x % 2 + a, z - z % 2 + b), 0) for a in (0, 2) for b in (0, 2))
def nat(x, z):                                                  # natural surface (bilinear)
    x0, z0 = x - x % 2, z - z % 2; a = [HM.get(k) for k in ((x0, z0), (x0 + 2, z0), (x0, z0 + 2), (x0 + 2, z0 + 2))]; a = [v for v in a if v is not None] if None in a else a
    if len(a) < 4: return a[0] if a else G
    fx, fz = (x % 2) / 2, (z % 2) / 2; return round((a[0] * (1 - fx) + a[1] * fx) * (1 - fz) + (a[2] * (1 - fx) + a[3] * fx) * fz)
S = Scene(-300, -408, -181, -109, 50, 140)
P = lambda u, y, v, b: S.set(CX + u, G + y, CZ + v, b)           # y is relative to G
F = lambda u1, y1, v1, u2, y2, v2, b: S.fill(CX + u1, G + y1, CZ + v1, CX + u2, G + y2, CZ + v2, b)
N = lambda u, y, v: S.get(CX + u, G + y, CZ + v)
def wallmix(u1, y1, v1, u2, y2, v2):
    for u in range(min(u1, u2), max(u1, u2) + 1):
        for y in range(y1, y2 + 1):
            for v in range(min(v1, v2), max(v1, v2) + 1): P(u, y, v, stone(y))
def stone(y):
    r = rng.random(); return "cracked_stone_bricks" if r < .08 else "mossy_stone_bricks" if r < (.22 if y < 3 else .09) else "andesite" if r > .95 else "stone_bricks"
LANT = 'lantern ["hanging"=false]'; LANTH = 'lantern ["hanging"=true]'; ROOF = "waxed_oxidized_cut_copper"
def sd(u, v, h=46, r=12):                                       # signed distance to the rounded square of the moat's outer edge
    a, b = abs(u) - (h - r), abs(v) - (h - r); return math.hypot(max(a, 0), max(b, 0)) + min(max(a, b), 0) - r

# ---------------------------------------------------------------- ground, moat, road
def column(u, v, h, top="grass_block", clear=26):               # h = new surface (absolute y)
    x, z = CX + u, CZ + v; n = nat(x, z); lo = min(n, h) - 3
    S.fill(x, lo, z, x, h - 1, z, "dirt"); S.set(x, h, z, top); S.fill(x, h + 1, z, x, max(n, h, rawtop(x, z)) + clear, z, "air")
BLEND = 13
for u in range(-59, 60):
    for v in range(-59, 60):
        d = sd(u, v)
        if d > BLEND: continue
        if d > 0:
            t = d / BLEND; t = t * t * (3 - 2 * t); column(u, v, round(G + (nat(CX + u, CZ + v) - G) * t))
            if d <= 1.2: F(u, -6, v, u, -1, v, "stone_bricks"); P(u, 0, v, "stone_bricks")
        elif d > -8:
            column(u, v, G); F(u, -7, v, u, -5, v, "stone"); P(u, -5, v, rng.choice(["gravel", "clay", "stone", "mossy_cobblestone"])); F(u, -4, v, u, -1, v, "water"); P(u, 0, v, "air")
            if rng.random() < .04: P(u, 0, v, "waterlily")
        else:
            column(u, v, G); F(u, -7, v, u, -4, v, "dirt")
            if d > -9.5: F(u, -6, v, u, 0, v, "stone_bricks")

# ---------------------------------------------------------------- curtain wall (30..34), walk at +10
W1, W2, WH = 30, 34, 10; walls = []
def side(k, s, w):                                              # k 0 south, 1 north, 2 east, 3 west; s along, w outwards
    return ((s, w), (s, -w), (w, s), (-w, s))[k]
OUTW = ("south", "north", "east", "west")
for k in range(4):
    for s in range(-34, 35):
        for w in range(W1, W2 + 1):
            u, v = side(k, s, w)
            for y in range(0, WH + 1): P(u, y, v, stone(y))
            P(u, WH, v, "polished_andesite" if w in (31, 32, 33) else "stone_bricks")
        u, v = side(k, s, W2 + 1)                                # battered foot and a string course
        if N(u, 0, v) != "minecraft:water":
            asc = {0: "N", 1: "S", 2: "W", 3: "E"}[k]; P(u, 0, v, "stone_bricks"); P(u, 1, v, stair("stone_brick", asc))
            P(u, 9, v, stair("stone_brick", asc, True))
        u, v = side(k, s, W2); P(u, WH + 1, v, stone(9))
        if s % 4 in (0, 1): P(u, WH + 2, v, stone(9)); P(u, WH + 3, v, slab("stone_brick"))
        else: P(u, WH + 1, v, "air")
        u, v = side(k, s, W1); P(u, WH + 1, v, "dark_oak_fence")
        if s % 8 == 0: P(u, WH + 2, v, LANT)
        if s % 8 == 4:
            u, v = side(k, s, W2)                                # arrow slit, banner outside
            for y in (4, 5, 6): P(u, y, v, "iron_bars")
            u, v = side(k, s, W2 - 1); F(u, 4, v, u, 6, v, "black_concrete")

# ---------------------------------------------------------------- round tower with a square spiral stair: 10 up per turn.  (su, sv) = sign of the corner; side A faces -su, side B faces -sv
def disc(cu, cv, r, y, b, r0=-1):
    for u in range(-math.ceil(r) - 1, math.ceil(r) + 2):
        for v in range(-math.ceil(r) - 1, math.ceil(r) + 2):
            h = math.hypot(u, v)
            if r0 < h <= r + .4: P(cu + u, y, cv + v, b(y) if callable(b) else b)
def battlements(cu, cv, r, y):
    for u in range(-math.ceil(r) - 1, math.ceil(r) + 2):
        for v in range(-math.ceil(r) - 1, math.ceil(r) + 2):
            if r - .6 < math.hypot(u, v) <= r + .4:
                a = int((math.atan2(v, u) + math.pi) / (2 * math.pi) * 24 + .5)
                if a % 2 == 0: P(cu + u, y, cv + v, stone(9)); P(cu + u, y + 1, cv + v, slab("stone_brick"))
                else: P(cu + u, y, cv + v, slab("stone_brick"))
def cone(cu, cv, r, y, steep=2, b=ROOF):
    rr = r + 1.0; k = 0
    while rr > 0:
        disc(cu, cv, rr if rr >= 1 else 0, y + k, b, r0=rr - 2.2); k += 1
        if k % steep == 0: rr -= 1
    P(cu, y + k, cv, "gold_block"); P(cu, y + k + 1, cv, "dark_oak_fence"); P(cu, y + k + 2, cv, "dark_oak_fence"); F(cu + 1, y + k + 2, cv, cu + 3, y + k + 2, cv, "red_wool"); P(cu + 1, y + k + 1, cv, "red_wool"); F(cu, y + k + 3, cv, cu, y + k + 3, cv, "dark_oak_fence"); F(cu + 1, y + k + 3, cv, cu + 2, y + k + 3, cv, "red_wool")
FLIP = {"N": "S", "S": "N", "E": "W", "W": "E"}
def tower(cu, cv, su, sv, levels, base=-6, r=7):
    """levels = number of full turns; the top floor is at levels*10"""
    T = lambda a, y, b, blk: P(cu + su * a, y, cv + sv * b, blk)
    st = lambda d: stair("stone_brick", FLIP[d] if (d in "EW" and su < 0) or (d in "NS" and sv < 0) else d)
    for y in range(base, levels * 10 + 1): disc(cu, cv, r, y, stone, r - 1.2); (disc(cu, cv, r - 1, y, "stone_bricks" if y <= 0 else "air", -1))
    for n in range(levels + 1):
        y = n * 10; last = n == levels
        for a in range(-5, 6):
            for b in range(-5, 6):
                if math.hypot(a, b) > 5.9: continue
                hole = n > 0 and ((a >= 3 and -2 <= b <= 2 and not last) or (b >= 3 and -2 <= a <= 2) or (a >= 3 and b >= 3) or (last and False))
                if not hole: T(a, y, b, "polished_andesite" if (a + b) % 2 else "stone_bricks")
        if n > 0:
            for a in range(-2, 3): T(a, y + 1, 2, "dark_oak_fence")                # rail along the stair hole
            if not last:
                for b in range(-2, 2): T(2, y + 1, b, "dark_oak_fence")
        if not last:
            for q in (3, 4, 5):
                for i in range(5):                                                  # side C (a>=3): from corner (a>=3, b<=-3) going +b, up 5
                    if math.hypot(q, -2 + i) <= 5.9: T(q, y + 1 + i, -2 + i, st("S")); [T(q, yy, -2 + i, "stone_bricks") for yy in range(y + 1, y + 1 + i)]
                for i in range(5):                                                  # side D (b>=3): from the corner (a>=3, b>=3) going -a, up 5
                    if math.hypot(2 - i, q) <= 5.9: T(2 - i, y + 6 + i, q, st("W"))
                    if math.hypot(2 - i, q) <= 5.9: T(2 - i, y + 5 + i, q, stair("stone_brick", {"W": "E", "E": "W"}["W" if su > 0 else "E"], True))
                for q2 in (3, 4, 5):
                    if math.hypot(q, q2) <= 5.9: T(q, y + 5, q2, "stone_bricks")
            T(0, y + 1, 0, "dark_oak_fence"); T(0, y + 2, 0, LANT)
            for y2 in (y + 5, y + 6): T(7, y2, 0, "iron_bars"); T(0, y2, 7, "iron_bars"); T(6, y2, 0, "air")
def door(u1, v1, u2, v2, y=0, h=3): F(u1, y + 1, v1, u2, y + h, v2, "air"); F(u1, y, v1, u2, y, v2, "polished_andesite")

CT = 32
for su in (-1, 1):
    for sv in (-1, 1):
        cu, cv = su * CT, sv * CT; tower(cu, cv, su, sv, 2)
        for y in (21,): battlements(cu, cv, 7, y)
        disc(cu, cv, 7, 20, stone, 6.0); disc(cu, cv, 8, 19, "stone_bricks", 7.4); disc(cu, cv, 8, 20, slab("stone_brick"), 7.4)
        door(cu - su * 8, cv - 1, cu - su * 5, cv + 1, 10); door(cu - 1, cv - sv * 8, cu + 1, cv - sv * 5, 10)           # wall-walk doors
        a1, a2 = sorted((cu - su * 12, cu - su * 5)); F(a1, 1, cv - 1, a2, 3, cv + 1, "air"); F(a1, 0, cv - 1, a2, 0, cv + 1, "polished_andesite")
        b1, b2 = sorted((sv * 29, sv * 32)); F(su * 20, 1, b1, su * 22, 3, b2, "air"); P(su * 21, 3, sv * 30, LANTH)                  # ground door from the bailey

# ---------------------------------------------------------------- gatehouse (south): passage 5 wide, chamber above, roof with weapons
wallmix(-12, 0, 29, 12, 16, 38); F(-2, 1, 28, 2, 6, 39, "air"); F(-2, 0, 28, 2, 0, 46, "polished_andesite")
for v in (29, 38): [P(su * 2, 6, v, stair("stone_brick", "W" if su < 0 else "E", True)) for su in (-1, 1)]
for v in (36, 31): F(-2, 5, v, 2, 6, v, "iron_bars")                 # raised portcullis
F(-11, 11, 30, 11, 14, 37, "air"); F(-11, 10, 30, 11, 10, 37, "dark_oak_planks"); F(-11, 15, 30, 11, 15, 37, "stone_bricks")
for su in (-1, 1): door(su * 12, 31, su * 13, 33, 10); F(su * 13, 11, 34, su * 13, 13, 34, "stone_bricks")
for u in (-8, -4, 0, 4, 8): F(u, 12, 38, u, 13, 38, "iron_bars"); P(u, 14, 33, LANTH); F(u, 12, 29, u, 13, 29, "glass_pane")
F(-1, 11, 36, 1, 11, 36, "cauldron"); P(-9, 11, 36, "crafting_table"); F(-7, 11, 37, -6, 12, 37, "bookshelf"); F(6, 11, 36, 8, 12, 36, "hay_block")
for y in range(11, 17): P(10, y, 30, 'ladder ["facing_direction"=3]')       # ladder to the gatehouse roof, on the inner wall
P(10, 16, 30, 'ladder ["facing_direction"=3]'); F(-11, 16, 30, 11, 16, 37, "polished_andesite"); P(10, 16, 30, 'ladder ["facing_direction"=3]'); P(10, 15, 30, 'ladder ["facing_direction"=3]')
for u in range(-12, 13):
    for v in range(29, 39):
        if u in (-12, 12) or v in (29, 38):
            P(u, 17, v, stone(9)); P(u, 18, v, stone(9) if (u + v) % 4 in (0, 1) else "air")
for su in (-1, 1):
    for y in range(-6, 23): disc(su * 9, 38, 4, y, stone)
    cone(su * 9, 38, 4, 23)
    for y in (5, 12, 19): P(su * 9, y, 42, "iron_bars")
    F(su * 4, 8, 39, su * 4, 14, 39, "blue_wool"); F(su * 4, 10, 39, su * 4, 12, 39, "yellow_wool")
for su in (-1, 1): F(su * 3, 17, 30, su * 12, 18, 33, "air")
for u in range(-12, 13): P(u, 17, 29, stone(9))
F(10, 17, 30, 10, 17, 30, "air")
# bridge over the moat
for v in range(38, 49):
    F(-2, 0, v, 2, 0, v, "spruce_planks" if v < 46 else "polished_andesite")
    if v < 47 and v > 38: P(-3, 0, v, "dark_oak_log"); P(3, 0, v, "dark_oak_log"); P(-3, 1, v, "dark_oak_fence"); P(3, 1, v, "dark_oak_fence")
for v in (40, 45):
    for u in (-3, 3): F(u, -5, v, u, -1, v, "stone_bricks"); P(u, 2, v, LANT)
for u in (-3, 3):                                               # drawbridge chains
    for k in range(5): P(u, 2 + k, 43 - k, "iron_chain")

# ---------------------------------------------------------------- keep: u -17..17, v -22..6; floors at 0, 10, 20; roof 30; two stair towers at the rear corners
KU, KN, KS = 17, -22, 6
for y in range(-2, 31):
    for u in range(-KU, KU + 1):
        for v in range(KN, KS + 1):
            e = u in (-KU, -KU + 1, KU - 1, KU) or v in (KN, KN + 1, KS - 1, KS)
            P(u, y, v, stone(y) if e else "air" if y > 0 else "stone_bricks")
floors = [("polished_andesite", "stone_bricks"), ("spruce_planks", "dark_oak_planks"), ("birch_planks", "spruce_planks"), ("stone_bricks", "polished_andesite")]
for n, (a, b) in enumerate(floors):
    for u in range(-KU + 2, KU - 1):
        for v in range(KN + 2, KS - 1): P(u, n * 10, v, b if (u % 5 == 0 or v % 5 == 0) else a)
    if n:
        for u in range(-KU + 2, KU - 1):
            if u % 6 == 0: F(u, n * 10 - 1, KN + 2, u, n * 10 - 1, KS - 2, "dark_oak_log [\"pillar_axis\"=\"z\"]")
for n in range(3):                                               # windows
    y = n * 10
    for u in range(-13, 14, 4):
        for v0, v1 in ((KS - 1, KS),) + (((KN, KN + 1),) if abs(u) < 9 else ()):
            if n == 0 and u in (-1, 3) and v0 > 0: continue
            F(u, y + 3, v0, u + 1 if n else u, y + 6, v1, "air"); F(u, y + 3, v1 if v0 > 0 else v0, u + 1 if n else u, y + 6, v1 if v0 > 0 else v0, "yellow_stained_glass_pane" if n == 0 else "light_blue_stained_glass_pane")
    for v in (-7, -3, 1):
        for u0, u1 in ((-KU, -KU + 1), (KU - 1, KU)): F(u0, y + 3, v, u1, y + 6, v, "air"); F(u0 if u0 < 0 else u1, y + 3, v, u0 if u0 < 0 else u1, y + 6, v, "light_blue_stained_glass_pane")
for u in range(-KU - 1, KU + 2):                                  # roof edge
    for v in range(KN - 1, KS + 2):
        if u in (-KU - 1, KU + 1) or v in (KN - 1, KS + 1): P(u, 30, v, "stone_bricks"); P(u, 29, v, slab("stone_brick", True)); P(u, 31, v, stone(9)); (P(u, 32, v, stone(9)) if (u + v) % 4 in (0, 1) else None)
for su in (-1, 1):                                                # front turrets, rear stair towers
    for y in range(-3, 37): disc(su * KU, KS, 4, y, stone)
    cone(su * KU, KS, 4, 37)
    for y in (6, 16, 26, 33): P(su * KU, y, KS + 4, "iron_bars")
    cu, cv = su * KU, -17; tower(cu, cv, su, -1, 4); disc(cu, cv, 8, 40, "stone_bricks", 7.0)
    for y in range(41, 46): disc(cu, cv, 7, y, stone, 6.0)
    for a in range(0, 360, 45): F(cu + round(7 * math.cos(math.radians(a))), 42, cv + round(7 * math.sin(math.radians(a))), cu + round(7 * math.cos(math.radians(a))), 44, cv + round(7 * math.sin(math.radians(a))), "air")
    cone(cu, cv, 7, 46)
    for n in range(4): door(su * (KU - 8), -18, su * (KU - 5), -16, n * 10)
F(-1, 1, KS - 1, 1, 4, KS + 1, "air"); F(-2, 1, KS + 1, 2, 5, KS + 1, "stone_bricks"); F(-1, 1, KS + 1, 1, 4, KS + 1, "air"); F(-1, 0, KS - 1, 1, 0, KS + 1, "polished_andesite")     # front door
for su in (-1, 1): P(su * 2, 4, KS + 2, "iron_bars"); P(su * 3, 1, KS + 2, "dark_oak_fence"); P(su * 3, 2, KS + 2, LANT); F(su * 6, 18, KS + 1, su * 6 + 1, 26, KS + 1, "blue_wool"); F(su * 6, 21, KS + 1, su * 6 + 1, 23, KS + 1, "yellow_wool")

# ---- ground floor: great hall with throne, kitchen (west), armoury (east)
F(-9, 1, -9, -9, 9, 4, "stone_bricks"); F(9, 1, -9, 9, 9, 4, "stone_bricks"); F(-15, 1, -9, -9, 9, -9, "stone_bricks"); F(9, 1, -9, 15, 9, -9, "stone_bricks")
for su in (-1, 1): door(su * 9, -3, su * 9, -1)
F(-1, 0, -18, 1, 0, 5, "red_wool"); F(-4, 1, -20, 4, 1, -17, "quartz_block"); F(-5, 1, -16, 5, 1, -16, stair("quartz", "N")); F(-1, 1, -16, 1, 1, -16, stair("quartz", "N"))
F(-1, 2, -20, 1, 5, -20, "gold_block"); F(0, 2, -19, 0, 2, -19, stair("purpur", "N")); P(-1, 2, -19, "gold_block"); P(1, 2, -19, "gold_block"); F(0, 3, -20, 0, 4, -20, "purple_wool"); P(0, 6, -20, "diamond_block")
for su in (-1, 1):
    F(su * 5, 1, -12, su * 5, 1, 2, "spruce_fence")
    for v in range(-12, 3): P(su * 5, 2, v, "brown_carpet")
    F(su * 4, 1, -12, su * 4, 1, 2, stair("spruce", "E" if su > 0 else "W")); F(su * 6, 1, -12, su * 6, 1, 2, stair("spruce", "W" if su > 0 else "E"))
    for v in (-18, -10, -2): F(su * 3, 7 if v > -18 else 7, v, su * 3, 8, v, "iron_chain"); P(su * 3, 6, v, LANTH)
    for v in (-14, -6): F(su * 8, 5, v, su * 8, 8, v, "red_wool") if v > -9 else None
F(-15, 1, 2, -10, 1, 4, "smooth_stone"); P(-14, 1, 4, "furnace"); P(-12, 1, 4, "furnace"); P(-10, 1, 4, "crafting_table"); P(-15, 1, -7, "cauldron"); F(-15, 1, -5, -15, 2, -3, "barrel"); F(-12, 1, -5, -11, 1, -2, "oak_planks"); P(-12, 2, -4, "cake"); P(-13, 1, -8, "melon_block"); P(-12, 1, -8, "pumpkin"); P(-11, 1, -8, "hay_block"); P(-12, 8, -2, LANTH); F(-12, 9, -2, -12, 9, -2, "dark_oak_planks")
for v in (-7, -5, 1, 3): P(15, 1, v, "smithing_table" if v < 0 else "grindstone"); P(14, 1, v, "anvil" if v > 0 else "fletching_table")
F(15, 1, -1, 15, 2, 0, "barrel"); P(12, 8, -2, LANTH); P(12, 9, -2, "dark_oak_planks"); P(10, 1, 4, "target"); P(10, 2, 4, "target")
# ---- first floor: library (west), hall, war room (east)
for u in (-15, -12, -9): F(u, 11, -8, u, 14, -2, "bookshelf"); F(u, 11, 1, u, 14, 3, "bookshelf") if u > -15 else None
for u in (-13, -10): P(u, 11, 3, "lectern"); P(u, 18, -4, LANTH)
F(6, 11, -6, 11, 11, 0, "dark_oak_planks"); F(7, 12, -5, 10, 12, -1, "green_carpet"); F(8, 12, -4, 9, 12, -3, "light_blue_carpet")
for v in (-6, -3, 0): P(5, 11, v, stair("dark_oak", "W")); P(12, 11, v, stair("dark_oak", "E"))
for u in (0, 8): P(u, 18, -4, LANTH); P(u, 18, -14, LANTH)
F(-3, 10, -18, 3, 10, 3, "blue_wool"); F(-2, 10, -17, 2, 10, 2, "light_gray_wool"); P(0, 11, 4, "enchanting_table"); P(-5, 11, -19, "jukebox"); P(5, 11, -19, "noteblock")
# ---- second floor: royal bedroom (east), guest rooms (west), treasury (middle, behind bars)
F(4, 21, -9, 4, 29, 4, "spruce_planks"); F(4, 21, -9, 15, 29, -9, "spruce_planks"); door(4, -3, 4, -2, 20); F(-4, 21, -9, -4, 29, 4, "spruce_planks"); F(-15, 21, -9, -4, 29, -9, "spruce_planks"); door(-4, -3, -4, -2, 20)
F(10, 21, -6, 14, 21, -2, "red_wool"); F(13, 21, -6, 14, 22, -2, "white_wool"); [F(u, 22, v, u, 24, v, "dark_oak_fence") for u in (10, 14) for v in (-6, -2)]; F(10, 25, -6, 14, 25, -2, "purple_wool"); F(6, 20, -7, 14, 20, 3, "purple_wool"); P(15, 21, 3, "chest [\"minecraft:cardinal_direction\"=\"west\"]"); F(6, 21, 4, 8, 22, 4, "bookshelf"); P(8, 28, -1, LANTH)
for v in (-7, 0): F(-15, 21, v, -13, 21, v + 2, "light_blue_wool"); F(-15, 22, v, -15, 22, v + 2, "white_wool"); P(-11, 21, v, "barrel"); P(-8, 28, v + 1, LANTH)
F(-3, 21, -2, 3, 24, -2, "iron_bars"); F(0, 21, -2, 0, 22, -2, "air"); [P(u, 21, v, rng.choice(["gold_block", "gold_block", "emerald_block", "diamond_block", "lapis_block", "raw_gold_block"])) for u in range(-3, 4) for v in range(1, 5) if abs(u) > 0]; [P(u, 22, 4, "gold_block") for u in (-3, -2, 2, 3)]; P(0, 21, 4, "chest [\"minecraft:cardinal_direction\"=\"north\"]"); P(0, 28, 1, LANTH); P(0, 28, -14, LANTH); P(-6, 28, -14, LANTH); P(6, 28, -14, LANTH)
# ---- roof: flag tower
for y in range(31, 46): disc(0, -8, 2, y, stone)
F(0, 46, -8, 0, 56, -8, "dark_oak_fence"); F(1, 51, -8, 7, 56, -8, "blue_wool"); F(1, 53, -8, 7, 54, -8, "yellow_wool"); F(3, 51, -8, 4, 56, -8, "yellow_wool")
for su in (-1, 1): P(su * 10, 31, -5, "dark_oak_fence"); P(su * 10, 32, -5, LANT); P(su * 2, 36, -8, "glowstone"); P(su * 6, 31, 3, "dark_oak_fence"); P(su * 6, 32, 3, LANT)

# ---------------------------------------------------------------- dungeon (floor -10) + secret tunnel to the sea side
F(-13, -11, -10, 13, -4, 4, "deepslate_bricks"); F(-12, -9, -9, 12, -5, 3, "air"); F(-12, -10, -9, 12, -10, 3, "cobbled_deepslate")
F(-15, -3, -20, 15, -1, 4, "stone_bricks")
for i in range(10): P(13, -i, 4 - 0 - i - 0, "air")               # (the stair proper follows)
for i in range(10):                                               # stair down from the armoury: from (13, v=3) going north, 1 down per step, two wide
    v = 2 - i; F(12, -i + 0, v, 13, 4 - i if i else 3, v, "air"); F(12, -i - 1, v, 13, -i - 1, v, "stone_bricks"); F(12, -i, v, 13, -i, v, stair("stone_brick", "S")); [F(u, -i - 1, v, u, 3 - i if 3 - i < 0 else -1, v, "deepslate_bricks") for u in (11, 14)]
F(11, 1, -8, 11, 1, 1, "dark_oak_fence")
F(11, -9, -9, 13, -6, -8, "air"); F(12, -10, -9, 13, -10, -8, "cobbled_deepslate"); F(11, -9, -8, 11, -7, -8, "air"); F(14, -10, -10, 14, -5, -7, "deepslate_bricks")
for u in (-10, -5, 0):                                            # cells along the south side
    F(u - 2, -9, -1, u + 2, -6, -1, "iron_bars"); F(u + 3 if u < 0 else u + 3, -9, -1, u + 3, -5, 3, "deepslate_bricks"); F(u - 2, -9, 3, u, -9, 3, "hay_block"); P(u, -9, -1, "air"); P(u, -8, -1, "air"); P(u + 1, -9, 2, "cobweb"); P(u, -5, 1, LANTH)
F(-12, -5, -1, 3, -5, -1, "deepslate_bricks")
for u in (-9, 0, 8): P(u, -5, -5, LANTH)
P(-12, -9, -8, "cauldron"); F(-12, -9, -5, -12, -8, -4, "barrel"); P(6, -9, 2, "chest [\"minecraft:cardinal_direction\"=\"north\"]"); P(8, -9, 2, "skeleton_skull")
# tunnel: leaves the dungeon at the north wall behind a bookshelf gap, east at v -13, under the moat, up inside the ruin at u 52
TV = -13
F(5, -10, -14, 9, -5, -10, "deepslate_bricks"); F(6, -9, -13, 8, -7, -10, "air"); F(6, -9, -10, 6, -7, -10, "bookshelf"); F(8, -9, -10, 8, -7, -10, "bookshelf")
F(5, -10, TV - 2, 52, -6, TV + 2, "stone_bricks"); F(6, -9, TV - 1, 51, -7, TV + 1, "air"); F(6, -9, TV - 2, 6, -7, TV - 2, "stone_bricks"); F(7, -9, -11, 7, -7, -10, "air"); F(6, -9, -12, 8, -7, -12, "air")
for u in range(10, 50, 6): P(u, -7, TV - 1, 'lantern ["hanging"=true]')
def surf(u, v):
    for y in range(G + 40, 49, -1):
        n = S.get(CX + u, y, CZ + v)
        if n == "void": return nat(CX + u, CZ + v) - G
        if n != "minecraft:air": return y - G
    return nat(CX + u, CZ + v) - G
V0 = TV + 2; e = max(surf(u, V0 + 8) for u in (49, 50, 51)); steps = e + 9 + 1; VE = V0 + steps - 1      # stairs up inside the moat bank, going south, 1 up per block
F(48, -10, TV - 2, 52, -6, TV + 2, "stone_bricks"); F(47, -9, TV - 1, 51, -7, TV + 1, "air")
for i in range(steps):
    v, y = V0 + i, -9 + i
    F(48, y - 1, v, 52, min(y + 4, e), v, "stone_bricks"); F(49, y + 1, v, 51, max(y + 4, e + 1 if y + 4 >= e else y + 4), v, "air"); F(49, y, v, 51, y, v, stair("stone_brick", "S"))
F(48, e - 1, VE + 1, 52, e - 1, VE + 6, "dirt"); F(48, e, VE + 1, 52, e, VE + 6, "mossy_cobblestone"); F(48, e + 1, VE - 4, 52, e + 6, VE + 6, "air")
for v in range(VE - 3, VE + 1): [P(u, e + 1, v, "mossy_cobblestone_wall") for u in (48, 52)]
for u, v, h in ((48, VE + 1, 3), (52, VE + 1, 4), (48, VE + 6, 4), (52, VE + 6, 2), (48, VE + 4, 2)): F(u, e + 1, v, u, e + h, v, "mossy_stone_bricks")      # the ruin above the exit
F(48, e + 4, VE + 1, 52, e + 4, VE + 1, "mossy_stone_bricks"); P(50, e + 3, VE + 1, LANTH)
print("ruin: exit at", (CX + 50, G + e + 1, CZ + VE + 2), "surface", e, "steps", steps)

# ---------------------------------------------------------------- bailey
def path(u1, v1, u2, v2):
    for u in range(min(u1, u2), max(u1, u2) + 1):
        for v in range(min(v1, v2), max(v1, v2) + 1): P(u, 0, v, rng.choice(["cobblestone", "cobblestone", "gravel", "stone_bricks", "andesite"]))
path(-2, 8, 2, 29); path(-28, 8, 28, 10); path(-21, 8, -20, 29); path(20, 8, 21, 29); path(-27, -28, -26, 10); path(26, -28, 27, 10); path(-27, -28, 27, -27); path(-22, -29, -20, -27); path(20, -29, 22, -27)
def hut(u1, v1, u2, v2, dv, name):                                # timber building, door on side dv ("N"/"S")
    F(u1, 0, v1, u2, 0, v2, "spruce_planks"); F(u1, 1, v1, u2, 4, v2, "white_terracotta"); F(u1 + 1, 1, v1 + 1, u2 - 1, 4, v2 - 1, "air")
    for u in (u1, u2):
        for v in (v1, v2): F(u, 1, v, u, 4, v, "dark_oak_log")
    for u in range(u1, u2 + 1): P(u, 4, v1, "dark_oak_log [\"pillar_axis\"=\"x\"]"); P(u, 4, v2, "dark_oak_log [\"pillar_axis\"=\"x\"]")
    um = (u1 + u2) // 2; dvv = v1 if dv == "N" else v2; F(um, 1, dvv, um + 1, 3, dvv, "air")
    for u in (u1 + 2, u2 - 2): [P(u, 2, v, "glass_pane") for v in (v1, v2)]
    vm, h = (v1 + v2) / 2, 0
    for k in range(0, (v2 - v1) // 2 + 2):
        a, b = v1 - 1 + k, v2 + 1 - k
        if a > b: break
        F(u1 - 1, 5 + k - 1, a, u2 + 1, 5 + k - 1, a, stair("dark_oak", "S")); F(u1 - 1, 5 + k - 1, b, u2 + 1, 5 + k - 1, b, stair("dark_oak", "N"))
        if a == b: F(u1 - 1, 5 + k - 1, a, u2 + 1, 5 + k - 1, a, "dark_oak_planks")
        for u in (u1, u2): F(u, 5 + k - 1, a + 1, u, 5 + k - 1, b - 1, "white_terracotta") if b - a > 1 and k else None
        F(u1 + 1, 4 + k, a + 1, u2 - 1, 4 + k, b - 1, "air") if b - a > 1 and k else None
    P(um, 4, int(vm), "dark_oak_planks"); P(um, 3, int(vm), LANTH); F(u1 + 1, 4, int(vm), u2 - 1, 4, int(vm), "dark_oak_log [\"pillar_axis\"=\"x\"]")
hut(-18, 12, -8, 18, "N", "barracks"); hut(8, 12, 18, 18, "N", "tavern")
for u in (-17, -15, -10): F(u, 1, 17, u, 1, 16, "red_wool"); P(u, 1, 17, "white_wool")
F(9, 1, 16, 12, 1, 16, "spruce_planks"); F(14, 1, 17, 17, 2, 17, "barrel"); P(16, 1, 14, "spruce_fence"); P(16, 2, 14, "brown_carpet")
# stable (north-west) and smithy (north-east), chapel garden, well, training ground
for u1, u2 in ((-25, -19), (19, 25)): pass
F(-19, 1, 21, -6, 1, 27, "air"); F(-18, 1, 22, -7, 1, 27, "oak_fence"); F(-17, 1, 23, -8, 1, 26, "air"); F(-13, 1, 22, -12, 1, 22, 'oak_fence_gate ["minecraft:cardinal_direction"="south","open_bit"=true,"in_wall_bit"=false]'); F(-17, 1, 26, -15, 2, 26, "hay_block"); P(-9, 1, 26, "cauldron")
for u in (-18, -13, -7): F(u, 1, 27, u, 4, 27, "dark_oak_log"); F(u, 2, 24, u, 4, 24, "dark_oak_fence"); P(u, 1, 24, "dark_oak_fence")
F(-19, 5, 23, -6, 5, 28, slab("dark_oak")); P(-13, 1, 24, "air"); F(-13, 2, 24, -13, 4, 24, "air")
for u in (9, 13, 17): F(u, 1, 26, u, 3, 26, "dark_oak_fence"); P(u, 2, 25, "target"); P(u, 1, 25, "hay_block"); P(u, 3, 25, "carved_pumpkin")
for a, b in ((-2, -2), (-2, 2), (2, -2), (2, 2)): pass
WU, WV = 13, 22                                                   # well
F(WU - 1, 0, WV - 1 - 1, WU + 1, 0, WV + 1 - 1, "cobblestone"); F(WU - 1, 1, WV - 2, WU + 1, 1, WV, "cobblestone"); P(WU, 1, WV - 1, "water"); F(WU, -3, WV - 1, WU, 0, WV - 1, "water"); [F(u, 2, v, u, 3, v, "dark_oak_fence") for u in (WU - 1, WU + 1) for v in (WV - 2, WV)]; F(WU - 1, 4, WV - 2, WU + 1, 4, WV, slab("dark_oak"))
for v in (13, 19, 25):
    for u in (-4, 4): P(u, 1, v, "dark_oak_fence"); P(u, 2, v, "dark_oak_fence"); P(u, 3, v, LANT)
for v in range(-20, 6, 6):
    for u in (-24, 24): P(u, 1, v + 1, "dark_oak_fence"); P(u, 2, v + 1, LANT)
for u in range(-28, 29):                                          # flowers and grass on open ground
    for v in range(-28, 29):
        if N(u, 0, v) == "minecraft:grass_block" and N(u, 1, v) == "minecraft:air" and N(u, 2, v) == "minecraft:air" and rng.random() < .07: P(u, 1, v, rng.choice(["poppy", "dandelion", "cornflower", "oxeye_daisy", "short_grass", "short_grass"]))

# ---------------------------------------------------------------- weapons: wall gaps, tower tops, gatehouse and keep roof
KIND = ["tnt_cannon", "arrow_launcher", "dragon_cannon", "snow_cannon", "wind_cannon"]; guns = []
def gun(u, y, v, f, k): P(u, y, v, f'fun:{KIND[k % 5]} ["minecraft:cardinal_direction"="{f}"]'); guns.append([CX + u, G + y, CZ + v, f, KIND[k % 5]])
k = 0
for q in (1, 2, 3, 0):
    for s in (-18, -10, -2, 6, 14, 22) if q else (-22, -18, 18, 22):
        u, v = side(q, s, W2); gun(u, WH + 1, v, OUTW[q], k); P(u, WH + 2, v, "air"); P(u, WH + 3, v, "air"); k += 1
for su in (-1, 1):
    for sv in (-1, 1):
        cu, cv = su * CT, sv * CT
        for (a, b, f) in ((0, sv * 7, "south" if sv > 0 else "north"), (su * 7, 0, "east" if su > 0 else "west")): P(cu + a, 21, cv + b, "air"); P(cu + a, 22, cv + b, "air"); gun(cu + a, 21, cv + b, f, k); k += 1
for u in (-3, 3): F(u, 17, 38, u, 18, 38, "air"); gun(u, 17, 38, "south", k); k += 1
for (u, v, f) in ((-8, KS + 1, "south"), (8, KS + 1, "south"), (0, KN - 1, "north"), (-KU - 1, -4, "west"), (KU + 1, -4, "east")): F(u, 31, v, u, 32, v, "air"); gun(u, 31, v, f, k); k += 1
for (u, v) in ((-30, -51), (0, -51), (30, -51), (-51, -20), (-51, 20), (51, 20), (-22, 51), (22, 51)):        # straw targets on the far bank
    y = surf(u, v); P(u, y + 1, v, "dark_oak_fence"); P(u, y + 2, v, "hay_block"); P(u, y + 3, v, "target"); P(u, y + 4, v, "carved_pumpkin")

# ---------------------------------------------------------------- road to Highmoor: 5 wide, land shaped beside it, at most 1 down per 4 blocks
PTS = [(-240, -300), (-240, -280), (-236, -250), (-231, -215), (-230, -180), (-228, -150), (-222, -132), (-219, -124)]
line = []
for (x0, z0), (x1, z1) in zip(PTS, PTS[1:]):
    for z in range(z0, z1): t = (z - z0) / (z1 - z0); line.append((x0 + (x1 - x0) * t, z))
xs = [p[0] for p in line]; xs = [sum(xs[max(0, i - 8):i + 9]) / len(xs[max(0, i - 8):i + 9]) for i in range(len(xs))]; xs[0] = -240
raw = [nat(round(x), z) for x, (_, z) in zip(xs, line)]; hs = [sum(raw[max(0, i - 9):i + 10]) / len(raw[max(0, i - 9):i + 10]) for i in range(len(raw))]
prof = []; h = G; since = 9
for i, a in enumerate(hs):
    if i > 4 and since >= 5 and abs(a - h) > .6: h += 1 if a > h else -1; since = 0
    prof.append(h); since += 1
END = 66
for i in range(len(prof) - 1, -1, -1):                            # arrive level with the village street
    lim = END + (len(prof) - 1 - i) // 5; prof[i] = max(min(prof[i], lim), END - (len(prof) - 1 - i) // 5)
for i, (x, (_, z), h) in enumerate(zip(xs, line, prof)):
    cx = round(x)
    for o in range(-9, 10):
        xx = cx + o; n = nat(xx, z); a = abs(o)
        if sd(xx - CX, z - CZ) <= 2: continue
        t = max(0, a - 3) / 6; hh = round(h + (n - h) * min(1, t)); clear = 12 if a <= 5 else 3
        if a > 3 and hh == n and a > 5: continue
        S.fill(xx, min(n, hh) - 2, z, xx, hh - 1, z, "dirt"); S.set(xx, hh, z, ("polished_andesite" if a == 2 else rng.choice(["cobblestone", "stone_bricks", "cobblestone", "gravel"])) if a <= 2 else "grass_block"); S.fill(xx, hh + 1, z, xx, max(n, hh, rawtop(xx, z) if a <= 5 else 0) + clear, z, "air")
    if i and prof[i - 1] != h:
        up = prof[i - 1] > h; zz = z if up else z - 1; y = max(h, prof[i - 1])
        for o in range(-1, 2): S.set(round(xs[i]) + o, y, zz, slab("stone_brick"))
    if i % 14 == 7:
        for o in (-4, 4): xx = cx + o; hh = h if True else 0; S.set(xx, hh, z, "cobblestone"); S.fill(xx, hh + 1, z, xx, hh + 2, z, "dark_oak_fence"); S.set(xx, hh + 3, z, LANT)

# ---------------------------------------------------------------- write, check, preview
cmds = S.save(OUT, "castle"); [shutil.copy(HERE + "/repairs/" + f, OUT + "/structures/cw/") for f in os.listdir(HERE + "/repairs")]
U = "c5a17e00-7b1d-4c5e-9f20-4d2b6a0e1c"
json.dump({"format_version": 2, "header": {"name": "Castle Stormhold pieces", "description": "Structure pieces of the castle. Made locally.", "uuid": U + "01", "version": [1, 0, 0], "min_engine_version": [1, 21, 0]}, "modules": [{"type": "data", "uuid": U + "02", "version": [1, 0, 0]}]}, open(OUT + "/manifest.json", "w"), indent=1)
w = Walk(S.get); seen = w.reach((CX, G + 1, CZ + 47)); A = lambda u, y, v: (CX + u, G + y, CZ + v)
goal = {"gate": A(0, 1, 34), "keep door": A(0, 1, 6), "throne": A(0, 1, -14), "kitchen": A(-11, 1, 0), "armoury": A(10, 1, 0), "library": A(-11, 11, -5), "war room": A(13, 11, 2), "royal bedroom": A(6, 21, -2), "guest room": A(-6, 21, -2), "treasury": A(0, 21, 0), "keep roof": A(0, 31, 0),
        "dungeon": A(8, -9, -5), "cell": A(-5, -9, 1), "tunnel": A(30, -9, TV), "ruin": A(50, e + 1, VE + 3), "gate chamber": A(0, 11, 33), "barracks": A(-12, 1, 14), "tavern": A(13, 1, 14), "stable": A(-12, 1, 24)}
for su, sv, n in ((-1, -1, "NW"), (1, -1, "NE"), (-1, 1, "SW"), (1, 1, "SE")): goal[n + " tower top"] = A(su * 32, 21, sv * 32 - sv * 2); goal[n + " tower"] = A(su * 30, 1, sv * 32); 
for q in range(4): u, v = side(q, 10 if q else 16, 32); goal[OUTW[q] + " wall walk"] = A(u, 11, v)
for su in (-1, 1): goal[f"keep tower top {su}"] = A(su * 17, 41, -18)
goal["road end"] = (round(xs[-1]), prof[-1] + 1, line[-1][1])
blk = w.cache; inner = Walk(lambda x, y, z: "minecraft:stone" if (x, y, z) in {(CX + u, G + e + k, CZ + VE + 1) for u in range(48, 53) for k in (1, 2)} else S.get(x, y, z)); print("tunnel joins dungeon to stairs:", A(50, e, VE - 1 + 0) in seen or A(50, e + 0, VE - 1) in inner.reach(A(8, -9, -5)))
bad = [n for n, p in goal.items() if p not in seen]; print("walk cells", len(seen), "goals", len(goal), "NOT REACHED:", {n: (goal[n], w.name(*goal[n]), w.name(goal[n][0], goal[n][1] - 1, goal[n][2])) for n in bad})
gunbad = [g for g in guns if not any((g[0] + a, g[1] + c, g[2] + b) in seen for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0))]; print("guns", len(guns), "unreachable", gunbad)
print("road", len(prof), "heights", prof[0], prof[-1], "cut/fill max", max(abs(a - b) for a, b in zip(prof, raw)))
json.dump({"guns": guns, "goals": goal, "protect": [[CX - 48, G - 14, CZ - 48, CX + 53, G + 70, CZ + 48], [-252, 55, CZ + 48, -205, 90, -110]], "road": [[round(x), h, z] for x, (_, z), h in zip(xs, line, prof)]}, open(HERE + "/out/layout.json", "w"))
import castle_preview; castle_preview.render(S, CX, CZ, G, HERE + "/out")
if len(sys.argv) > 1 and sys.argv[1] == "section":                # debug: vertical cut along v at a given u
    u = int(sys.argv[2])
    for y in range(6, -12, -1): print(f"{y:4}", "".join({"air": ".", "void": " ", "stone_brick_stairs": "/", "dark_oak_fence": "f"}.get(N(u, y, v).split(":")[-1], "#") for v in range(-24, 8)))
