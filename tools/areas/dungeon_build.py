#!/usr/bin/env python3
"""Castle Stormhold, the deep dungeon: opens from the south wall of the old dungeon room.  Cell block -> lava bridge -> dragon's lair -> treasure vault, and a ladder back up to the cell block.
Everything lies in natural rock under the courtyard (scanned 2026-12-12), 4 or more blocks below the paving.  Local coordinates as in castle_build.py.
usage: PYTHONPATH=tools/pylibs python3 tools/areas/dungeon_build.py   -> out/dungeon_BP, out/dungeon_place_cmds.txt"""
from kit import *
CX, CZ, G = -240, -348, 68; OUT = HERE + "/out/dungeon_BP"; shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT); rng = random.Random(5)
S = Scene(-270, -346, -211, -287, 40, 68)
P = lambda u, y, v, b: S.set(CX + u, G + y, CZ + v, b)
F = lambda u1, y1, v1, u2, y2, v2, b: S.fill(CX + u1, G + y1, CZ + v1, CX + u2, G + y2, CZ + v2, b)
MIX = ["deepslate_bricks"] * 7 + ["cracked_deepslate_bricks"] * 2 + ["deepslate_tiles", "cobbled_deepslate", "mossy_cobblestone"]
def room(u1, f, v1, u2, c, v2, floor="deepslate_tiles"):          # interior box; f = floor block, c = top air; one block of lining all round
    for u in range(u1 - 1, u2 + 2):
        for y in range(f, c + 2):
            for v in range(v1 - 1, v2 + 2):
                if u in (u1 - 1, u2 + 1) or v in (v1 - 1, v2 + 1) or y == c + 1: P(u, y, v, rng.choice(MIX))
    F(u1, f, v1, u2, f, v2, floor); F(u1 - 1, f - 1, v1 - 1, u2 + 1, f - 1, v2 + 1, "deepslate_bricks"); F(u1, f + 1, v1, u2, c, v2, "air")
