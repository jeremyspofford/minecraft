#!/usr/bin/env python3
"""The Grand Hub: a glass-vaulted hall over the South line in Metro Central, level with the concourse of the central station and joined to it by a bridge.
26 gates (stand on one = fast travel), the wall map, guide desks, two stairways to the street.  Output: out/hub_BP (structure pieces cw:hub_*, place_cmds.txt) and hub_layout.json (gates, signs, map position).
usage: PYTHONPATH=tools/pylibs python3 tools/guide/hub_build.py"""
import json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE), HERE, os.path.dirname(HERE) + "/castle"]
from scene import Scene, Walk
from bldg import stair, slab
from places import IDS, CATS, GATES_W, GATES_E, HUB
OUT = HERE + "/out/hub_BP"; shutil.rmtree(OUT, ignore_errors=True)
X0, X1, Z0, Z1, D, CX = -20, 4, 18, 73, 71, -8                                # outer walls, deck level (floor you stand on = D + 1)
S = Scene(-24, 7, 35, 126, 60, 100); F = D + 1
CC = {"city": "blue", "ride": "magenta", "play": "orange", "island": "lime", "sky": "light_blue", "deep": "purple", "wonder": "yellow", "station": "cyan", None: "gray"}
LANT = 'lantern ["hanging"=true]'
def wsign(face): return 'spruce_wall_sign ["facing_direction"=%d]' % {"N": 2, "S": 3, "W": 4, "E": 5}[face]
PIERS = [19 + 4 * k for k in range(14)]                                    # 19 .. 71; the gates lie between them
# ---------------------------------------------------------------- columns (never on the track bed x -11..-5 nor on the road z 43..46)
for z in (19, 27, 35, 42, 48, 56, 64, 72):
    for x in (X0, -13, -3, X1):
        S.fill(x, 63, z, x, 63, z, "stone_bricks"); S.fill(x, 64, z, x, D - 1, z, "quartz_pillar"); S.set(x, 64, z, "chiseled_quartz_block")
    S.fill(X0, D - 1, z, X1, D - 1, z, "smooth_quartz")                       # cross beam
# ---------------------------------------------------------------- deck and floor pattern
for x in range(X0, X1 + 1):
    for z in range(Z0, Z1 + 1):
        a = abs(x - CX); edge = x in (X0, X1) or z in (Z0, Z1)
        b = "quartz_block" if edge else "polished_deepslate" if a == 4 else "smooth_quartz" if a < 4 and (x + z) % 2 else "polished_diorite" if a < 4 else "polished_andesite" if (z - 19) % 4 == 0 else "smooth_quartz"
        S.set(x, D, z, b); S.fill(x, F, z, x, 94, z, "air")
for z in range(23, 71, 8):
    for x in (-17, -8, 1): S.set(x, D - 1, z, LANT) if S.get(x, D - 1, z) == "void" else None
# ---------------------------------------------------------------- vault: half width 12, springs at y 81
import math
VY, RISE = 80, 11
def top(a): return VY + round(RISE * math.sqrt(max(0, 1 - (a / 12.6) ** 2)))     # height of the vault at distance a from the axis
for z in range(Z0, Z1 + 1):
    gable, rib = z in (Z0, Z1), (z - 19) % 4 == 0
    for a in range(0, 13):
        hi = top(a); lo = top(a + 1) + 1 if a < 12 else VY; lo = min(lo, hi)
        for x in {CX - a, CX + a}:
            m = "smooth_quartz" if gable else "polished_deepslate" if rib else "glass" if a > 0 else "sea_lantern" if z % 4 == 1 else "polished_deepslate"
            S.fill(x, lo, z, x, hi, z, m)
            if gable: S.fill(x, F, z, x, lo, z, "smooth_quartz" if a % 4 else "quartz_pillar")
for z in (Z0,):                                                               # fan window over the entrance
    for a in range(0, 9):
        for x in {CX - a, CX + a}:
            for y in range(80, 80 + round(8 * math.sqrt(max(0, 1 - (a / 9) ** 2))) + 1):
                if a not in (0, 4) and y != 84: S.set(x, y, z, "light_blue_stained_glass")
# ---------------------------------------------------------------- side walls with the gates
gates, signs = [], []
def short(n): return n if len(n) <= 15 else None
def two(n):                                                                   # break a name into sign lines of at most 15 letters
    L, cur = [], ""
    for w in n.split():
        if len(cur) + len(w) + (1 if cur else 0) <= 15: cur = (cur + " " + w).strip()
        else: L.append(cur); cur = w
    return L + [cur]
