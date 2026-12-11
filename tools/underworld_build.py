#!/usr/bin/env python3
"""The Underworld: a huge hollow under the south side of Metro Central, entered from the subway hub by the Underworld Line, a helical track along the wall (see UNDERWORLD_PLAN.md).
usage: underworld_build.py <outdir> [preview]   -> structures/cw/uw_<i>_<j>.mcstructure + place_cmds.txt (+ rails.json, path for the train data).
Canvas (harbor_build) with tile origin x0=-36+30i, z0=-10+30j, struct origin y -58 (YOFF 115): g(y) = y - 57.   Surface protections (PROT/OCC) are disabled: we only write below y47.

HELL RETHEME (2026-11-19): the same geometry, lots, streets and lamp layout as before (the old generator is tools/underworld_build.py.before_hell, byte-identical to the live pieces), but a sinister
hell look: blackstone / basalt / nether brick / bone / crimson+warped fungus districts, lava lakes with ceiling lava falls, braziers, soul fire, magma veins, chains.  Rules every feature follows (checked by tools/uw_hell_check.py):
  * every lava SOURCE has solid blocks (or lava) on its 4 sides and below; a fall is ONE walled source under the ceiling that lands in a lava source of a basin; every lava body lies inside ONE 30x30 tile (so no tile is ever
    loaded next to a half-placed lava pool); nothing flammable within 4 blocks of lava or fire (fire only on netherrack / soul fire only on soul soil; nether wood and wart blocks are not flammable);
  * the light is LOW (light_block level LIGHT_LEVEL on an automatic cover, see uw_hell.py): every standable cell has block light >= 1 so hostile mobs cannot spawn, the rest of the glow comes from lava, magma, shroomlights, lanterns, fire."""
import json, math, os, random, bisect, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import harbor_build as H
import bldg, uw_path as UP
from bldg import stair, slab
import uw_hell as W
H.CX, H.CZ, H.YOFF = -21, 5, 115
H.PROT = set(); H.OCC = set(); H.wet = lambda x, z: False
Y0 = -58
CU, RT = UP.CU, UP.RT
VOID_R, FLOOR_Y = 46.0, -56
LIGHT_LEVEL = 5                                           # level of the invisible light blocks (hostile mobs spawn only at block light 0)
def g(y): return y - 57
def rr(x, z): return math.hypot(x - CU[0], z - CU[1])
def noise(x, z, s=1):
    h = (x * 73856093 ^ z * 19349663 ^ s * 83492791) & 0xffffffff; return ((h * 2654435761) & 0xffff) / 65535.0
def noise3(x, y, z, s=1):
    h = (x * 73856093 ^ y * 15485863 ^ z * 19349663 ^ s * 83492791) & 0xffffffff; return ((h * 2654435761) & 0xffff) / 65535.0
def vnoise(x, z, sc, s=1):
    fx, fz = x / sc, z / sc; x0, z0 = math.floor(fx), math.floor(fz); tx, tz = fx - x0, fz - z0
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    a, b, c, d = noise(x0, z0, s), noise(x0 + 1, z0, s), noise(x0, z0 + 1, s), noise(x0 + 1, z0 + 1, s)
    return (a * (1 - tx) + b * tx) * (1 - tz) + (c * (1 - tx) + d * tx) * tz
def ceil_y(x, z):                                          # last air block of the void at (x,z): 36 in the middle, lower toward the wall
    r = rr(x, z); return int(36 - (max(0.0, r - 28) / 18.0) ** 2 * 7 + (vnoise(x, z, 6, 2) - 0.5) * 2)
def in_void(x, z, m=0.0): return rr(x, z) <= VOID_R - m + (vnoise(x, z, 9, 3) - 0.5) * 1.6

# ------------------------------------------------------------------------------------------------------------------ material substitution
# the building generators (bldg.tower / bldg.house, shared with the other builders) hard-code overworld materials for their interiors and roof furniture: map them to hell materials at draw time
W.install_substitution(H.Canvas, {
    "smooth_quartz": "polished_blackstone", "quartz_stairs": "polished_blackstone_stairs", "quartz_slab": "polished_blackstone_slab", "quartz_block": "polished_blackstone_bricks", "quartz_pillar": "polished_basalt",
    "sea_lantern": "shroomlight", "oak_planks": "crimson_planks", "spruce_planks": "crimson_planks", "dark_oak_stairs": "crimson_stairs", "birch_stairs": "warped_stairs",
    "light_gray_carpet": "black_carpet", "blue_carpet": "purple_carpet", "light_gray_wool": "gray_wool", "white_wool": "gray_wool", "bookshelf": "chiseled_polished_blackstone",
    "azalea": "soul_lantern", "flowering_azalea": "soul_lantern", "oak_fence": "nether_brick_fence", "glass_pane": "orange_stained_glass_pane", "glass": "orange_stained_glass",
    "dirt_path": "polished_blackstone_bricks", "stone_bricks": "blackstone", "poppy": "air", "dandelion": "air", "azure_bluet": "air", "cornflower": "air"})

# ------------------------------------------------------------------------------------------------------------------ the cavern
def floor_block(x, z):
    n = noise(x, z, 4)
    if n < 0.55: return "blackstone"
    if n < 0.8: return "basalt"
    if n < 0.93: return "smooth_basalt"
    return "magma" if noise(x, z, 5) < 0.4 else "polished_blackstone"
def stalactite(cv, x, z, yc, L, rng):
    """a spike of basalt/blackstone hanging from the ceiling: yc = last air block of the column, L = length (the tip is a pointed dripstone)"""
    for i in range(L):
        y = yc - i
        if cv.get(x, g(y), z) not in ("minecraft:air", "void"): return
        cv.set(x, g(y), z, "basalt" if (i + x) % 3 else "blackstone")
    cv.set(x, g(yc - L), z, 'pointed_dripstone ["hanging"=true,"dripstone_thickness"="tip"]')

