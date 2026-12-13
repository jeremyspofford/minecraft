#!/usr/bin/env python3
"""The Las Vegas Strip in the south-east desert: thirteen casinos along one street, the Sphere, the wheel, the welcome sign and the Fremont light roof.  All machines are free play.
West side from the south: Luxor, Excalibur, New York New York, Bellagio, Caesars Palace, Treasure Island.  East side: MGM Grand, Paris, Flamingo, The Venetian, Sphere, Circus Circus, The Strat.
usage: PYTHONPATH=tools/pylibs python3 tools/areas/vegas_build.py [preview]   -> out/vegas_BP, out/vegas_place_cmds.txt, vegas_layout.json"""
from kit import *
sys.path.insert(0, HERE + "/../neon"); from designs import screen, lift, AD, SIGN, GLOW
OUT = HERE + "/out/vegas_BP"; shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
g = Ground(HERE + "/data/hmap_desert.txt"); S = Scene(874, 466, 985, 660, 50, 175); T = Site(S, g, 77); rng = T.rng
CX, G, ZN, ZS = 930, 66, 478, 646; goals, lifts = {}, {}
T.pad(lambda x, z: max(abs(x - CX) - 47, ZN - z, z - ZS), (874, ZN - 9, 985, ZS + 9), G, 8, lambda x, z: "sand" if abs(x - CX) > 46 else "smooth_sandstone", "sandstone")
B, F = S.set, S.fill
# ---------------------------------------------------------------- the street
for z in range(ZN, ZS + 1):
    for x in range(CX - 8, CX + 9):
        a = abs(x - CX); B(x, G, z, "yellow_concrete" if a == 0 and z % 6 < 3 else "black_concrete" if a <= 4 else "smooth_stone" if a > 5 else "polished_andesite")
for z in range(ZN + 4, ZS - 2, 12):                                                # palms with light rings, in pairs
    for s in (-1, 1):
        x = CX + 6 * s; F(x, G + 1, z, x, G + 6, z, "jungle_log"); B(x, G + 3, z, "neon:pink" if z % 24 else "neon:cyan"); L = 'jungle_leaves ["persistent_bit"=true]'; B(x, G + 7, z, L)
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)): F(x + dx, G + 7, z + dz, x + 2 * dx, G + 7, z + 2 * dz, L); B(x + 3 * dx, G + 6, z + 3 * dz, L)
for z in (505, 560, 600):                                                          # zebra crossings
    for x in range(CX - 4, CX + 5, 2): F(x, G, z, x, G, z + 3, "white_concrete")
def car(x, z, c, d):
    F(x, G + 1, z, x + 1, G + 1, z + 4, f"{c}_concrete"); F(x, G + 2, z + 1, x + 1, G + 2, z + 3, "black_stained_glass"); e = z if d < 0 else z + 4; o = z + 4 if d < 0 else z; F(x, G + 1, e, x + 1, G + 1, e, "neon:white"); F(x, G + 1, o, x + 1, G + 1, o, "neon:red")