for side, names in ((-1, GATES_W), (1, GATES_E)):
    wx = X0 if side < 0 else X1; ix = wx - side; face = "E" if side < 0 else "W"                             # wall, gate cell row, sign direction
    for z in range(Z0 + 1, Z1):
        S.fill(wx, F, z, wx, VY, z, "smooth_quartz")
        if z in PIERS: S.fill(ix, F, z, ix, VY - 1, z, "quartz_pillar"); S.set(ix, VY, z, "chiseled_quartz_block"); S.set(wx, VY, z, "quartz_block")
    for k, g in enumerate(names):
        z = 20 + 4 * k; q = IDS.get(g); c = CC[q[2] if q else None]
        for dz in range(3):
            S.set(ix, D, z + dz, {"guide:pad": 1} and 'guide:pad ["guide:cat"=%d]' % ([x[0] for x in CATS].index(q[2]) if q else 8))
            S.fill(wx, F, z + dz, wx, F + 2, z + dz, f"{c}_stained_glass" if dz != 1 else f"{c}_stained_glass")
            S.set(ix, F + 3, z + dz, f"{c}_concrete"); S.set(wx, F + 3, z + dz, f"{c}_concrete")
            S.fill(wx, F + 5, z + dz, wx, F + 7, z + dz, "light_blue_stained_glass")                      # upper window
        S.set(ix, F + 4, z + 1, "sea_lantern"); S.set(ix, F + 4, z, "smooth_quartz"); S.set(ix, F + 4, z + 2, "smooth_quartz")
        S.set(ix - side, F + 3, z + 1, wsign(face))
        x1 = ix; gates.append({"id": g, "x1": x1 - 0.1, "x2": x1 + 1.1, "z1": z, "z2": z + 3})
        L = two(q[1].upper() if len(q[1]) < 22 else q[1]) if q else ["COMING SOON"]; L = ([f"Gate {k + 1 + (13 if side > 0 else 0)}"] if len(L) < 4 else []) + L
        signs.append({"x": ix - side, "y": F + 3, "z": z + 1, "text": "\n".join(L[:4]), "color": "Yellow" if q else "LightGray"})
# ---------------------------------------------------------------- the wall map on the south gable (its face looks north)
MT, MH = 16, 14; MX, MY = -1, F + 2                                           # left column (seen from inside) is the one with the highest x
for tx in range(MT):
    for ty in range(MH): S.set(MX - tx, MY + MH - 1 - ty, Z1 - 1, f'guide:map ["guide:tx"={tx},"guide:ty"={ty}]')
for y in range(MY - 1, MY + MH + 1):
    for x in (MX + 1, MX - MT): S.set(x, y, Z1 - 1, "polished_deepslate") if S.get(x, y, Z1 - 1).endswith("air") else None
for x in range(MX - MT, MX + 2): S.set(x, MY - 1, Z1 - 1, "polished_deepslate"); S.set(x, MY + MH, Z1 - 1, "polished_deepslate") if top(abs(x - CX)) > MY + MH else None
S.fill(MX - MT, F, Z1 - 1, MX + 1, F, Z1 - 1, "quartz_block")
# ---------------------------------------------------------------- bridge to the concourse (over the street z 11..17)
for z in range(11, 18):
    for x in range(-11, -4):
        e = x in (-11, -5); S.set(x, D, z, "quartz_block" if e else "polished_diorite" if (x + z) % 2 else "smooth_quartz"); S.fill(x, F, z, x, 77, z, "air")
        if e: S.set(x, F, z, "quartz_block"); S.fill(x, F + 1, z, x, F + 3, z, "quartz_pillar" if z in (11, 14, 17) else "light_blue_stained_glass")
        S.set(x, F + 4, z, "smooth_quartz" if e or z in (11, 14, 17) else "glass")
    if z in (12, 16): S.set(CX, F + 3, z, 'lantern ["hanging"=true]') if S.get(CX, F + 4, z) != "minecraft:glass" else None
for x in (-10, -9, -8, -7, -6):
    S.fill(x, F, 10, x, F + 3, 10, "air"); S.set(x, F + 4, 10, "quartz_block"); S.fill(x, F, Z0, x, F + 4, Z0, "air")
for x in (-11, -5): S.fill(x, F, 10, x, F + 4, 10, "quartz_pillar"); S.fill(x, F, Z0, x, F + 5, Z0, "quartz_pillar")
S.fill(-11, F + 5, Z0, -5, F + 5, Z0, "chiseled_quartz_block")
# ---------------------------------------------------------------- two stairways from the hall down to the street (bottom z 49, top z 56)
for xs in ((-16, -15, -14), (-2, -1, 0)):
    for k in range(8):
        z, y = 49 + k, 64 + k
        for x in xs:
            S.set(x, y, z, stair("quartz", "S")); S.fill(x, y + 1, z, x, min(D, y + 4), z, "air")
            if k: S.fill(x, 64, z, x, y - 1, z, "smooth_quartz")
    for z in range(48, 57):                                                  # rails round the opening, open at the south end
        for x in (xs[0] - 1, xs[-1] + 1):
            if z >= 49: S.set(x, F, z, "iron_bars")
    for x in range(xs[0] - 1, xs[-1] + 2): S.set(x, F, 48, "iron_bars")
    for x in xs: S.set(x, 63, 48, "polished_andesite")
    for z in range(49, 56): [S.set(x, 63, z, "stone_bricks") for x in xs]