def cavity(cv):
    rng = random.Random(5)
    for x in range(CU[0] - 50, CU[0] + 51):
        for z in range(CU[1] - 50, CU[1] + 51):
            if not in_void(x, z): continue
            yc = ceil_y(x, z)
            cv.fill(x, g(FLOOR_Y + 1), z, x, g(yc), z, "air")
            cv.set(x, g(FLOOR_Y), z, floor_block(x, z))
            if noise(x, z, 6) < 0.008: cv.set(x, g(yc + 1), z, "glowstone")                   # a few glowing "stars" in the vault
            elif noise(x, z, 7) < 0.012: cv.set(x, g(yc + 1), z, "shroomlight")
            elif noise(x, z, 8) < 0.03 and yc > 20:                                              # stalactites with a lower cluster around the big ones
                L = 3 + int(noise(x, z, 12) * 9); stalactite(cv, x, z, yc, L, rng)
                if L > 6:
                    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        if in_void(x + dx, z + dz): stalactite(cv, x + dx, z + dz, ceil_y(x + dx, z + dz), L // 2, rng)

# helix groove: bed = blackstone, ledges = polished blackstone bricks / nether bricks, station platforms with a red nether-brick safety stripe
B_BED, B_LEDGE_IN, B_LEDGE_OUT, B_SUP = "blackstone", "polished_blackstone_bricks", "nether_brick", "blackstone"
def groove(cv, rails):
    """the helical ledge: for every turn the annulus r 45..57 is carved 7 high above its floor (floor from the path heights); station arcs are wider/higher with a platform"""
    for x in range(CU[0] - 62, CU[0] + 63):
        for z in range(CU[1] - 62, CU[1] + 63):
            r = rr(x, z)
            if r < 37 or r > 64: continue
            ph = phi_of(x, z)
            for j in range(0, 8):
                s = UP.S_T + RT * (ph + 2 * math.pi * j)
                if s < UP.S_T + 4 or s > UP.S_END + 4: continue
                y = floor_at_s(s); st = station_of(s)
                if st is None:
                    if r < 45 or r > 57.5: continue
                    cv.fill(x, g(y + 1), z, x, g(y + 7), z, "air")
                    if abs(r - RT) <= 1.5: cv.set(x, g(y), z, B_BED)
                    elif r < 51: cv.set(x, g(y), z, B_LEDGE_IN)
                    else: cv.set(x, g(y), z, B_LEDGE_OUT)
                    if r >= 47: cv.set(x, g(y - 1), z, B_SUP)                                     # support under the bed/ledge (natural caves below)
                    if r < 46: cv.set(x, g(y + 1), z, "polished_blackstone_brick_wall")
                    if 44.9 < r < 45.9 and int(s) % 8 == 0: cv.set(x, g(y + 2), z, 'soul_lantern ["hanging"=false]')
                    if 55.5 < r < 56.5 and int(s) % 12 == 6 and cv.get(x, g(y + 7), z) == "minecraft:air":          # hanging soul lanterns on the outer ledge
                        cv.set(x, g(y + 7), z, 'soul_lantern ["hanging"=true]')
                else:                                              # station arc: wide hall 38..60, 10 high; platform r 40..50 over the void
                    if r < 38 or r > 60.5: continue
                    cv.fill(x, g(y + 1), z, x, g(y + 10), z, "air")
                    if r >= 47: cv.set(x, g(y - 1), z, B_SUP)
                    if abs(r - RT) <= 1.5: cv.set(x, g(y), z, B_BED)
                    elif r < 51:
                        cv.set(x, g(y), z, "red_nether_brick" if r > 48.6 else ("polished_blackstone_bricks" if (int(x) + int(z)) % 5 else "chiseled_polished_blackstone"))
                        if r > 40 + 0.0 and r < 41.0 and not (st[0] == 4 and abs(x - CU[0]) <= 2): cv.fill(x, g(y + 1), z, x, g(y + 1), z, "iron_bars")
                    else: cv.set(x, g(y), z, "polished_blackstone" if (x + z) % 5 else "gilded_blackstone")
                    if r < 40.9 and not (st[0] == 4 and abs(x - CU[0]) <= 2): cv.set(x, g(y + 1), z, "iron_bars")
                    if 57.4 < r < 58.6 and int(s) % 6 == 0:                                       # chains with soul lanterns from the vault of the station
                        cv.fill(x, g(y + 9), z, x, g(y + 10), z, 'iron_chain ["pillar_axis"="y"]'); cv.set(x, g(y + 8), z, 'soul_lantern ["hanging"=true]')
    # rails
    for i, (c, y) in enumerate(zip(CELLS, YS)):
        if i < 2: continue
        rails.append((c[0], y, c[1]))
    for i in range(1, len(CELLS) - 1):
        x, z = CELLS[i]; y = YS[i]
        pd = (CELLS[i - 1][0] - x, CELLS[i - 1][1] - z); nd = (CELLS[i + 1][0] - x, CELLS[i + 1][1] - z)
        nm = {(1, 0): "E", (-1, 0): "W", (0, 1): "S", (0, -1): "N"}
        a, b = nm[pd], nm[nd]; sset = frozenset([a, b])
        shape = {frozenset("NS"): 0, frozenset("EW"): 1, frozenset("SE"): 6, frozenset("SW"): 7, frozenset("NW"): 8, frozenset("NE"): 9}[sset]
        if YS[i + 1] != y or YS[i - 1] != y:                       # the lower cell of a step ascends toward its higher neighbour (straight cells only by construction)
            hi = a if YS[i - 1] > y else b
            if YS[i - 1] == y + 1 or YS[i + 1] == y + 1: shape = {"E": 2, "W": 3, "N": 4, "S": 5}[hi]
        cv.set(x, g(y + 1), z, f'rail ["rail_direction"={shape}]')
        cv.set(x, g(y), z, B_BED)

CELLS, YS, SS, STRAIGHT = UP.build_path()
def floor_at_s(s):
    i = bisect.bisect_left(SS, s); i = min(max(i, 0), len(SS) - 1); return YS[i]
def phi_of(x, z): return math.atan2(x - CU[0], -(z - CU[1])) % (2 * math.pi)
def station_of(s):                                         # (k, offset from the centre) when s is inside a station flat, else None
    for k in range(1, 5):
        c = UP.STOPS[k][1]
        if abs(s - c) <= UP.FLAT / 2 + 4: return k, s - c
    return None

# ------------------------------------------------------------------------------------------------------------------ districts: palettes, styles
bldg.PALETTES.update({            # name: (frame, glass, accent)
    "gothic":   ("polished_blackstone_bricks", "red_stained_glass", "gilded_blackstone"),
    "soulcath": ("polished_blackstone_bricks", "cyan_stained_glass", "crying_obsidian"),
    "hellbrick": ("nether_brick", "orange_stained_glass", "red_nether_brick"),
    "redbrick": ("red_nether_brick", "red_stained_glass", "blackstone"),
    "obsid":    ("obsidian", "purple_stained_glass", "crying_obsidian"),
    "bone":     ("bone_block", "orange_stained_glass", "polished_blackstone"),
    "flesh":    ("nether_wart_block", "red_stained_glass", "crimson_planks"),
    "warpwart": ("warped_wart_block", "cyan_stained_glass", "warped_planks"),
    "basalt":   ("polished_basalt", "orange_stained_glass", "smooth_basalt"),
    "deepslate": ("deepslate_bricks", "orange_stained_glass", "polished_deepslate"),
    "blackstone": ("polished_blackstone_bricks", "orange_stained_glass", "blackstone"),
})
bldg.HSTYLES.update({             # wall, trim (corner posts), roof stairs material, roof slab material, base course
    "crimson":  ("crimson_planks", "stripped_crimson_stem", "crimson", "crimson", "blackstone"),
    "warped":   ("warped_planks", "stripped_warped_stem", "warped", "warped", "blackstone"),
    "hellbrick": ("nether_brick", "polished_blackstone", "nether_brick", "nether_brick", "blackstone"),
    "redbrick": ("red_nether_brick", "blackstone", "red_nether_brick", "red_nether_brick", "nether_brick"),
    "bonehouse": ("bone_block", "polished_blackstone", "blackstone", "blackstone", "polished_blackstone_bricks"),
    "soulhouse": ("polished_blackstone_bricks", "crying_obsidian", "polished_blackstone_brick", "polished_blackstone_brick", "blackstone"),
    "deephouse": ("deepslate_bricks", "polished_deepslate", "deepslate_brick", "deepslate_brick", "cobbled_deepslate"),
})
RECT = None                                                      # active building region (x1,z1,x2,z2) or a predicate for lot_free
_orig = H.lot_free
def lot_free(x1, z1, x2, z2, margin=1):
    if RECT is not None:
        for (x, z) in ((x1 + 1, z1 + 1), (x2 - 1, z1 + 1), (x1 + 1, z2 - 2), (x2 - 1, z2 - 2)):
            if not RECT(x, z): return False
    return _orig(x1, z1, x2, z2, margin)
H.lot_free = lot_free

import district as D

def lamp_wall(wall, top):
    def f(cv, x, z, G): cv.fill(x, G + 1, z, x, G + 3, z, wall); cv.set(x, G + 4, z, top)
    return f
CH = {1: dict(x=(-33, 77), z=(113, 141), h=12, th="garden"), 2: dict(x=(-33, 77), z=(-69, -10), h=15, th="crystal"),
      3: dict(x=(-33, 77), z=(113, 165), h=15, th="forge"), 4: dict(x=(-33, 77), z=(-69, -10), h=15, th="dark")}
FLOORS = {"garden": lambda x, z: "crimson_nylium" if noise(x, z, 21) < 0.55 else ("warped_nylium" if noise(x, z, 22) < 0.45 else ("soul_soil" if noise(x, z, 23) < 0.4 else "netherrack")),
          "crystal": lambda x, z: "soul_soil" if noise(x, z, 24) < 0.6 else ("polished_blackstone" if noise(x, z, 25) < 0.6 else "blackstone"),
          "forge": lambda x, z: "blackstone" if noise(x, z, 26) < 0.7 else ("polished_blackstone" if noise(x, z, 27) < 0.5 else "cracked_polished_blackstone_bricks"),
          "dark": lambda x, z: "blackstone" if noise(x, z, 28) < 0.55 else ("basalt" if noise(x, z, 29) < 0.5 else "cracked_polished_blackstone_bricks")}
# per-hall substitution on top of the global one (warm lanterns in the crimson gardens and the forge, cold soul lanterns in the cathedral quarter and in Erebus)
HALL_SUB = {"garden": {}, "crystal": {"lantern": "soul_lantern"}, "forge": {}, "dark": {"lantern": "soul_lantern"}}
TH = {
  "garden": dict(houses=["crimson", "warped", "hellbrick", "bonehouse"], towers=["flesh", "warpwart", "hellbrick"], tower_p=0.4, hd=(7, 8), hw=(7, 8, 9), td=(8, 9), tw=(8, 9), crowns=["terrace"], garden=True,
                 street="polished_blackstone_bricks", line="red_nether_brick", lamp=lamp_wall("blackstone_wall", "shroomlight"), fn=lambda x, z: 2),
  "crystal": dict(houses=["soulhouse", "deephouse"], towers=["soulcath", "gothic", "obsid"], tower_p=0.5, hd=(7, 8), hw=(7, 8), td=(8, 9), tw=(8, 9, 10), crowns=["terrace", "stepped"], garden=True,
                  street="polished_blackstone", line="crying_obsidian", lamp=lamp_wall("polished_blackstone_wall", "soul_lantern"), fn=lambda x, z: 3),
  "forge": dict(houses=["hellbrick", "redbrick"], towers=["hellbrick", "redbrick", "blackstone"], tower_p=0.45, hd=(7, 8), hw=(7, 8), td=(8, 9), tw=(8, 9, 10), crowns=["terrace", "stepped"], garden=False,
                street="polished_blackstone_bricks", line="gilded_blackstone", lamp=lamp_wall("nether_brick_wall", "lantern"), fn=lambda x, z: 3),
  "dark": dict(houses=["deephouse", "redbrick", "bonehouse"], towers=["gothic", "bone", "obsid", "basalt", "deepslate"], tower_p=0.6, hd=(7, 8), hw=(7, 8), td=(8, 9), tw=(8, 9, 10), crowns=["terrace", "stepped"], garden=False,
               street="blackstone", line="red_nether_brick", lamp=lamp_wall("polished_blackstone_brick_wall", "soul_lantern"), fn=lambda x, z: 3),
}
BAND = {'garden': 11, 'crystal': 14, 'forge': 14, 'dark': 14}
def far_band(c, south, n=14):
    z1, z2 = c['z']; return (z2 - n - 3, z2 - 3) if south else (z1 + 3, z1 + 3 + n)
def hall_top(h, e): return h if e >= 3 else (h - 3 if e >= 1 else h - 6)

# ------------------------------------------------------------------------------------------------------------------ set pieces (every one draws in canvas g-levels, G = floor block level)
def brazier(cv, x, z, G, soul=False):
    """3x3 plinth, a 2-high pillar, a netherrack (or soul soil) block and a never-ending fire (soul fire) on it: nothing flammable may stand within 4 blocks"""
    cv.fill(x - 1, G + 1, z - 1, x + 1, G + 1, z + 1, "polished_blackstone_bricks"); cv.fill(x, G + 2, z, x, G + 3, z, "polished_blackstone_bricks")
    cv.set(x, G + 4, z, "soul_soil" if soul else "netherrack"); cv.set(x, G + 5, z, 'soul_fire' if soul else 'fire ["age"=0]')
    for (dx, dz), d in (((1, 0), 1), ((-1, 0), 0), ((0, 1), 3), ((0, -1), 2)):                 # stairs ascend toward the pillar (E0 W1 S2 N3)
        cv.set(x + dx, G + 2, z + dz, 'polished_blackstone_brick_stairs ["weirdo_direction"=%d,"upside_down_bit"=false]' % d)

def lava_basin(cv, x1, z1, x2, z2, G, rim="polished_blackstone_bricks", wall="polished_blackstone_wall", bottom="polished_basalt"):
    """rectangular lava pool one block deep: rim ring at floor level G (+ a 1-high wall on it), lava sources at G over a solid bottom at G-1"""
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if x in (x1, x2) or z in (z1, z2):
                cv.set(x, G, z, rim)
                if wall: cv.set(x, G + 1, z, wall)
            else:
                cv.set(x, G, z, "lava"); cv.set(x, G - 1, z, bottom)
def lava_vent(cv, x, z, ytop):
    """ONE lava source in the last air cell under the ceiling, walled on four sides so it only falls straight down (it must land on a lava source: see uw_hell_check.py)"""
    cv.set(x, ytop, z, "lava")
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)): cv.set(x + dx, ytop, z + dz, "blackstone")
    yy = ytop - 1                                                                                                   # the fall column must be free (a stalactite or hanging decoration would catch the lava)
    while cv.get(x, yy, z) in ("minecraft:air", "minecraft:basalt", "minecraft:blackstone", "minecraft:pointed_dripstone", "minecraft:weeping_vines", "minecraft:iron_chain"): cv.set(x, yy, z, "air"); yy -= 1
    if cv.get(x, ytop + 1, z) in ("void", "minecraft:air"): cv.set(x, ytop + 1, z, "blackstone")                    # solid roof over the vent
    W.VENTS.append((x, z))