for x, z, c, d in ((932, 490, "yellow", -1), (927, 520, "red", 1), (932, 545, "white", -1), (927, 577, "blue", 1), (932, 615, "pink", -1)): car(x, z, c, d)
# ---------------------------------------------------------------- helpers: side "W" lots face east, "E" lots face west; d = depth behind the pavement
class Lot:
    def __init__(self, side, zc): self.s = -1 if side == "W" else 1; self.zc = zc; self.face = "E" if side == "W" else "W"; self.back = "W" if side == "W" else "E"
    def x(self, d): return CX + self.s * (9 + d)
    def f(self, d1, y1, w1, d2, y2, w2, b): F(self.x(d1), G + y1, self.zc + w1, self.x(d2), G + y2, self.zc + w2, b)
    def p(self, d, y, w, b): B(self.x(d), G + y, self.zc + w, b)
    def left(self, w): return self.zc + (w if self.face == "E" else -w)              # z of a point w blocks to the left of the middle, seen from the street
    def sign(self, d, y, name, w=0, kind="sign"):                                     # centred screen on a dark backing
        n = {"sign": 6, "ad": 4, "tv": 4}[kind]; h = {"sign": 2, "ad": 3, "tv": 3}[kind]; z0 = self.left(w + n // 2 - (0 if self.face == "E" else 1)) if self.face == "W" else self.left(w + n // 2 - 1)
        zz = [z0 + (-k if self.face == "E" else k) for k in range(n)]; F(self.x(d + 1), G + y - 1, min(zz) - 1, self.x(d + 1), G + y + h, max(zz) + 1, "black_concrete"); screen(S, self.x(d), G + y, z0, self.face, kind, SIGN.get(name, AD.get(name, 0)))
def shell(L, d1, w1, d2, w2, h, wall, win=None, every=4, top=None):                       # hollow tower with window bands
    L.f(d1, 1, w1, d2, h, w2, "air")
    for y in range(1, h + 1):
        glass = win and y > 6 and y % every != 0; m = win if glass else wall
        L.f(d1, y, w1, d1, y, w2, m); L.f(d2, y, w1, d2, y, w2, m); L.f(d1, y, w1, d2, y, w1, m); L.f(d1, y, w2, d2, y, w2, m)
    for d in (d1, d2):
        for w in (w1, w2): L.f(d, 1, w, d, h, w, wall)
    L.f(d1, h + 1, w1, d2, h + 1, w2, top or wall)
def hall(L, name, d1, w1, d2, w2, carpet, light="neon:yellow", h=6, door=True):           # casino floor: machines in rows, tables, a bar with a news TV
    L.f(d1, 0, w1, d2, 0, w2, carpet[0])
    for d in range(d1, d2 + 1):
        for w in range(w1, w2 + 1):
            if (d * 3 + w * 5) % 7 == 0: L.p(d, 0, w, carpet[1])
    L.f(d1, 1, w1, d2, h, w2, "air"); L.f(d1, h + 1, w1, d2, h + 1, w2, "black_concrete")
    for d in range(d1 + 2, d2, 4):
        for w in range(w1 + 2, w2, 4): L.p(d, h + 1, w, light)
    wm = (w1 + w2) // 2; f = {"E": "east", "W": "west"}[L.face]
    for d in range(d1 + 3, d2 - 3, 4):                                                        # rows of machines left and right of the aisle, facing it
        for w, ff in ((w1 + 2, "south"), (w2 - 2, "north")):
            for k in (0, 1):
                if abs(w - wm) > 2: L.p(d + k, 1, w, "polished_blackstone"); L.p(d + k, 2, w, f'neon:slot ["minecraft:cardinal_direction"="{ff}"]'); L.p(d + k, 1, w + (1 if ff == "south" else -1), stair("crimson", "N" if ff == "south" else "S"))
    if d2 - d1 > 9 and w2 - w1 > 9:
        for s in (-1, 1):
            if abs(s * 3) < (w2 - w1) // 2 - 3: L.f(d2 - 5, 1, wm + s * 4 - 1, d2 - 4, 1, wm + s * 4 + 1, "green_wool"); L.f(d2 - 6, 1, wm + s * 4 - 1, d2 - 6, 1, wm + s * 4 + 1, stair("dark_oak", "E" if L.s < 0 else "W"))
    L.sign(d2 - 1, 3, "", 0, "tv")
    if door: goals[name] = (L.x(d1 + 1), G + 1, L.zc + wm)
def door(L, d1, d2, w, hw=1, h=4, floor="red_concrete"):
    L.f(d1, 1, w - hw, d2, h, w + hw, "air"); L.f(-1, 0, w - hw, d2, 0, w + hw, floor)
def elevator(L, name, d, w, floors):                                                        # column of lift buttons on a solid post; stand beside it on the street side
    L.f(d + 1, 1, w, d + 1, floors[-1] + 2, w, "gray_concrete")
    for y in floors: L.f(d - 1, y + 1, w, d, y + 3, w, "air")
    lift(S, L.x(d + 1), [G + y + 2 for y in floors], L.zc + w, L.face); lifts[name] = [[L.x(d), G + y + 1, L.zc + w] for y in floors]
# ---------------------------------------------------------------- Luxor: black glass pyramid with the light beam, obelisk and a small sphinx
L = Lot("W", 620); H = 15
for k in range(H + 1):
    a = H - k; L.f(6 + k, 1 + k, -a, 36 - k, 1 + k, a, "black_stained_glass" if k % 4 else "gray_concrete")
    if 0 < k and a > 1: L.f(6 + k + 1, 1 + k, -a + 1, 36 - k - 1, 1 + k, a - 1, "air")
for s in (-1, 1):
    for k in range(H): [L.p(d, 1 + k, s * (H - k), "neon:white") for d in (6 + k, 36 - k)]
L.f(7, 1, -14, 35, 1, 14, "air"); hall(L, "luxor", 9, -9, 32, 9, ("yellow_terracotta", "lapis_block"), h=5); L.f(9, 6, -9, 32, 6, 9, "black_concrete"); [L.p(d, 6, w, "neon:yellow") for d in range(11, 32, 4) for w in range(-7, 8, 4)]
L.f(8, 1, -10, 8, 5, 10, "cut_sandstone"); L.f(33, 1, -10, 33, 5, 10, "cut_sandstone"); [L.f(8, 1, s * 10, 33, 5, s * 10, "cut_sandstone") for s in (-1, 1)]; door(L, 5, 9, 0, 1, 4, "yellow_concrete")
L.f(20, 13, -1, 22, 13, 1, "iron_block"); L.f(20, 14, -1, 22, 16, 1, "air"); L.p(21, 14, 0, "beacon"); L.f(21, 15, 0, 21, 16, 0, "white_stained_glass"); L.sign(5, 6, "luxor"); L.f(6, 5, -4, 7, 8, 4, "cut_sandstone")
L.f(2, 1, -9, 3, 9, -8, "smooth_sandstone"); L.f(2, 10, -9, 2, 11, -9, "gold_block")
L.f(1, 1, 7, 6, 2, 10, "sandstone"); L.f(1, 3, 8, 2, 5, 9, "smooth_sandstone"); L.p(1, 5, 8, "lapis_block"); L.p(1, 5, 9, "lapis_block"); L.f(3, 3, 8, 6, 3, 9, "sandstone")
# ---------------------------------------------------------------- Excalibur: white castle with coloured cone roofs
L = Lot("W", 591); shell(L, 8, -11, 30, 11, 12, "white_concrete", None); hall(L, "excalibur", 9, -10, 29, 10, ("blue_wool", "red_wool")); door(L, 7, 8, 0, 2, 4, "gray_concrete"); L.sign(7, 7, "excalibur")
for d in range(8, 31): [L.p(d, 13, w, "white_concrete" if d % 2 else "air") for w in (-11, 11)]
for w in range(-11, 12): [L.p(d, 13, w, "white_concrete" if w % 2 else "air") for d in (8, 30)]
def turret(d, w, r, h, c):
    for a in range(-r, r + 1):
        for b in range(-r, r + 1):
            q = math.hypot(a, b)
            if q <= r + .3: L.f(d + a, 1, w + b, d + a, h, w + b, "white_concrete"); [L.p(d + a, h + 1 + k, w + b, f"{c}_concrete") for k in range(r * 2 + 3) if q <= (r + 1) * (1 - k / (r * 2 + 3))]
            if .8 * r < q <= r + .3 and (a + b) % 3 == 0: L.p(d + a, h - 2, w + b, "neon:yellow")
    L.p(d, h + r * 2 + 4, w, "neon:" + (c if c in GLOW else "white"))
for d, w, r, h, c in ((8, -11, 2, 16, "red"), (8, 11, 2, 16, "blue"), (30, -11, 2, 22, "blue"), (30, 11, 2, 22, "red"), (34, 0, 3, 30, "orange"), (34, -8, 2, 25, "red"), (34, 8, 2, 25, "blue"), (8, -5, 1, 14, "orange"), (8, 5, 1, 14, "orange")): turret(d, w, r, h, c)
L.f(3, -1, -11, 5, 0, 11, "water"); L.f(3, -2, -11, 5, -2, 11, "stone"); L.f(3, 0, -2, 5, 0, 2, "spruce_planks")
# ---------------------------------------------------------------- New York New York: skyline, statue and a coaster loop
L = Lot("W", 566); L.f(8, 1, -11, 34, 7, 11, "stone_bricks"); hall(L, "newyork", 9, -10, 30, 10, ("gray_wool", "yellow_wool"), h=5); door(L, 7, 8, 0, 1, 4, "gray_concrete")
for d, w, r, h, m, gl in ((13, -7, 3, 30, "smooth_sandstone", "light_blue_stained_glass"), (13, 7, 3, 24, "red_terracotta", "yellow_stained_glass"), (22, 0, 4, 44, "light_gray_concrete", "light_blue_stained_glass"), (30, -7, 3, 34, "quartz_block", "black_stained_glass"), (30, 7, 3, 38, "brown_terracotta", "yellow_stained_glass")):
    for y in range(7, h + 1): L.f(d - r, y, w - r, d + r, y, w + r, m); [L.f(d - r, y, w + k, d + r, y, w + k, gl) or L.f(d + k, y, w - r, d + k, y, w + r, gl) for k in range(-r + 1, r, 2)] if y % 3 and y < h - 1 else None
    for k in range(1, r + 2): L.f(d - r + k, h + k, w - r + k, d + r - k, h + k, w + r - k, m)
    L.f(d, h + r, w, d, h + r + 6, w, "iron_bars"); L.p(d, h + r + 7, w, "neon:red")
L.sign(7, 8, "newyork"); cop = "waxed_oxidized_copper"
L.f(1, 1, 8, 5, 4, 12, "smooth_stone"); L.f(2, 5, 9, 4, 11, 11, cop); L.f(2, 12, 9, 4, 13, 11, cop); L.f(3, 14, 10, 3, 15, 10, cop); [L.p(d, 16, w, cop) for d, w in ((2, 10), (4, 10), (3, 9), (3, 11), (3, 10))]; L.f(3, 12, 8, 3, 17, 8, cop); L.p(3, 18, 8, "neon:orange"); L.f(1, 10, 12, 2, 12, 12, cop)
for i in range(200):                                                                         # the red coaster runs round the towers (decoration)
    t = i / 200 * 2 * math.pi; d, w, y = 20 + 17 * math.cos(t), 11.5 * math.sin(t), 13 + 3 * math.sin(3 * t); d, w, y = round(d), round(w), round(y)
    if air(S.get(L.x(d), G + y, L.zc + w)): L.p(d, y, w, "red_concrete"); (L.f(d, 8, w, d, y - 1, w, "iron_bars") if i % 25 == 0 and air(S.get(L.x(d), G + y - 1, L.zc + w)) else None)
# ---------------------------------------------------------------- Bellagio: lake with the fountain show, curved hotel
L = Lot("W", 532); FL = (L.x(8), G + 1, 532)
for d in range(0, 18):
    for w in range(-16, 17):
        q = ((d - 8.5) / 8.4) ** 4 + (w / 15.6) ** 4
        if q < 1: L.f(d, -4, w, d, -4, w, "light_blue_concrete"); L.f(d, -3, w, d, 0, w, "water"); L.p(d, -5, w, "sandstone")
        elif q < 1.35: L.p(d, 0, w, "quartz_block"); L.p(d, 1, w, "birch_fence") if 1 < q < 1.2 and d < 15 else None
for k in range(-4, 5): L.p(8, -3, k * 3, "sea_lantern"); L.p(5, -3, k * 3, "sea_lantern")
for w in range(-16, 17):
    c = round((w / 16) ** 2 * 7); d1 = 28 - c
    for y in range(1, 33): m = "smooth_sandstone" if y % 4 == 0 or y < 8 or w % 4 == 0 else "light_blue_stained_glass"; L.p(d1, y, w, m); L.p(d1 + 8, y, w, m); L.f(d1 + 1, y, w, d1 + 7, y, w, "air" if y < 8 else "smooth_sandstone") if abs(w) < 16 else L.f(d1, y, w, d1 + 8, y, w, "smooth_sandstone")
    L.f(d1, 33, w, d1 + 8, 33, w, "smooth_sandstone"); L.p(d1, 34, w, "neon:yellow"); L.f(d1 + 1, 0, w, d1 + 7, 0, w, "quartz_block")
for w in range(-15, 16): c = round((w / 16) ** 2 * 7); L.f(29 - c, 8, w, 35 - c, 8, w, "quartz_block"); (L.p(32 - c, 8, w, "neon:yellow") if w % 4 == 0 else None)
for w in (-9, -6, -3, 3, 6, 9): c = round((w / 16) ** 2 * 7); L.p(34 - c, 1, w, "polished_blackstone"); L.p(34 - c, 2, w, 'neon:slot ["minecraft:cardinal_direction"="east"]')
for w in (-12, 12): c = round((w / 16) ** 2 * 7); L.f(31 - c, 1, w, 32 - c, 1, w, "green_wool")
L.f(33, 1, 0, 33, 4, 0, "stripped_birch_log"); [L.p(33 + a, 5, b, rng.choice(["magenta_stained_glass", "orange_stained_glass", "light_blue_stained_glass"])) for a in (-1, 0, 1) for b in (-1, 0, 1)]      # the glass flower
door(L, 27, 29, 0, 2, 4, "quartz_block"); L.sign(27, 6, "bellagio"); L.f(18, 0, -16, 27, 0, 16, "smooth_sandstone"); [L.f(d1, 0, s * 16 - (s > 0), d1, 0, s * 16 + (s < 0), "quartz_block") for d1 in range(-1, 19) for s in (-1, 1)]; [L.f(0, 0, s * 17, 20, 0, s * 18, "smooth_stone") for s in (-1, 1)]
for w in range(-16, 17): c = round((w / 16) ** 2 * 7); L.f(28 - c, 0, w, 36 - c, 0, w, "quartz_block")
goals["bellagio"] = (L.x(30), G + 1, 532)
# ---------------------------------------------------------------- Caesars Palace: columns, pediment, fountain and a round temple
L = Lot("W", 504); shell(L, 12, -9, 30, 9, 11, "quartz_block"); hall(L, "caesars", 13, -8, 29, 8, ("red_wool", "quartz_block")); door(L, 10, 12, 0, 2, 4, "quartz_block"); L.f(9, 0, -9, 11, 0, 9, "quartz_block")
for w in (-9, -6, -3, 3, 6, 9): L.f(10, 1, w, 10, 8, w, "quartz_pillar"); L.p(10, 8, w, "chiseled_quartz_block")
L.f(9, 9, -10, 12, 9, 10, "smooth_quartz"); [L.f(9, 10 + k, -9 + 2 * k, 12, 10 + k, 9 - 2 * k, "smooth_quartz") for k in range(5)]; L.sign(8, 10, "caesars"); shell(L, 18, -8, 30, 8, 34, "quartz_block", "light_blue_stained_glass"); L.f(19, 7, -7, 29, 7, 7, "black_concrete"); [L.p(d, 7, w, "neon:yellow") for d in range(20, 30, 4) for w in range(-6, 8, 4)]; L.f(18, 1, -7, 18, 6, 7, "air"); L.f(17, 7, -9, 18, 11, 9, "quartz_block")
L.f(18, 35, -8, 30, 35, 8, "quartz_block"); [L.f(d, 36, w, d, 38, w, "quartz_pillar") for d in (18, 24, 30) for w in (-8, 0, 8) if (d, w) != (24, 0)]; L.f(17, 39, -9, 31, 39, 9, "smooth_quartz"); L.f(19, 40, -7, 29, 40, 7, "smooth_quartz"); L.f(22, 41, -2, 26, 42, 2, "gold_block")
for s in (-1, 1): L.f(1, 0, s * 6 - 2, 6, 0, s * 6 + 2, "quartz_block"); L.f(2, 0, s * 6 - 1, 5, 0, s * 6 + 1, "water"); L.f(2, -1, s * 6 - 1, 5, -1, s * 6 + 1, "quartz_block"); L.f(3, 0, s * 6, 3, 3, s * 6, "quartz_pillar"); L.p(3, 4, s * 6, "gold_block")
L.f(31, 1, -5, 31, 1, 5, "quartz_block")
# ---------------------------------------------------------------- Treasure Island: lagoon with a pirate ship
L = Lot("W", 486); shell(L, 20, -8, 34, 8, 26, "orange_terracotta", "yellow_stained_glass"); hall(L, "treasure", 21, -7, 33, 7, ("brown_wool", "gold_block")); door(L, 19, 20, -5, 1, 4, "spruce_planks"); L.sign(19, 9, "treasure")
L.f(0, -4, -3, 17, -4, 8, "sand"); L.f(0, -3, -3, 17, 0, 8, "water"); L.f(-1, 0, -7, 20, 0, -4, "spruce_planks"); [L.p(d, 1, -4, "spruce_fence") for d in range(0, 18) if d % 3]; goals["treasure"] = (L.x(22), G + 1, 481)
for d in range(2, 16):
    hw = 2 if 3 < d < 14 else 1; L.f(d, -1, 3 - hw, d, 1, 3 + hw, "spruce_planks"); L.f(d, 2, 3 - hw, d, 2, 3 + hw, "air"); [L.p(d, 2, 3 + s * hw, "dark_oak_planks") for s in (-1, 1)]
L.f(13, 2, 2, 15, 3, 4, "dark_oak_planks"); L.p(1, 2, 3, "dark_oak_fence")
for d, h in ((5, 13), (10, 15)): L.f(d, 2, 3, d, h, 3, "dark_oak_log"); L.f(d, 5, 0, d, 8, 6, "black_wool"); L.f(d, 10, 1, d, 12, 5, "black_wool"); L.f(d, 2, 3, d, h, 3, "dark_oak_log"); L.p(d - 1, 7, 2, "white_wool"); L.p(d - 1, 7, 4, "white_wool"); L.p(d - 1, 6, 3, "white_wool")
L.p(10, 16, 3, "neon:red"); L.f(6, 1, -3, 6, 1, 0, "spruce_planks"); L.f(6, 2, 1, 6, 2, 1, "air")
# ---------------------------------------------------------------- MGM Grand: green glass tower and the golden lion
L = Lot("E", 626); shell(L, 10, -10, 34, 10, 30, "green_concrete", "lime_stained_glass", top="green_concrete"); hall(L, "mgm", 11, -9, 33, 9, ("green_wool", "gold_block"), "neon:lime"); door(L, 9, 10, 0, 2, 4, "gold_block"); L.sign(9, 8, "mgm"); [L.f(d, 1, w, d, 31, w, "neon:lime") for d in (10, 34) for w in (-10, 10)]
L.f(2, 1, 5, 7, 2, 8, "smooth_stone"); L.f(3, 3, 5, 7, 5, 8, "gold_block"); L.f(2, 3, 5, 2, 3, 5, "gold_block"); L.f(2, 3, 8, 2, 3, 8, "gold_block"); L.f(2, 6, 4, 5, 9, 9, "raw_gold_block"); L.f(1, 6, 5, 3, 8, 8, "gold_block"); L.p(1, 8, 5, "black_concrete"); L.p(1, 8, 8, "black_concrete"); L.f(1, 6, 6, 1, 6, 7, "black_concrete")
elevator(L, "mgm roof", 31, 8, [0, 31]); L.f(32, 8, 8, 32, 31, 8, "gray_concrete"); [L.f(30, y, 8, 31, y, 8, "air") for y in (32, 33)]; [L.f(d, 32, w, d, 32, w, "lime_stained_glass_pane") for d in range(10, 35) for w in (-10, 10)]; [L.p(d, 32, w, "lime_stained_glass_pane") for d in (10, 34) for w in range(-10, 11)]
# ---------------------------------------------------------------- Paris: the Eiffel Tower with a lift, the balloon and the hotel
L = Lot("E", 600); IR = "brown_terracotta"; ec = 14
def leg(y): return 10 - 5.2 * (y / 14) if y <= 14 else 4.8 - 2.6 * ((y - 14) / 14) if y <= 28 else max(.6, 2.2 - 1.8 * ((y - 28) / 24))
for y in range(1, 58):
    r = leg(y); t = 2 if y < 14 else 1 if y < 28 else 0; R = round(r)
    for a in range(-R, R + 1):
        for b in range(-R, R + 1):
            corner = abs(a) >= R - t and abs(b) >= R - t; brace = y > 28 and max(abs(a), abs(b)) == R or 14 < y and max(abs(a), abs(b)) == R and (a + b + y) % 3 == 0
            if corner or brace: L.p(ec + a, y, b, IR)
for y, r in ((14, 6), (28, 4), (46, 2)): L.f(ec - r, y, -r, ec + r, y, r, "brown_concrete"); [L.p(ec + a, y + 1, b, "iron_bars") for a in range(-r, r + 1) for b in range(-r, r + 1) if max(abs(a), abs(b)) == r]; L.f(ec - r + 1, y + 1, -r + 1, ec + r - 1, y + 3, r - 1, "air"); [L.p(ec + a, y, b, "neon:yellow") for a in (-r, r) for b in (-r, r)]
for k in range(-6, 7): h = round(math.sqrt(max(0, 49 - k * k))) + 3; [L.p(ec + s * 8, h, k, "neon:yellow") for s in (-1, 1) if h < 13]
L.f(ec, 58, 0, ec, 62, 0, "iron_bars"); L.p(ec, 63, 0, "neon:white"); L.f(ec + 2, 1, 0, ec + 2, 30, 0, "gray_concrete"); elevator(L, "eiffel", ec + 1, 0, [0, 14, 28]); L.f(ec - 10, 0, -10, ec + 10, 0, 10, "smooth_stone")
shell(L, 27, -11, 37, 11, 24, "white_concrete", "light_blue_stained_glass", top="blue_concrete"); hall(L, "paris", 28, -10, 36, 10, ("blue_wool", "white_wool")); door(L, 26, 27, 0, 1, 4, "smooth_stone"); L.sign(26, 7, "paris"); L.f(28, 25, -9, 36, 26, 9, "blue_concrete"); L.f(-1, 0, -1, 27, 0, 1, "polished_andesite"); L.f(ec + 2, 0, 0, ec + 2, 0, 0, "smooth_stone")
for a in range(-4, 5):
    for b in range(-4, 5):
        for c in range(-4, 5):
            if a * a + b * b + c * c < 18: L.p(4 + a, 17 + c, 10 + b, "blue_wool" if (a + b) % 4 < 2 else "yellow_wool")
L.f(4, 9, 10, 4, 12, 10, "iron_chain"); L.f(3, 7, 9, 5, 8, 11, "oak_planks"); L.f(4, 1, 10, 4, 6, 10, "iron_bars")
# ---------------------------------------------------------------- Flamingo, with the giant bird; the High Roller wheel stands behind it
L = Lot("E", 577); shell(L, 9, -7, 20, 8, 22, "pink_concrete", "magenta_stained_glass"); hall(L, "flamingo", 10, -6, 19, 7, ("pink_wool", "magenta_wool"), "neon:pink"); door(L, 8, 9, 0, 1, 4, "pink_concrete"); L.sign(8, 8, "flamingo"); L.f(9, 23, -7, 20, 23, 8, "neon:pink")
L.f(4, 1, -5, 4, 5, -5, "orange_concrete"); L.f(2, 6, -7, 6, 8, -4, "pink_concrete"); L.f(6, 7, -6, 8, 8, -5, "magenta_concrete"); L.f(2, 9, -6, 2, 13, -6, "pink_concrete"); L.f(1, 13, -6, 2, 14, -6, "pink_concrete"); L.p(0, 13, -6, "black_concrete"); L.p(1, 14, -6, "white_concrete")
wd, wy = 30, 17
for i in range(360):
    a = math.radians(i); L.p(wd, round(wy + 14 * math.sin(a)), round(14 * math.cos(a)) , "white_concrete" if i % 30 > 4 else "neon:cyan"); L.p(wd, round(wy + 13 * math.sin(a)), round(13 * math.cos(a)), "neon:purple") if i % 10 < 4 else None
for i in range(0, 360, 30):
    a = math.radians(i); [L.p(wd, round(wy + q * math.sin(a)), round(q * math.cos(a)), "iron_bars") for q in range(2, 13)]; y, w = round(wy + 16 * math.sin(a)), round(16 * math.cos(a)); (L.f(wd - 1, y - 1, w - 1, wd + 1, y + 1, w + 1, "light_blue_stained_glass") if y > 1 else None)
for s in (-1, 1): [L.p(wd + s * 3, y, round((wy - y) * .45) * t, "white_concrete") for y in range(1, wy + 1) for t in (-1, 1)]; L.f(wd, wy, 0, wd + s * 3, wy, 0, "white_concrete")
# ---------------------------------------------------------------- The Venetian: canal, bridge, gondola, bell tower
L = Lot("E", 549); shell(L, 12, -10, 34, 10, 26, "smooth_sandstone", "yellow_stained_glass", top="hardened_clay"); hall(L, "venetian", 13, -9, 33, 9, ("cyan_wool", "yellow_wool")); door(L, 11, 12, 0, 1, 4, "smooth_sandstone"); L.sign(11, 7, "venetian")
L.f(3, -3, -11, 7, -3, 11, "sandstone"); L.f(3, -2, -11, 7, 0, 11, "water"); [L.f(d, 0, -12, d, 0, 12, "quartz_block") for d in (2, 8)]; [L.f(3, -2, s * 12, 7, 0, s * 12, "quartz_block") for s in (-1, 1)]
for k, h2 in enumerate((1, 2, 2, 2, 2, 2, 1)):
    d = 2 + k; L.f(d, h2 // 2, -1, d, h2 // 2, 1, "smooth_quartz"); (L.f(d, 1, -1, d, 1, 1, slab("smooth_quartz" if False else "quartz")) if h2 == 1 else None); [L.p(d, 1 + (h2 == 2), w, "birch_fence") for w in (-2, 2) if h2 == 2]; [L.p(d, 1, w, "smooth_quartz") for w in (-2, 2)]
for d, w in ((5, 6),): L.f(d, 0, w - 2, d, 0, w + 2, "black_concrete"); L.p(d, 1, w - 3, "black_concrete"); L.p(d, 1, w + 3, "black_concrete"); L.p(d, 1, w, "red_wool"); L.p(d, 2, w + 3, "neon:yellow")
L.f(1, 1, -10, 1, 1, -10, "quartz_block"); L.f(9, 1, -10, 11, 26, -8, "brick_block"); L.f(9, 27, -10, 11, 29, -8, "air"); [L.f(d, 27, w, d, 29, w, "quartz_pillar") for d in (9, 11) for w in (-10, -8)]; L.p(10, 29, -9, "bell") if False else L.p(10, 28, -9, "gold_block"); [L.f(9 + k, 30 + 2 * k, -10 + k, 11 - k, 31 + 2 * k, -8 - k, "waxed_oxidized_copper") for k in (0, 1)]; L.p(10, 34, -9, "neon:yellow")
# ---------------------------------------------------------------- Sphere: a giant smiling ball, news screens and a light show inside
L = Lot("E", 523); SR, sd, sy = 12.6, 17, 11
for a in range(-13, 14):
    for b in range(-13, 14):
        for c in range(-13, 14):
            q = math.sqrt(a * a + b * b + c * c)
            if q > SR: continue
            if sy + c < 1: continue
            if q > SR - 1.15:
                m = "neon:yellow"; face = a < -5                                                        # the street side carries the face
                if face and ((b - 4) ** 2 + (c - 4) ** 2 < 4 or (b + 4) ** 2 + (c - 4) ** 2 < 4): m = "black_concrete"
                elif face and 6.2 < math.hypot(b, c - 1) < 8 and c < -1 and abs(b) < 7: m = "black_concrete"
                elif not face: m = ("neon:purple", "neon:blue", "neon:cyan", "neon:pink")[int((math.atan2(b, a) + math.pi) * 3 + c * .25) % 4]
                L.p(sd + a, sy + c, b, m)
            else: L.p(sd + a, sy + c, b, "air" if c > -sy + 0 or sy + c >= 1 else "black_concrete")
for a in range(-8, 9):
    for b in range(-8, 9):
        if math.hypot(a, b) < 8: L.p(sd + a, 0, b, "black_concrete" if (a + b) % 4 else "neon:purple")
L.f(3, 1, -1, sd - 4, 4, 1, "air"); L.f(8, 1, -2, 10, 5, -2, "black_concrete"); L.f(8, 1, 2, 10, 5, 2, "black_concrete"); L.f(8, 5, -2, 10, 5, 2, "black_concrete"); L.f(-1, 0, -1, sd, 0, 1, "gray_concrete"); L.f(-1, 0, -8, 4, 0, 8, "smooth_stone")
for w in (-4, 0, 4): L.sign(sd + 8, 8, "", w, "tv") if abs(w) < 5 else None
L.f(sd + 9, 5, -7, sd + 9, 13, 7, "black_concrete") if False else None
for s in (-1, 1): [L.f(sd + d, 1, s * 4 - 1, sd + d, 1, s * 4 + 1, stair("crimson", "W" if L.s > 0 else "E")) for d in (-2, 1, 4)]
L.sign(2, 2, "sphere", 8); L.f(3, 1, 4, 3, 1, 12, "black_concrete"); goals["sphere"] = (L.x(sd - 3), G + 1, 523)
# ---------------------------------------------------------------- Circus Circus: striped big top with a ring and seats
L = Lot("E", 503)
for a in range(-9, 10):
    for b in range(-8, 9):
        q = math.hypot(a, b * 9 / 8.5); c = "pink_concrete" if int((math.atan2(b, a) + math.pi) / math.pi * 10) % 2 else "white_concrete"
        if q <= 9.3:
            L.p(16 + a, 0, b, "red_concrete" if 3.6 < q < 4.8 else "sand" if q < 3.6 else "pink_wool"); h = 6 + round((9.3 - q) * .95); L.f(16 + a, 1, b, 16 + a, h, b, "air"); L.p(16 + a, h, b, c); (L.f(16 + a, 1, b, 16 + a, h, b, c) if q > 8.3 else None)
L.f(16, 15, 0, 16, 18, 0, "iron_bars"); L.p(16, 19, 0, "neon:pink"); L.f(16, 10, 0, 16, 13, 0, "iron_chain"); L.p(16, 9, 0, "sea_lantern"); door(L, 6, 8, 0, 1, 4, "red_concrete"); L.sign(5, 6, "circus"); goals["circus"] = (L.x(10), G + 1, 503); [L.p(12 + k * 4, 5, w, "neon:pink") for k in (0, 1, 2) for w in (-5, 5)]
[L.p(16 + a, 1, b, stair("crimson", "N" if b < 0 else "S")) for a in range(-3, 4) for b in (-6, 6)]; L.f(6, 5, -4, 6, 8, 4, "red_concrete")
shell(L, 27, -7, 36, 7, 16, "white_concrete", "pink_stained_glass", top="pink_concrete")
# ---------------------------------------------------------------- The Strat: the tall tower with a lift and an open deck
L = Lot("E", 486); tc, TH = 22, 78; L.f(10, 1, -7, 34, 7, 7, "light_gray_concrete"); hall(L, "strat", 11, -6, 33, 6, ("black_wool", "red_wool"), "neon:red", h=5); door(L, 9, 10, -2, 1, 4, "red_concrete"); L.sign(9, 8, "strat")
for y in range(6, TH):
    r = 3 if y < 30 else 2
    for a in range(-r, r + 1):
        for b in range(-r, r + 1):
            if abs(a) == r or abs(b) == r: L.p(tc + a, y, b, "white_concrete" if not (abs(a) == r and abs(b) == r) else "light_gray_concrete") if y > 7 else None
            elif y > 8: L.p(tc + a, y, b, "air")
L.f(tc - 3, 1, -3, tc + 3, 6, 3, "air"); L.f(tc - 1, 1, -1, tc + 1, TH + 6, 1, "white_concrete")
for y, r in ((TH - 6, 4), (TH - 5, 5), (TH - 4, 6), (TH - 3, 7), (TH - 2, 8), (TH - 1, 8), (TH, 8)):
    for a in range(-r, r + 1):
        for b in range(-r, r + 1):
            if math.hypot(a, b) <= r + .3: L.p(tc + a, y, b, "red_concrete" if y == TH - 2 else "smooth_stone" if y == TH else "white_concrete")
for a in range(-8, 9):
    for b in range(-8, 9):
        q = math.hypot(a, b)
        if q <= 8.3: L.f(tc + a, TH + 1, b, tc + a, TH + 4, b, "air"); (L.f(tc + a, TH + 1, b, tc + a, TH + 2, b, "glass") if q > 7.3 else None); L.p(tc + a, TH + 5, b, "white_concrete" if q < 7.4 else "neon:red")
L.f(tc - 1, TH + 1, -1, tc + 1, TH + 5, 1, "white_concrete"); L.f(tc, TH + 6, 0, tc, TH + 20, 0, "iron_bars"); L.p(tc, TH + 21, 0, "neon:red"); [L.p(tc + a, TH + 5, b, "neon:white") for a in (-4, 4) for b in (-4, 4)]
lift(S, L.x(tc - 1), [G + 2, G + TH + 2], 486, L.face); lifts["strat"] = [[L.x(tc - 2), G + 1, 486], [L.x(tc - 2), G + TH + 1, 486]]; L.sign(10, 13, "casino") if False else None; goals["strat"] = (L.x(12), G + 1, 484); L.f(11, 6, -6, 33, 6, 6, "black_concrete"); [L.p(d, 6, w, "neon:red") for d in range(12, 33, 4) for w in (-4, 4)]; [L.f(tc + a, 6, b, tc + a, 6, b, "white_concrete") for a in (-1, 0, 1) for b in (-1, 0, 1)]
# ---------------------------------------------------------------- Fremont light roof over the north end, welcome sign in the south
for z in range(ZN + 2, ZN + 21):
    for a in range(-8, 9): y = 11 + round(3.5 * math.cos(a / 8 * math.pi / 2)); B(CX + a, G + y, z, "neon:" + ("pink", "purple", "blue", "cyan", "lime", "yellow", "orange", "red")[(a + 8 + z) // 2 % 8] if (a + z) % 2 else "black_stained_glass")
    if (z - ZN) % 6 == 2: [F(CX + s * 8, G + 1, z, CX + s * 8, G + 10, z, "iron_block") for s in (-1, 1)]
F(CX - 4, G + 8, ZN + 21, CX + 3, G + 11, ZN + 21, "black_concrete"); screen(S, CX - 3, G + 9, ZN + 22, "S", "sign", SIGN["fremont"]); F(CX - 8, G + 11, ZN + 21, CX + 8, G + 11, ZN + 21, "iron_block") if False else None
for s in (-1, 1): F(CX + s * 5, G + 1, ZS - 4, CX + s * 5, G + 11, ZS - 4, "iron_block"); B(CX + s * 5, G + 12, ZS - 4, "neon:yellow")
F(CX - 5, G + 6, ZS - 4, CX + 5, G + 10, ZS - 4, "black_concrete"); screen(S, CX - 3, G + 7, ZS - 3, "S", "sign", SIGN["welcome"]); screen(S, CX + 2, G + 7, ZS - 5, "N", "sign", SIGN["casino"])
for a in range(-5, 6): B(CX + a, G + 11, ZS - 4, "neon:red" if a % 2 else "neon:white"); B(CX + a, G + 5, ZS - 4, "neon:yellow" if a % 2 else "neon:red") if abs(a) > 2 or True else None
for k in range(3): F(CX - k, G + 14 - 0 + k - 2 + 0, ZS - 4, CX + k, G + 14 + k - 2, ZS - 4, "neon:orange") if False else None
for z, s, a in ((512, -1, "dragon"), (589, 1, "burger"), (613, 1, "cola"), (578, -1, "kart"), (560, 1, "gems")):                                         # adverts on poles at the kerb
    x = CX + s * 8; F(x, G + 1, z, x, G + 5, z, "iron_block"); F(x, G + 6, z - 2, x, G + 8, z + 1, "black_concrete") ; screen(S, x - s, G + 6, z - 2 if s > 0 else z + 1, "W" if s > 0 else "E", "ad", AD[a])
F(CX - 3, G, ZN, CX + 3, G, ZN, "black_concrete"); goals["strip south"] = (CX + 2, G + 1, ZS - 1); goals["strip north"] = (CX, G + 1, ZN + 3)
S.save(OUT, "vegas"); os.replace(OUT + "/place_cmds.txt", HERE + "/out/vegas_place_cmds.txt"); pack(OUT, "Las Vegas pieces", "8d15e3b7-60fa-4c29-b4e1-2a97d0c58f")
json.dump({"lifts": lifts, "show": [FL[0], FL[1], FL[2], 12, True], "goals": goals}, open(HERE + "/vegas_layout.json", "w"))
seen = walkcheck(S, T, (CX, G + 1, ZS - 1), goals)
def isair(x, y, z): return air(S.get(x, y, z))
print("lift stops", {n: [tuple(p) in seen if i == 0 else (isair(*p) and isair(p[0], p[1] + 1, p[2]) and not isair(p[0], p[1] - 1, p[2])) for i, p in enumerate(ps)] for n, ps in lifts.items()})
leak = [(x, y, z) for x in range(874, 986) for z in range(466, 661) for y in range(G - 6, G + 2) if S.get(x, y, z) == "minecraft:water" and any(S.get(x + a, y + b, z + c) in ("minecraft:air",) for a, b, c in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0)))]; print("water next to air:", len(leak), leak[:5])
topmap(S, HERE + "/out/vegas_top.json")
if len(sys.argv) > 1:
    import castle_preview as cp
    C = {"neon:" + k: v for k, v in GLOW.items()}; C.update({"neon:sign": (255, 200, 80), "neon:ad": (120, 200, 255), "neon:tv": (60, 90, 200), "black_stained_glass": (40, 40, 52), "light_blue": (140, 200, 240), "pink": (240, 130, 180), "magenta": (200, 70, 180), "lime": (120, 220, 80), "green_concrete": (60, 120, 50), "sandstone": (222, 206, 156), "sand": (224, 210, 164), "light_gray": (170, 172, 176), "gray_concrete": (84, 88, 94), "white_concrete": (236, 236, 232), "black_concrete": (24, 24, 30), "smooth_stone": (160, 160, 162), "brown_terracotta": (96, 66, 46), "yellow_stained": (240, 220, 110), "orange": (226, 120, 40), "oxidized_copper": (84, 170, 140)})
    C.update(cp.COL); cp.COL.clear(); cp.COL.update(C); os.makedirs(HERE + "/out/pv_vegas", exist_ok=True); cp.render(S, CX, (ZN + ZS) // 2, G, HERE + "/out/pv_vegas", R=90, s=5)