SOUL = 'soul_lantern ["hanging"=true]'; SKULL = "skeleton_skull"; CH = "iron_chain"
def hang(u, c, v, n=1, b=SOUL): F(u, c - n + 1, v, u, c, v, CH) if n else None; P(u, c - n, v, b)
def chest(u, y, v, d): P(u, y, v, f'chest ["minecraft:cardinal_direction"="{d}"]')
# ---- rooms first, openings after
room(-14, -10, 9, 12, -6, 19); room(-28, -20, 8, -17, -5, 34, "blackstone"); room(-15, -20, 21, 17, -9, 34, "polished_blackstone_bricks"); room(20, -20, 24, 27, -15, 32, "polished_deepslate")
room(9, -10, 5, 10, -7, 7); room(14, -10, 14, 15, -7, 22)
F(9, -9, 4, 10, -7, 9, "air"); F(9, -10, 4, 10, -10, 8, "deepslate_tiles"); P(8, -6, 5, "deepslate_bricks")        # the way in, from the old dungeon
# ---- cell block: an aisle with six cells on each side
for s, a, b, front in ((-1, 9, 11, 12), (1, 17, 19, 16)):
    for k in range(6):
        u0 = -14 + k * 4
        F(u0 + 3, -9, a, u0 + 3, -6, b, "deepslate_bricks"); F(u0, -9, front, u0 + 2, -6, front, "iron_bars"); P(u0 + 3, -9, front, "polished_deepslate"); F(u0 + 3, -8, front, u0 + 3, -6, front, "deepslate_bricks")
        if not (s < 0 and k == 5) and (k + (s > 0)) % 2 == 0: F(u0 + 1, -9, front, u0 + 1, -8, front, "air")                     # every other cell stands open
        back = a if s < 0 else b; P(u0, -9, back, "hay_block"); P(u0 + 1, -9, back, rng.choice(["hay_block", "cauldron", "bone_block"])); P(u0 + 2, -9, back, SKULL if k % 2 else "barrel"); P(u0 + 2, -6, back, "web"); hang(u0 + 1, -6, (a + b) // 2, 0)
F(9, -9, 9, 10, -6, 12, "air")                                                                                                  # the entrance corridor runs through the last cell of the north side
for u in (8, 11): F(u, -9, 9, u, -6, 12, "deepslate_bricks")
F(10, -9, 16, 12, -6, 19, "air"); F(10, -9, 18, 12, -9, 19, "dark_oak_planks"); P(11, -9, 17, stair("dark_oak", "N")); F(12, -8, 18, 12, -8, 19, "lantern [\"hanging\"=false]")                  # guard's table
for u in (-12, -4, 4): hang(u, -6, 14, 1)
F(13, -9, 14, 13, -7, 15, "air"); F(13, -10, 14, 13, -10, 15, "deepslate_tiles")
# ---- lava cavern with the L-shaped bridge (railings on both sides)
F(-28, -19, 8, -17, -17, 34, "lava"); F(-15 - 1, -9, 13, -15, -7, 15, "air"); F(-16, -10, 13, -15, -10, 15, "deepslate_tiles")
def plank(u1, v1, u2, v2): F(u1, -10, v1, u2, -10, v2, "polished_blackstone_bricks"); F(u1, -11, v1, u2, -11, v2, "blackstone")
deck = set()
for a in ((-19, 12, -17, 16), (-25, 13, -17, 15), (-25, 13, -23, 30), (-28, 30, -17, 34)):
    plank(*a); deck |= {(u, v) for u in range(a[0], a[2] + 1) for v in range(a[1], a[3] + 1)}
edge = [(u, v) for u in range(-28, -16) for v in range(8, 35) if (u, v) not in deck and any((u + a, v + b) in deck for a in (-1, 0, 1) for b in (-1, 0, 1))]
for u, v in edge: P(u, -10, v, "polished_blackstone_bricks"); P(u, -9, v, "nether_brick_fence")
for u, v in ((-24, 14), (-24, 22), (-21, 14)): F(u, -19, v, u, -12, v, "polished_blackstone_bricks"); [P(u + a, -12, v + b, "polished_blackstone_bricks") for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
for u, v in ((-26, 10), (-19, 20), (-27, 26)): F(u, -19, v, u, -11 - (u % 3), v, "basalt"); P(u, -10 - (u % 3), v, "magma")
for u, v in ((-24, 18), (-24, 26), (-20, 14), (-22, 32)): hang(u, -5, v, 2, LANTH)
# ---- stairs down along the south wall of the lair
F(-16, -9, 32, -16, -7, 33, "air"); F(-16, -10, 32, -16, -10, 33, "polished_blackstone_bricks")
for i in range(10):
    u = -15 + i; F(u, -19, 32, u, -11 - i, 34, "polished_blackstone_bricks") if i < 9 else None
    for v in (32, 33): P(u, -10 - i, v, stair("polished_blackstone_brick", "W")); F(u, -9 - i, v, u, -9, v, "air")
    P(u, -10 - i, 34, "polished_blackstone_bricks"); P(u, -10 - i, 31, "polished_blackstone_bricks"); F(u, -19, 31, u, -10 - i, 31, "polished_blackstone_bricks"); P(u, -9 - i, 31, "nether_brick_fence")
F(-15, -10, 32, -15, -10, 33, stair("polished_blackstone_brick", "W"))
F(-16, -8, 31, -12, -6, 34, "deepslate_bricks"); F(-15, -8, 32, -13, -7, 33, "air"); F(-16, -9, 32, -16, -7, 33, "air")           # head room at the top of the stairs
# ---- the lair: pillars, a hoard of gold and a sleeping dragon curled round it
for u in (-10, -2, 6, 14):
    for v in (22,): F(u, -19, v, u + 1, -9, v + 1, "polished_blackstone_bricks"); P(u, -13, v + 2, "soul_lantern [\"hanging\"=false]"); P(u, -14, v + 2, "polished_blackstone_bricks")
DU, DV = 3, 28
for u in range(-6, 13):
    for v in range(23, 34):
        r = math.hypot((u - DU) / 6.2, (v - DV) / 4.0)
        if r < 1: F(u, -19, v, u, -19 + round(2.6 * (1 - r)), v, rng.choice(["gold_block", "gold_block", "raw_gold_block", "gold_block", "emerald_block"]))
for i in range(130):                                              # body: a ring of scales, thin at the tail, thick at the shoulders
    t = i / 129; a = math.radians(20 + 290 * t); u, v = DU + math.cos(a) * 8.2, DV + math.sin(a) * 4.3; r = .5 + 1.9 * min(1, t * 1.6); y = -19 + r * .7
    for du in range(-3, 4):
        for dv in range(-3, 4):
            for dy in range(0, 5):
                q = (round(u) + du, -19 + dy, round(v) + dv)
                if (q[0] - u) ** 2 + (q[2] - v) ** 2 + (q[1] - y) ** 2 <= r * r + .4 and 21 <= q[2] <= 31: P(*q, "black_concrete" if i % 9 > 2 else "purple_concrete")
    if i % 8 == 0 and r > 1: P(round(u), min(-10, round(y + r) + 1), round(v), "amethyst_block")
hu, hv = round(u), round(v); F(hu - 1, -19, hv, hu + 2, -17, hv + 3, "black_concrete"); F(hu, -19, hv + 3, hu + 1, -18, hv + 5, "black_concrete"); P(hu - 1, -17, hv + 3, "shroomlight"); P(hu + 2, -17, hv + 3, "shroomlight"); P(hu, -18, hv + 6, "bone_block"); P(hu + 1, -18, hv + 6, "bone_block")
for s in (0, 1): F(hu + s * 3 - 1, -16, hv, hu + s * 3 - 1, -15, hv, "bone_block")
for u in (-6, 2, 10): hang(u, -9, 27, 3, LANTH)
for u, v in ((-13, 22), (16, 33), (16, 22), (-4, 33), (8, 33)): P(u, -19, v, SKULL)
# ---- treasure vault behind gold-framed bars
F(18, -19, 27, 19, -17, 29, "air"); F(18, -20, 27, 19, -20, 29, "polished_deepslate"); [F(18, -19, v, 18, -16, v, "gold_block") for v in (26, 30)]; F(18, -16, 26, 18, -16, 30, "gold_block")
for k, b in enumerate(("diamond_block", "emerald_block", "gold_block", "lapis_block", "redstone_block", "amethyst_block", "copper_block", "iron_block")): F(20 + k, -19, 32, 20 + k, -19 + (k % 3), 32, b); F(20 + k, -19, 24, 20 + k, -19 + ((k + 1) % 3), 24, b)
for v in (26, 28, 30): chest(27, -19, v, "west")
F(23, -19, 28, 23, -19, 28, "polished_blackstone"); P(23, -18, 28, "dragon_egg"); [hang(u, -15, 28, 0, LANTH) for u in (21, 25)]
# ---- ladder back up: from the lair's north-east corner to the passage beside the cell block
F(15, -19, 22, 16, -10, 22, "air"); F(15, -19, 21, 15, -8, 21, "air"); F(14, -19, 21, 14, -11, 21, "polished_blackstone_bricks"); F(15, -10, 20, 15, -10, 20, "deepslate_tiles")
F(14, -10, 21, 14, -7, 22, "deepslate_bricks"); F(15, -9, 22, 15, -7, 22, "deepslate_bricks"); F(16, -9, 22, 16, -7, 22, "deepslate_bricks"); F(15, -19, 20, 15, -10, 20, "deepslate_bricks")
F(15, -19, 21, 15, -10, 21, 'ladder ["facing_direction"=3]'); F(15, -9, 21, 15, -7, 21, "air"); hang(15, -7, 17, 0)
S.save(OUT, "cdgn"); os.replace(OUT + "/place_cmds.txt", HERE + "/out/dungeon_place_cmds.txt"); pack(OUT, "Castle deep dungeon pieces", "b3f81c62-7a0d-4e95-8f27-19cc5ad4e6")
A = lambda u, y, v: (CX + u, G + y, CZ + v)
get = lambda x, y, z: "minecraft:stone" if S.get(x, y, z) == "void" else S.get(x, y, z)
w = Walk(get, jump=False); seen = w.reach(A(9, -9, 5)); goal = {"aisle": A(0, -9, 14), "open cell": A(-13, -9, 10), "bridge": A(-24, -9, 20), "platform": A(-22, -9, 32), "lair": A(0, -19, 33), "vault": A(22, -19, 28), "ladder foot": A(15, -19, 22), "ladder top": A(15, -9, 19)}
print("walk", len(seen), "NOT reached", {k: (p, get(p[0], p[1] - 1, p[2]), get(*p)) for k, p in goal.items() if p not in seen})
top = max(y for x in range(-270, -210) for z in range(-346, -286) for y in range(40, 69) if S.get(x, y, z) != "void"); print("highest block", top, "= local", top - G)
lava = [(x, y, z) for x in range(-270, -210) for z in range(-346, -286) for y in range(40, 68) if "lava" in S.get(x, y, z)]
print("lava cells", len(lava), "leaks", sum(1 for x, y, z in lava for a, b, c in ((1, 0, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)) if S.get(x + a, y + b, z + c) in ("void", "minecraft:air")))