def pylon(cv, x, z, G, hgt, top="lantern"):
    cv.fill(x, G + 1, z, x, G + hgt, z, "obsidian"); cv.set(x, G + hgt + 1, z, "magma"); cv.set(x, G + hgt + 2, z, top)
def bridge_x(cv, x1, x2, zc, G, xskip=None):
    for x in range(x1, x2 + 1):
        for dz in (-1, 0, 1): cv.set(x, G, zc + dz, "polished_basalt")
        cv.set(x, G + 1, zc, "air")                                                                              # the walkway cell must be free also where it crosses the rim wall
        if xskip is None or abs(x - xskip) > 1:
            for dz in (-1, 1): cv.set(x, G + 1, zc + dz, "nether_brick_fence")
def bridge_z(cv, z1, z2, xc, G, zskip=None):
    for z in range(z1, z2 + 1):
        for dx in (-1, 0, 1): cv.set(xc + dx, G, z, "polished_basalt")
        cv.set(xc, G + 1, z, "air")
        if zskip is None or abs(z - zskip) > 1:
            for dx in (-1, 1): cv.set(xc + dx, G + 1, z, "nether_brick_fence")
def stall_h(cv, x, z, G, roof="red_nether_brick_slab"):
    """3x3 market stall (non-flammable): blackstone wall posts, nether-brick slab roof, counter, a soul lantern"""
    for dx in (-1, 1):
        for dz in (-1, 1): cv.fill(x + dx, G + 1, z + dz, x + dx, G + 3, z + dz, "polished_blackstone_brick_wall")
    cv.fill(x - 1, G + 4, z - 1, x + 1, G + 4, z + 1, roof + ' ["minecraft:vertical_half"="bottom"]')
    cv.fill(x - 1, G + 1, z, x + 1, G + 1, z, 'blackstone_slab ["minecraft:vertical_half"="bottom"]')
    cv.set(x, G + 3, z, 'soul_lantern ["hanging"=true]')