# ---------------------------------------------------------------- inside: desks, compass rose, benches, plants, lights
for x in (-12, -4): S.set(x, F, 21, 'guide:desk')
for a, b in [(0, k) for k in range(-5, 6)] + [(k, 0) for k in range(-3, 4)]: S.set(CX + a, D, 38 + b, "gold_block" if a == 0 and b < 0 else "blue_concrete")
for a, b in ((1, 1), (-1, 1), (1, -1), (-1, -1), (2, 2), (-2, 2), (2, -2), (-2, -2)): S.set(CX + a, D, 38 + b, "light_blue_concrete")
S.set(CX, D, 38, "sea_lantern"); S.set(CX - 1, D, 34, "gold_block"); S.set(CX + 1, D, 34, "gold_block")
for z in (26, 30, 45, 61):
    for x in (-12, -4):
        S.set(x, F, z, stair("spruce", "N")); S.set(x, F, z + 1, "moss_block"); S.set(x, F + 1, z + 1, "flowering_azalea"); S.set(x, F, z + 2, stair("spruce", "S"))
for z in PIERS[1::2]:                                                         # hanging lights on every second rib
    h = top(0); S.fill(CX, h - 5, z, CX, h - 1, z, 'iron_chain'); S.set(CX, h - 6, z, "sea_lantern")
    for a in (-7, 7): hh = top(8) + 0; S.set(CX + a, top(7) - 1, z, LANT) if S.get(CX + a, top(7), z) != "minecraft:air" else None
for z in PIERS:                                                               # lamps on the piers
    for x in (-18, 2): S.set(x, F + 5, z, "sea_lantern")
# boards at the entrance
for x, t, c in ((-12, "GRAND HUB\nStand on a gate\nto travel\nthere", "Yellow"), (-4, "TRAINS\nback over the\nbridge, then\nstairs down", "LightBlue")):
    S.set(x, F + 2, Z0 + 1, wsign("S")); signs.append({"x": x, "y": F + 2, "z": Z0 + 1, "text": t, "color": c})
for x, t in ((-13, "TRAVEL GUIDE\nTap the desk:\nfree guide book\nfor everyone"), (-3, "BIG MAP\nat the far end\nTap a place on\nit to go there")):
    S.set(x, F + 2, Z0 + 1, wsign("S")); signs.append({"x": x, "y": F + 2, "z": Z0 + 1, "text": t, "color": "White"})
for x, t in ((-11, "GRAND HUB\nFast travel\nto everywhere\n>>>"), (-5, "GRAND HUB\nBig map\nGates 1 - 26\n<<<")):                # seen from the concourse
    S.set(x, F + 2, 9, wsign("N")); signs.append({"x": x, "y": F + 2, "z": 9, "text": t, "color": "Yellow"})
cmds = S.save(OUT, "hub"); os.replace(OUT + "/place_cmds.txt", HERE + "/out/hub_place_cmds.txt"); U = "6b21d0a4-93f7-4e58-8c0d-2f7a1be45c"
json.dump({"format_version": 2, "header": {"name": "Grand Hub pieces", "description": "Structure pieces of the Grand Hub. Made locally.", "uuid": U + "01", "version": [1, 1, 0], "min_engine_version": [1, 21, 0]}, "modules": [{"type": "data", "uuid": U + "02", "version": [1, 1, 0]}]}, open(OUT + "/manifest.json", "w"), indent=1)
json.dump({"gates": gates, "signs": signs}, open(HERE + "/hub_layout.json", "w"), indent=0)
# ---------------------------------------------------------------- checks
get = lambda x, y, z: S.get(x, y, z) if S.get(x, y, z) != "void" else ("minecraft:stone" if y <= 63 or (z <= 10 and y == D) else "void" if z > 10 or y < F or z < 7 else "minecraft:air")
w = Walk(get, jump=False); seen = w.reach((CX, F, 8)); A = [(int(g["x1"] + .1 + .5), F, g["z1"] + 1) for g in gates]
print("walk cells", len(seen), "| gates not reached:", [a for a in A if a not in seen], "| map:", (CX, F, Z1 - 3) in seen, "| stair feet:", [(x, 64, 48) in seen for x in (-15, -1)], "| hub arrival:", (HUB[3], HUB[4], HUB[5]) in seen)
bed = [(x, y, z) for x in range(-11, -4) for z in range(11, 74) for y in range(62, 70) if S.get(x, y, z) != "void"]; print("blocks in the train space below y 70:", len(bed)); road = [1 for x in range(X0, X1 + 1) for z in (43, 44, 45, 46, 13, 14, 15, 16) for y in range(62, 70) if S.get(x, y, z) != "void"]; print("blocks in the road space:", len(road))
import castle_preview; castle_preview.COL.update({"light_blue_stained_glass": (150, 200, 235), "concrete": (200, 90, 90), "guide:pad": (90, 230, 230), "guide:map": (60, 120, 80)})
from PIL import Image
os.makedirs(HERE + "/out/pv", exist_ok=True)
castle_preview.render(S, CX, 45, D, HERE + "/out/pv", R=32, s=7)