def spire(cv, x, z, G, h, rng, a="obsidian", b="crying_obsidian", top="soul_lantern"):
    """gothic needle: a diamond section that narrows every 3 blocks"""
    for k in range(h):
        w = max(0, 2 - k // 3)
        for dx in range(-w, w + 1):
            for dz in range(-w, w + 1):
                if abs(dx) + abs(dz) <= w + (1 if k < 2 else 0): cv.set(x + dx, G + 1 + k, z + dz, b if (k + dx + dz) % 3 == 0 else a)
    cv.set(x, G + 1 + h, z, top)
def fungus(cv, x, z, G, rng, kind="crimson"):
    """huge fungus: stem, a two-layer wart-block cap, shroomlights in the cap and weeping vines from its rim (nothing here burns)"""
    stem, cap = ("crimson_stem", "nether_wart_block") if kind == "crimson" else ("warped_stem", "warped_wart_block")
    h = rng.randint(3, 6); r = 2 if h < 5 else 3
    for dy in range(1, h + 1): cv.set(x, G + dy, z, stem + ' ["pillar_axis"="y"]')
    rim = []
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            d2 = dx * dx + dz * dz
            if d2 <= r * r + 1:
                cv.set(x + dx, G + h + 1, z + dz, cap)
                if d2 > (r - 1) ** 2 + 1: rim.append((x + dx, z + dz))
            if d2 <= (r - 1) ** 2 + 1: cv.set(x + dx, G + h + 2, z + dz, cap)
    for (px, pz) in rng.sample(rim, min(2, len(rim))): cv.set(px, G + h + 1, pz, "shroomlight")
    for (px, pz) in rim:
        if rng.random() < 0.5 and cv.get(px, G + h, pz) == "minecraft:air":
            for k in range(rng.randint(1, 3)):
                if cv.get(px, G + h - k, pz) == "minecraft:air": cv.set(px, G + h - k, pz, 'weeping_vines ["weeping_vines_age"=%d]' % (25 if k else 25))
def scatter_flora(cv, rng, rect, G, p=0.05):
    """crimson / warped roots, fungi and sprouts on the nylium cells that are still free"""
    x1, z1, x2, z2 = rect
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            f = cv.get(x, G, z)
            if f in ("minecraft:crimson_nylium", "minecraft:warped_nylium") and cv.get(x, G + 1, z) == "minecraft:air" and rng.random() < p:
                cr = f.endswith("crimson_nylium")
                cv.set(x, G + 1, z, rng.choice(["crimson_roots", "crimson_fungus", "crimson_roots"] if cr else ["warped_roots", "warped_fungus", "nether_sprouts"]))
def rib_arch(cv, x0, z, G, half, hgt, block="bone_block"):
    """pointed gothic arch across the boulevard (x0 = centre, half = half span): one column closer to the middle every row, so it is one connected rib; only drawn when every cell it needs is free"""
    cells = []
    for dy in range(1, hgt + 1):
        o = half if dy <= hgt - half else half - (dy - (hgt - half))
        cells += [(x0 - o, dy), (x0 + o, dy)]
    cells += [(x0 - 1, hgt), (x0, hgt), (x0 + 1, hgt)]
    if any(cv.get(x, G + dy, z) != "minecraft:air" for (x, dy) in cells): return False
    for (x, dy) in cells: cv.set(x, G + dy, z, block)
    return True

def chamber2(cv, k, rng):
    """district hall behind station k: carved room joined to the platform by a wide arch, a boulevard from the arch, strips of buildings, theme features, lamps and lights"""
    c = CH[k]; th = TH[c["th"]]; x1, x2 = c["x"]; z1, z2 = c["z"]; h = c["h"]; y = UP.LEVELS[k]; G = g(y); south = k in (1, 3)
    H.G = G; H.USED.clear(); W.set_hall_sub(HALL_SUB[c["th"]])
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            e = min(x - x1, x2 - x, z - z1, z2 - z)
            cv.fill(x, G + 1, z, x, G + hall_top(h, e), z, "air"); cv.set(x, G, z, FLOORS[c["th"]](x, z))
    zc = (z1 - 3, z1 + 1) if south else (z2 - 1, z2 + 3)                          # arch through the groove outer wall (r 57..60) and into the hall
    for x in range(14, 31):
        for z in range(min(zc), max(zc) + 1):
            cv.fill(x, G + 1, z, x, G + 6 - (1 if abs(x - 22) > 6 else 0), z, "air"); cv.set(x, G, z, "polished_blackstone_bricks")
    zs0, zs1 = (z1, z2) if south else (z2, z1)                                       # boulevard along the hall from the arch to the far wall
    zstep = 1 if south else -1
    for z in range(zs0, zs1 + zstep, zstep):
        for x in range(CU[0] - 2, CU[0] + 3): cv.set(x, G, z, th["line"] if x == CU[0] else th["street"])
    for z in range(zs0 + 3 * zstep, zs1, 6 * zstep):
        for x in (CU[0] - 4, CU[0] + 4): th["lamp"](cv, x, z, G)
    inside = lambda x, z: x1 + 3 <= x <= x2 - 3 and z1 + 3 <= z <= z2 - 3
    avenue = lambda x, z: abs(x - CU[0]) <= 4
    reserved = FEATURES[c["th"]](cv, rng, k, c, G, south)
    zb = far_band(c, south, BAND[c['th']]); zstart = None if south else zb[1] + 3
    pl = D.strip_city(cv, rng, G, (x1, z1, x2, z2), inside, th, reserved=reserved, avenue=avenue, zstart=zstart)
    AFTER[c["th"]](cv, rng, k, c, G, south, reserved)
    W.set_hall_sub({})
    return pl

# ---- theme features (each returns the reserved rectangles that the strips must keep clear).  West block at x1+4.., east block ..x2-4, both in the far band
def f_garden(cv, rng, k, c, G, south):
    """S1 Lumen Terraces = the crimson gardens: a lava pool with a ceiling lava fall and fire braziers (east), a crimson/warped fungus forest (west)"""
    x1, x2 = c["x"]; z1, z2 = c["z"]; h = c["h"]; res = []
    zb1, zb2 = far_band(c, south, BAND['garden'])                                     # 124..138
    px1, px2 = x2 - 20, x2 - 6; lz1, lz2 = zb1 + 2, zb2 - 2                           # lava pool rim x 57..71 z 126..136 (inside tile 3,4)
    for x in range(px1 - 3, px2 + 4):
        for z in range(zb1 - 1, zb2 + 2): cv.set(x, G, z, "polished_blackstone" if (x + z) % 3 else "blackstone")
    lava_basin(cv, px1, lz1, px2, lz2, G); lava_vent(cv, (px1 + px2) // 2, (lz1 + lz2) // 2, G + h)
    for (bx, bz) in ((px1 - 2, lz1 - 2), (px2 + 2, lz1 - 2), (px1 - 2, lz2 + 2), (px2 + 2, lz2 + 2)): brazier(cv, bx, bz, G)
    res.append((px1 - 4, zb1 - 1, px2 + 4, zb2 + 1))
    gx1, gx2 = x1 + 5, x1 + 26                                                        # fungus forest (west)
    res.append((gx1 - 1, zb1 - 1, gx2 + 1, zb2 + 1))
    for x in range(gx1, gx2 + 1):
        for z in range(zb1, zb2 + 1):
            n = noise(x, z, 32); cv.set(x, G, z, "crimson_nylium" if n < 0.5 else ("warped_nylium" if n < 0.8 else "soul_soil"))
    for i in range(11): fungus(cv, rng.randint(gx1 + 2, gx2 - 2), rng.randint(zb1 + 2, zb2 - 2), G, rng, "crimson" if i % 3 else "warped")
    scatter_flora(cv, rng, (gx1, zb1, gx2, zb2), G, 0.10)
    return res
def after_garden(cv, rng, k, c, G, south, res):
    x1, x2 = c["x"]; z1, z2 = c["z"]
    scatter_flora(cv, rng, (x1 + 3, z1 + 3, x2 - 3, z2 - 3), G, 0.04)

def f_crystal(cv, rng, k, c, G, south):
    """S2 Crystal Reach = the soul-fire cathedral quarter: dark market with a soul-fire fountain (east), crying-obsidian spire garden with soul braziers (west)"""
    x1, x2 = c["x"]; z1, z2 = c["z"]; res = []
    zb1, zb2 = far_band(c, south, BAND['crystal'])
    mx1, mx2 = x2 - 26, x2 - 5                                                        # market plaza (east)
    for x in range(mx1, mx2 + 1):
        for z in range(zb1, zb2 + 1): cv.set(x, G, z, "polished_blackstone" if (x + z) % 4 else "polished_blackstone_bricks")
    for (sx, sz) in ((mx1 + 3, zb1 + 3), (mx1 + 10, zb1 + 3), (mx1 + 17, zb1 + 3), (mx1 + 3, zb2 - 3), (mx1 + 10, zb2 - 3), (mx1 + 17, zb2 - 3)): stall_h(cv, sx, sz, G)
    fx, fz = mx1 + 10, (zb1 + zb2) // 2                                               # soul-fire fountain: a basin of soul soil with soul fire, a pillar with a soul lantern
    for x in range(fx - 3, fx + 4):
        for z in range(fz - 2, fz + 3):
            if x in (fx - 3, fx + 3) or z in (fz - 2, fz + 2): cv.set(x, G, z, "polished_blackstone_bricks"); cv.set(x, G + 1, z, "polished_blackstone_wall")
            else: cv.set(x, G, z, "soul_soil"); cv.set(x, G + 1, z, "soul_fire")
    cv.fill(fx, G, fz, fx, G + 4, fz, "polished_blackstone_bricks"); cv.set(fx, G + 5, fz, "soul_lantern")
    res.append((mx1 - 1, zb1 - 1, mx2 + 1, zb2 + 1))
    gx1, gx2 = x1 + 5, x1 + 26                                                        # spire garden (west)
    for x in range(gx1, gx2 + 1):
        for z in range(zb1, zb2 + 1): cv.set(x, G, z, "soul_soil" if noise(x, z, 33) < 0.5 else ("polished_blackstone" if noise(x, z, 34) < 0.7 else "blackstone"))
    for _ in range(10): spire(cv, rng.randint(gx1 + 2, gx2 - 2), rng.randint(zb1 + 2, zb2 - 2), G, rng.randint(6, 12), rng)
    for (bx, bz) in ((gx1, zb1), (gx2, zb1), (gx1, zb2), (gx2, zb2)): brazier(cv, bx, bz, G, soul=True)
    res.append((gx1 - 2, zb1 - 2, gx2 + 2, zb2 + 2))
    return res
def after_crystal(cv, rng, k, c, G, south, res): ribs(cv, c, G, "polished_blackstone_bricks")

def f_forge(cv, rng, k, c, G, south):
    """S3 Forgeheart: nether-brick fortress, a lava foundry with two ceiling lava falls and a railed basalt cross bridge (east), the smithy yard with the two piston hammers (west)"""
    x1, x2 = c["x"]; z1, z2 = c["z"]; res = []
    zb1, zb2 = far_band(c, south, BAND['forge'])                                      # 148..162
    lx1, lx2 = x2 - 21, x2 - 7; lz1, lz2 = zb1 + 3, zb2 - 3                           # foundry rim x 56..70 z 151..159 (inside tile 3,5), kept 4+ blocks from every building
    xc, zc = (lx1 + lx2) // 2, (lz1 + lz2) // 2
    for x in range(lx1 - 4, lx2 + 5):
        for z in range(zb1 - 1, zb2 + 2): cv.set(x, G, z, "polished_blackstone_bricks" if (x + z) % 4 else "blackstone")
    lava_basin(cv, lx1, lz1, lx2, lz2, G)
    bridge_x(cv, lx1, lx2, zc, G, xskip=xc); bridge_z(cv, lz1, lz2, xc, G, zskip=zc)
    lava_vent(cv, xc - 4, zc - 3 + 0, G + c["h"]); lava_vent(cv, xc + 4, zc + 3, G + c["h"])
    for (x, z) in ((lx1 - 1, lz1 - 1), (lx2 + 1, lz1 - 1), (lx1 - 1, lz2 + 1), (lx2 + 1, lz2 + 1)): pylon(cv, x, z, G, 9)
    res.append((lx1 - 4, zb1 - 1, lx2 + 4, zb2 + 1))
    wx1, wx2 = x1 + 5, x1 + 26; wz1, wz2 = zb1 + 2, zb2 - 2                           # smithy yard with workstations
    for x in range(wx1, wx2 + 1):
        for z in range(wz1, wz2 + 1): cv.set(x, G, z, "polished_blackstone_bricks")
    stations = ["anvil", "blast_furnace", "smithing_table", "grindstone", "iron_block", "smoker", "cauldron", "anvil"]
    for i, blk in enumerate(stations):
        sx, sz = wx1 + 3 + (i % 4) * 5, wz1 + 3 + (i // 4) * 6
        cv.set(sx, G + 1, sz, blk if blk not in ("blast_furnace", "smoker") else blk + ' ["facing_direction"=3]')
        if blk == "iron_block": cv.fill(sx, G + 2, sz, sx, G + 5, sz, "iron_bars")
    res.append((wx1 - 1, zb1 - 1, wx2 + 1, zb2 + 1))
    # the molten wall: a one-block lava channel along the foot of the far wall (z2-1) in four tile-sized segments (the boulevard keeps a gap), two ceiling lava falls into each
    zl = z2 - 1
    for t0 in (-36, -6, 24, 54):
        a0 = max(t0 + 2, x1 + 3); a1 = min(t0 + 27, x2 - 3)
        if t0 <= CU[0] - 4 <= t0 + 29: a1 = min(a1, CU[0] - 6)
        if t0 <= CU[0] + 4 <= t0 + 29 and t0 > CU[0] - 4 - 30 and a0 < CU[0] + 5: a0 = max(a0, CU[0] + 5)
        if a1 - a0 < 8: continue
        for x in range(a0, a1 + 1):
            if x in (a0, a1): cv.set(x, G, zl, "polished_blackstone_bricks"); cv.set(x, G + 1, zl, "polished_blackstone_wall")
            else: cv.set(x, G, zl, "lava"); cv.set(x, G - 1, zl, "polished_basalt")
            cv.set(x, G, zl - 1, "polished_blackstone_bricks"); cv.set(x, G + 1, zl - 1, "polished_blackstone_wall")
            cv.set(x, G, zl + 1, "polished_blackstone_bricks") if zl + 1 <= z2 else None
        for x in (a0 + (a1 - a0) // 3, a0 + 2 * (a1 - a0) // 3): lava_vent(cv, x, zl, G + c["h"] - 3)
    res.append((x1 + 3, z2 - 7, x2 - 3, z2))
    # the two button-operated piston hammers (identical to fixes/deep-atlantis/fix8_forge_hammers.txt: world coordinates) and the sign pads
    for (ax, az, bx, bz) in ((-25, 153, -26, 154), (-10, 159, -11, 160)):
        gy = g(-27)
        cv.fill(ax - 1, gy, az, ax - 1, gy + 3, az, "polished_blackstone"); cv.fill(ax + 1, gy, az, ax + 1, gy + 3, az, "polished_blackstone")
        cv.set(ax, gy + 3, az, "polished_blackstone"); cv.set(ax, gy + 2, az, 'piston ["facing_direction"=0]')
        cv.set(bx, gy + 2, bz, 'stone_button ["facing_direction"=3,"button_pressed_bit"=false]')
    cv.set(-27, g(-28), 155, "deepslate_bricks"); cv.set(-27, g(-28), 157, "deepslate_bricks")        # the sign job accepts deepslate bricks as a base
    return res
def after_forge(cv, rng, k, c, G, south, res): pass

def f_dark(cv, rng, k, c, G, south):
    """S4 Erebus Gate (north hall, far wall z1): the hell gate (bone pillars, pointed lintel) over the boulevard, the skull of the Hellmouth at the far end (the boulevard runs through its mouth),
    black market (east), the ossuary (west: a lava pit with a ceiling lava fall, bone spires)"""
    x1, x2 = c["x"]; z1, z2 = c["z"]; res = []; h = c["h"]
    zb1, zb2 = far_band(c, south, BAND['dark']); gx, gz = 22, z2 - 14
    for sx in (-1, 1):                                                                # the gate: two 3x3 bone pillars with blackstone bands, a pointed lintel
        for dx in (5, 6, 7):
            for dz in (-1, 0, 1): cv.fill(gx + sx * dx, G + 1, gz + dz, gx + sx * dx, G + 11, gz + dz, "bone_block")
        for dy in (3, 7): cv.fill(gx + sx * 5, G + dy, gz - 1, gx + sx * 7, G + dy, gz + 1, "polished_blackstone")
    for dy, half in ((12, 7), (13, 5), (14, 3)):
        for dx in range(-half, half + 1):
            for dz in (-1, 0, 1): cv.set(gx + dx, G + dy, gz + dz, "bone_block" if abs(dx) != half else "polished_blackstone")
    for dx in (-3, 0, 3):                                                             # chains with soul lanterns under the lintel
        cv.fill(gx + dx, G + 10, gz, gx + dx, G + 11, gz, 'iron_chain ["pillar_axis"="y"]'); cv.set(gx + dx, G + 9, gz, 'soul_lantern ["hanging"=true]')
    res.append((gx - 8, gz - 2, gx + 8, gz + 2))
    zf = z1 + 4                                                                       # skull front face z1+4, back layer z1+3 (both have the full vault height)
    prof = {13: 6, 12: 8, 11: 9, 10: 10, 9: 10, 8: 10, 7: 10, 6: 9, 5: 8, 4: 7, 3: 7, 2: 6, 1: 6}      # half width of the skull per height
    for dy, hw in prof.items():
        for dx in range(-hw, hw + 1):
            for z in (zf, zf - 1): cv.set(22 + dx, G + dy, z, "bone_block" if (dx + dy) % 7 else "polished_blackstone")
    for sx in (-1, 1):                                                                # eye sockets: orange glass over shroomlights
        for dy in (8, 9, 10):
            for dx in (3, 4, 5, 6):
                cv.set(22 + sx * dx, G + dy, zf, "orange_stained_glass"); cv.set(22 + sx * dx, G + dy, zf - 1, "shroomlight")
    for dx in (-1, 1): cv.set(22 + dx, G + 8, zf, "blackstone")                      # nose
    for dx in range(-2, 3):                                                           # the mouth: a 5-wide passage through the skull (the boulevard), magma walls, teeth
        for dy in range(1, 7):
            for z in (zf, zf - 1): cv.set(22 + dx, G + dy, z, "air")
    for dy in range(1, 7):
        for z in (zf, zf - 1): cv.set(19, G + dy, z, "magma"); cv.set(25, G + dy, z, "magma")
    for dx in (-2, 0, 2):
        for dy in (5, 6):
            for z in (zf, zf - 1): cv.set(22 + dx, G + dy, z, "bone_block")
    res.append((8, z1, 36, zf + 2))
    mx1, mx2 = x2 - 22, x2 - 5                                                        # black market (east)
    for x in range(mx1, mx2 + 1):
        for z in range(zb1, zb2 + 1): cv.set(x, G, z, "polished_blackstone" if (x + z) % 3 else "gilded_blackstone")
    for (sx, sz) in ((mx1 + 3, zb1 + 3), (mx1 + 8, zb1 + 3), (mx1 + 13, zb1 + 3), (mx1 + 3, zb2 - 3), (mx1 + 8, zb2 - 3), (mx1 + 13, zb2 - 3)): stall_h(cv, sx, sz, G, "nether_brick_slab")
    brazier(cv, (mx1 + mx2) // 2, (zb1 + zb2) // 2, G)
    res.append((mx1 - 1, zb1 - 1, mx2 + 1, zb2 + 1))
    wx1, wx2 = x1 + 5, x1 + 22                                                        # ossuary (west): lava pit x -24..-16 z -62..-56 (inside tile 0,-2)
    for x in range(wx1, wx2 + 1):
        for z in range(zb1, zb2 + 1): cv.set(x, G, z, "blackstone" if (x + z) % 3 else "polished_blackstone")
    pcx, pcz = (wx1 + wx2) // 2, (zb1 + zb2) // 2
    lava_basin(cv, pcx - 4, pcz - 3, pcx + 4, pcz + 3, G); lava_vent(cv, pcx, pcz, G + h)
    for ax in (wx1 + 1, wx2 - 1):                                                     # bone spires with soul lanterns at the corners of the garden
        for az in (zb1 + 1, zb2 - 1): spire(cv, ax, az, G, 8, rng, "bone_block", "polished_blackstone", "soul_lantern")
    res.append((wx1 - 1, zb1 - 1, wx2 + 1, zb2 + 1))
    return res
def ribs(cv, c, G, block, gap=12):
    """pointed gothic ribs across the boulevard wherever a cross street leaves the cells free"""
    z1, z2 = c["z"]; last = -99; n = 0
    for z in range(z1 + 10, z2 - 6):
        if z - last >= gap and rib_arch(cv, CU[0], z, G, 6, 11, block): last = z; n += 1
    W.STATS["ribs"] = W.STATS.get("ribs", 0) + n
def after_dark(cv, rng, k, c, G, south, res): ribs(cv, c, G, "bone_block")

FEATURES = {"garden": f_garden, "crystal": f_crystal, "forge": f_forge, "dark": f_dark}
AFTER = {"garden": after_garden, "crystal": after_crystal, "forge": after_forge, "dark": after_dark}

# ------------------------------------------------------------------------------------------------------------------ Erebus floor city
def spindle(cv):
    """the Spindle: a basalt column floor to vault, wound by a spiral vein of magma, shroomlight bands, a gilded plinth"""
    x0, z0 = CU
    for x in range(x0 - 8, x0 + 9):
        for z in range(z0 - 8, z0 + 9):
            d = math.hypot(x - x0, z - z0); ang = math.atan2(z - z0, x - x0)
            if d <= 5.3:
                top = ceil_y(x, z)
                for y in range(FLOOR_Y + 1, top + 1):
                    ph = (ang / (2 * math.pi) * 3 + y / 11.0) % 1.0
                    if d > 4.0 and ph < 0.10: blk = "magma"
                    elif d > 4.0 and 0.5 < ph < 0.56: blk = "gilded_blackstone"
                    elif (y - FLOOR_Y) % 9 == 0 and d > 3.5: blk = "shroomlight"
                    else: blk = "polished_basalt" if d > 3.2 else "blackstone"
                    cv.set(x, g(y), z, blk)
            elif d <= 7.6:
                cv.fill(x, g(FLOOR_Y + 1), z, x, g(FLOOR_Y + 2), z, "gilded_blackstone" if noise(x, z, 41) < 0.2 else "polished_blackstone_bricks")

def erebus2(cv, rng):
    """Erebus floor city v2: plaza + Spindle, ring road, avenues, then a dense grid of strips (houses and towers, taller toward the centre) with four quarters: black market (NE), bone library (NW),
    forge pit with a lava fall (SW), lava lake with a 90-block lava fall (SE), a walled lava moat at the foot of the cavern wall"""
    fy = FLOOR_Y; G = g(fy); H.G = G; W.set_hall_sub({"lantern": "soul_lantern"})
    def street(x, z):
        r = rr(x, z)
        return 15 <= r <= 18.5 or (abs(x - CU[0]) <= 2 and r > 8) or (abs(z - CU[1]) <= 2 and r > 8)
    for x in range(CU[0] - 46, CU[0] + 47):
        for z in range(CU[1] - 46, CU[1] + 47):
            r = rr(x, z)
            if r > 44.5 or not in_void(x, z, 0.5): continue
            if 42 <= r <= 45: cv.set(x, G, z, "lava"); cv.set(x, G - 1, z, "basalt"); continue
            if 41 <= r < 42: cv.set(x, G, z, "blackstone"); cv.set(x, G + 1, z, "polished_blackstone_wall"); continue          # the moat now has a low wall on its city side
            if r < 14:
                sig = abs(r - 13.0) < 0.6 or abs(r - 7.9) < 0.6
                cv.set(x, G, z, "red_nether_brick" if sig else ("polished_blackstone" if int(r) % 3 else "gilded_blackstone"))
            elif street(x, z): cv.set(x, G, z, "polished_blackstone_bricks" if (abs(r - 16.6) > 0.6 and abs(x - CU[0]) != 0 and abs(z - CU[1]) != 0) else "red_nether_brick")
            else: cv.set(x, G, z, "blackstone" if noise(x, z, 11) < 0.7 else ("basalt" if noise(x, z, 12) < 0.6 else "cracked_polished_blackstone_bricks"))
    # the pentagram of the plaza: five lines between the tips of a star at r=12.6 (only the outer parts show, the Spindle covers the middle)
    tips = [(CU[0] + 12.6 * math.sin(math.radians(a)), CU[1] - 12.6 * math.cos(math.radians(a))) for a in range(0, 360, 72)]
    for i in range(5):
        (ax, az), (bx, bz) = tips[i], tips[(i + 2) % 5]
        for t in range(0, 201):
            x, z = int(round(ax + (bx - ax) * t / 200)), int(round(az + (bz - az) * t / 200))
            if 7.7 < rr(x, z) < 13.3: cv.set(x, G, z, "red_nether_brick")
    spindle(cv)
    for k in range(3):                                                                # stairs from the Erebus platform (S4, y-52) down to the floor along the N avenue
        for x in range(CU[0] - 2, CU[0] + 3): cv.fill(x, G, CU[1] - 37 + k, x, G + 3 - k, CU[1] - 37 + k, "polished_blackstone_bricks")
    for k in range(16):                                                               # ring road lamps: iron bars + soul lanterns
        a = math.radians(k * 22.5 + 11); x, z = int(round(CU[0] + 19.5 * math.cos(a))), int(round(CU[1] + 19.5 * math.sin(a)))
        cv.fill(x, G + 1, z, x, G + 5, z, "iron_bars"); cv.set(x, G + 6, z, "soul_lantern")
    for k in range(4):                                                                # four fire braziers on the plaza
        a = math.radians(45 + 90 * k); brazier(cv, int(round(CU[0] + 11 * math.cos(a))), int(round(CU[1] + 11 * math.sin(a))), G)
    q = 22                                                                            # quarter centres
    res = []
    cx, cz = CU[0] + q, CU[1] - q                                                      # NE: black market
    for x in range(cx - 5, cx + 6):
        for z in range(cz - 5, cz + 6): cv.set(x, G, z, "polished_blackstone" if (x + z) % 3 else "gilded_blackstone")
    for (sx, sz) in ((cx - 3, cz - 3), (cx + 3, cz - 3), (cx - 3, cz + 3), (cx + 3, cz + 3)): stall_h(cv, sx, sz, G)
    brazier(cv, cx, cz, G); res.append((cx - 6, cz - 6, cx + 6, cz + 6))
    cx, cz = CU[0] - q, CU[1] - q                                                      # NW: the bone library (a tall bone tower with shelves on the ground floor)
    bldg.tower(H.B(cv, 0, 0, 0), cx - 6, cz - 6, 12, 12, 7, "bone", "spire", G, rng)
    for xx in range(cx - 2, cx + 3):
        for yy in (G + 1, G + 2, G + 3): W.raw_set(cv, xx, yy, cz - 4, "bookshelf")                              # the only bookshelves (flammable): 4+ blocks from any lava or fire
    res.append((cx - 7, cz - 7, cx + 7, cz + 7))
    cx, cz = CU[0] - q, CU[1] + q                                                      # SW: forge pit with a lava fall
    lava_basin(cv, cx - 3, cz - 3, cx + 3, cz + 3, G)
    bridge_x(cv, cx - 3, cx + 3, cz, G)
    lava_vent(cv, cx - 2, cz - 2, g(ceil_y(cx - 2, cz - 2)))
    for (x, z) in ((cx - 5, cz - 5), (cx + 5, cz - 5), (cx - 5, cz + 5), (cx + 5, cz + 5)): pylon(cv, x, z, G, 7)
    res.append((cx - 8, cz - 8, cx + 8, cz + 8))
    cx, cz = CU[0] + q + 2, CU[1] + q                                                  # SE: lava lake (x 41..51, z 70..78) with a lava fall from the vault
    lava_basin(cv, cx - 5, cz - 4, cx + 5, cz + 4, G)
    lava_vent(cv, cx, cz, g(ceil_y(cx, cz)))
    res.append((cx - 7, cz - 6, cx + 7, cz + 6))
    res.append((CU[0] - 9, CU[1] - 9, CU[0] + 9, CU[1] + 9))
    th = dict(houses=["deephouse", "redbrick", "bonehouse", "hellbrick"], towers=["gothic", "bone", "obsid", "basalt", "deepslate", "redbrick"], tower_p=0.55, hd=(7, 8), hw=(7, 8, 9), td=(8, 9, 10), tw=(8, 9, 10),
              crowns=["spire", "stepped", "terrace"], garden=False, street="blackstone", line="red_nether_brick", lamp=lamp_wall("polished_blackstone_brick_wall", "soul_lantern"),
              fn=lambda x, z: max(2, min(16, int(2 + (40 - rr(x, z)) / 20.0 * 11 + rng.random() * 3))))
    inside = lambda x, z: 20 <= rr(x, z) <= 40.2 and in_void(x, z, 1.5)
    avenue = lambda x, z: abs(x - CU[0]) <= 3 and z < CU[1]                         # only the north avenue (the stairs from the platform) stays clear
    th["front"] = 2; th["tw"] = (8, 9); th["td"] = (8, 9); th["hw"] = (7, 8); th["hd"] = (7, 8)
    out = D.pack_city(cv, rng, G, (CU[0] - 44, CU[1] - 44, CU[0] + 44, CU[1] + 44), inside, th, reserved=res, avenue=avenue, center=CU)
    W.set_hall_sub({})
    return out

def moat_falls(cv):
    """six lava falls from the vault into the moat (east and west sides: the stations at the north / south tangents have platforms over the moat)"""
    G = g(FLOOR_Y); n = 0
    for deg in (50, 75, 105, 130, 230, 255, 285, 310):
        a = math.radians(deg); x, z = int(round(CU[0] + 43.4 * math.sin(a))), int(round(CU[1] - 43.4 * math.cos(a)))
        if cv.get(x, G, z) != "minecraft:lava": continue
        if any(cv.get(x, G + dy, z) != "minecraft:air" for dy in range(1, 6)): continue
        lava_vent(cv, x, z, g(ceil_y(x, z))); n += 1
    return n

# ------------------------------------------------------------------------------------------------------------------ ceilings of the halls, lights, lining
def ceiling_decor(cv, rng):
    """hang things from the vault of every hall (after the lining exists): weeping vines (S1), soul lanterns on chains (S2), basalt spikes (S3), bone spikes (S4) - never over a lava vent"""
    n = 0
    for k, c in CH.items():
        x1, x2 = c["x"]; z1, z2 = c["z"]; h = c["h"]; G = g(UP.LEVELS[k]); th = c["th"]
        for x in range(x1 + 3, x2 - 2):
            for z in range(z1 + 3, z2 - 2):
                top = G + h
                if cv.get(x, top, z) != "minecraft:air" or cv.get(x, top + 1, z) in ("minecraft:air", "void"): continue
                if any(abs(x - vx) <= 2 and abs(z - vz) <= 2 for (vx, vz) in W.VENTS): continue
                r = noise(x, z, 50 + k)
                if r > 0.03: continue
                L = 2 + int(noise(x, z, 60) * 4)
                if any(cv.get(x, top - i, z) != "minecraft:air" for i in range(L + 1)): continue
                if th == "garden":
                    for i in range(L): cv.set(x, top - i, z, 'weeping_vines ["weeping_vines_age"=25]')
                elif th in ("crystal", "dark", "forge") and r < 0.012:
                    cv.fill(x, top - L + 1, z, x, top, z, 'iron_chain ["pillar_axis"="y"]')
                    cv.set(x, top - L, z, 'soul_lantern ["hanging"=true]' if th != "forge" else 'lantern ["hanging"=true]')
                else:
                    blk = "bone_block" if th == "dark" else "basalt"
                    cv.fill(x, top - L + 1, z, x, top, z, blk); cv.set(x, top - L, z, 'pointed_dripstone ["hanging"=true,"dripstone_thickness"="tip"]')
                n += 1
    return n

SKIP_SEAL = [(-30, 43, -5, 100, 53, 5), (-23, 43, -14, 7, 53, 14), (-12, 43, 5, -4, 52, 112)]          # the existing subway (E-W tunnel, hub hall, south spur): never wall it in
def lining_block(x, wy, z):
    """the exposed rock of the cavern, the groove and the halls: blackstone / basalt with glowing magma veins, netherrack, nether ores, gilded flecks (a pure function of the position: a change in one place never
    reshuffles the rock of the other pieces)"""
    v = vnoise(x + wy * 0.7, z + wy * 0.9, 7, 51)
    if abs(v - 0.55) < 0.022: return "magma"
    r = noise3(x, wy, z, 71); p = noise3(x // 3, wy // 3, z // 3, 17)
    if r < 0.018: return "nether_gold_ore" if noise3(x, wy, z, 72) < 0.7 else "quartz_ore"
    if r < 0.026: return "gilded_blackstone"
    if r < 0.030: return "crying_obsidian"
    if r < 0.036: return "magma" if wy < 0 else "shroomlight"
    if p < 0.18: return "basalt"
    if p < 0.30: return "smooth_basalt"
    if p < 0.40: return "netherrack"
    if p < 0.50: return "cobbled_deepslate"
    if p < 0.55: return "polished_blackstone"
    return "blackstone"

def seal(cv, rng):
    """1-block lining around every carved air cell where the neighbour is untouched natural rock: it seals natural caves, aquifers and lava pockets out of the void/groove/chambers (hell rock, see lining_block)."""
    todo = []
    N6 = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
    for (i, j), s in cv.t.items():
        x0, z0 = H.tile_origin(i, j)
        trig = [n == "minecraft:air" or n.endswith(("_stairs", "_slab")) or not W.classify(n, st)[0] for (n, st) in s.palette]       # air and every block that does not fill its cell (lantern, chain, bars, lava, plants ...)
        for lx in range(H.P):
            for lz in range(H.P):
                for y in range(H.HT):
                    ci = s.cells[s.idx(lx, y, lz)]
                    if ci < 0 or not trig[ci]: continue
                    for dx, dy, dz in N6:
                        nx, ny, nz = lx + dx, y + dy, lz + dz
                        if 0 <= nx < H.P and 0 <= ny < H.HT and 0 <= nz < H.P: v = s.cells[s.idx(nx, ny, nz)] < 0
                        elif 0 <= ny < H.HT: v = cv.get(x0 + nx, ny - H.YOFF, z0 + nz) == "void"
                        else: v = False
                        if v: todo.append((x0 + nx, ny - H.YOFF, z0 + nz))
    done = set(); n = 0
    for (x, gy, z) in todo:
        if (x, gy, z) in done: continue
        done.add((x, gy, z)); wy = gy + 57
        if any(a <= x <= c and b <= wy <= e and f <= z <= h for (a, b, f, c, e, h) in SKIP_SEAL): continue
        cv.set(x, gy, z, lining_block(x, wy, z)); n += 1
    return n

HALL_SEED = {1: 2, 2: 1, 3: 2, 4: 14}                               # every hall has its own random stream (so a change in one hall never reshuffles another)
def build(seed=9):
    allowed = {(i, j) for i in range(0, 4) for j in range(-2, 6)}
    cv = H.Canvas(allowed); info = {}; rng = random.Random(seed)
    H.USED.clear(); W.VENTS.clear(); W.VENT_LANDING.clear(); W.STATS.clear()
    cavity(cv)
    rails = []; groove(cv, rails)
    for k, pads in {1: ((22, 99), (20, 99)), 2: ((22, 5), (24, 5)), 3: ((22, 99), (20, 99)), 4: ((22, 5), (24, 5))}.items():     # the sign job accepts deepslate bricks as the block under a sign / its lantern post
        for (px, pz) in pads: cv.set(px, g(UP.LEVELS[k]), pz, "deepslate_bricks")
    info["erebus"] = erebus2(cv, rng)
    info["moat_falls"] = moat_falls(cv)
    for k in (1, 2, 3, 4): info[f"S{k}"] = chamber2(cv, k, random.Random(HALL_SEED[k]))
    info["sealed"] = seal(cv, random.Random(77))
    info["ceiling_decor"] = ceiling_decor(cv, random.Random(78))
    info['lanterns_removed'] = W.fix_standing_lanterns(cv)                              # standing lanterns on stairs / slabs / glass would pop off in the game
    for t in cv.t.values(): t.validate_supports()                                      # what the saved pieces will really contain (hanging lanterns without support are dropped) - the light cover must see that
    info["lights"] = W.cover_lights(cv, H, LIGHT_LEVEL, g); info["stats"] = dict(W.STATS, vents=len(W.VENTS))
    return cv, info, rails

def finish_save(cv, out, info):
    cmds = []
    H.G = 6
    for (i, j), s2, x0, z0 in H.finish(cv, info):
        name = f"uw_{i}_{j}".replace("-", "m")
        s2.save(os.path.join(out, "structures", "cw", name + ".mcstructure")); cmds.append(f"structure load cw:{name} {x0} {Y0} {z0}")
        print(f"{name}: height {s2.sy} palette {len(s2.palette)} support fixes {getattr(s2, 'support_fixes', None)}")
    open(os.path.join(out, "place_cmds.txt"), "w").write("\n".join(cmds) + "\n")

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(os.path.join(out, "structures", "cw"), exist_ok=True)
    import time; t0 = time.time()
    cv, info, rails = build(); print("built in %.1fs" % (time.time() - t0)); print({k: (v if not isinstance(v, dict) else v) for k, v in info.items()})
    finish_save(cv, out, info)
    if len(sys.argv) > 2 and sys.argv[2] == "preview":
        sys.path.insert(0, os.path.join(HERE, "pylibs")); import harbor_preview as V
        for yy in (-50, -40, 20, -4):
            V.slice_h(cv, os.path.join(out, f"uw_slice_{yy}.png"), g(yy), (-40, -12, 86, 114), S=4)
