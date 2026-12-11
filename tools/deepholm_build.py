#!/usr/bin/env python3
"""Deepholm: an underground city carved into the East Ridge around (150,40).  usage: deepholm_build.py <outdir> [preview]  -> structures/cw/deep_<i>_<j>.mcstructure + place_cmds.txt
Reuses harbor_build's Canvas (world-coordinate drawing, 30x30 tiles) with the tile grid origin at (135,40): tile (i,j) = x 120+30i.., z 25+30j..   Cavern: ellipse centre (150,40) rx 30 rz 40, floor y64 (g7),
ceiling = dome (38 high) clipped to ground-9.  The East line enters from the west on the straight z=40 and the Fair line leaves east: both are protected (void) columns; their tunnel lining inside the cavern
was removed from the data by deepholm_prep.py."""
import json, math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import harbor_build as H
import bldg
from bldg import stair, slab
H.CX, H.CZ, H.G = 135, 40, 7
G = 7                                                    # g6-style level of the cavern floor block (world y64)
bldg.PALETTES["deepslate"] = ("deepslate_bricks", "yellow_stained_glass", "polished_deepslate")
bldg.PALETTES["slate"] = ("stone_bricks", "orange_stained_glass", "polished_andesite")
bldg.PALETTES["tuff"] = ("polished_tuff", "light_blue_stained_glass", "smooth_stone")
CAVE = dict(cx=150.0, cz=40.0, rx=30.0, rz=36.0)
E = H.E

def noise(x, z, s=1):
    h = (x * 73856093 ^ z * 19349663 ^ s * 83492791) & 0xffffffff; return ((h * 2654435761) & 0xffff) / 65535.0
def vnoise(x, z, sc, s=1):
    fx, fz = x / sc, z / sc; x0, z0 = math.floor(fx), math.floor(fz); tx, tz = fx - x0, fz - z0
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    a, b, c, d = noise(x0, z0, s), noise(x0 + 1, z0, s), noise(x0, z0 + 1, s), noise(x0 + 1, z0 + 1, s)
    return (a * (1 - tx) + b * tx) * (1 - tz) + (c * (1 - tx) + d * tx) * tz
def cave_r(x, z):                                          # superellipse (exponent 4): a rounded rectangle x 120..180, z 4..76
    dx, dz = abs(x - CAVE["cx"]) / CAVE["rx"], abs(z - CAVE["cz"]) / CAVE["rz"]
    return (dx ** 4 + dz ** 4) ** 0.25 + (vnoise(x, z, 7, 3) - 0.5) * 0.08
def in_cave(x, z, m=0.0): return cave_r(x, z) <= 1.0 - m / 30.0
def ground_y(x, z): return 63 + max(E(x, z), 0)
def ceil_y(x, z):                                          # last air block (world y) of the cavern at (x,z)
    re = min(1.4, math.hypot((x - CAVE["cx"]) / CAVE["rx"], (z - CAVE["cz"]) / CAVE["rz"]))
    h = 10 + 36 * math.sqrt(max(0.0, 1 - 0.45 * re * re)) + (vnoise(x, z, 5, 4) - 0.5) * 3
    return int(min(64 + h, ground_y(x, z) - 9))
def g(y): return y - 57                                    # world y -> canvas g6 y

_orig_lot_free = H.lot_free
def lot_free(x1, z1, x2, z2, margin=1):
    for (x, z) in ((x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, z1), ((x1 + x2) // 2, z2), (x1, (z1 + z2) // 2), (x2, (z1 + z2) // 2)):
        if not in_cave(x, z, 3): return False
    return _orig_lot_free(x1, z1, x2, z2, margin)
H.lot_free = lot_free

def height_ok(x, z, w, d, need):                           # need = blocks above the floor block that the building needs
    return min(ceil_y(xx, zz) for xx in range(x, x + w + 1, 3) for zz in range(z, z + d + 1, 3)) - 64 >= need

def carve(cv):
    for x in range(int(CAVE["cx"]) - 34, int(CAVE["cx"]) + 35):
        for z in range(int(CAVE["cz"]) - 44, int(CAVE["cz"]) + 45):
            if not in_cave(x, z): continue
            yc = ceil_y(x, z)
            if yc < 66: continue
            cv.fill(x, g(65), z, x, g(yc), z, "air")
            cv.fill(x, g(58), z, x, g(63), z, "stone"); cv.set(x, g(64), z, "stone_bricks" if noise(x, z) < 0.85 else "cobbled_deepslate")
            if yc + 1 <= ground_y(x, z) - 2:                                            # ceiling skin + glow
                cv.set(x, g(yc + 1), z, "deepslate" if noise(x, z, 5) < 0.9 else "tuff")
                if noise(x, z, 6) < 0.012: cv.set(x, g(yc + 1), z, "glowstone")
    # stalactites (dripstone block cones) hanging from the ceiling
    rng = random.Random(11)
    for _ in range(140):
        x, z = rng.randint(120, 180), rng.randint(0, 80)
        if not in_cave(x, z, 2) or (x, z) in H.PROT: continue
        yc = ceil_y(x, z); n = rng.randint(2, 5)
        for k in range(n):
            if yc - k > 70: cv.set(x, g(yc - k), z, "dripstone_block")

def station(cv, rng):
    """East-line platforms on the straight z=40, x 126..154: paving, yellow safety line, benches, lamp posts, hall pillars"""
    zc = 40
    for x in range(126, 155):
        for side in (-1, 1):
            for k in range(3, 8):
                z = zc + side * k
                if (x, z) in H.PROT or not in_cave(x, z): continue
                cv.set(x, g(64), z, "yellow_concrete" if k == 3 else ("polished_andesite" if (x + k) % 5 else "smooth_stone"))
        if (x - 126) % 8 == 4:
            for side in (-1, 1):
                z = zc + side * 6
                cv.fill(x, g(65), z, x, g(69), z, "iron_bars"); cv.set(x, g(70), z, "sea_lantern")
        if (x - 126) % 9 == 2:
            for side in (-1, 1): cv.set(x, g(65), zc + side * 5, stair("spruce", "S" if side == -1 else "N"))
    for x in range(128, 156, 6):                                                    # hall pillars flanking the platforms with arches overhead
        for side in (-1, 1):
            z = zc + side * 9
            if not in_cave(x, z): continue
            yc = min(ceil_y(x, z), 80)
            cv.fill(x, g(65), z, x, g(yc - 1), z, "deepslate_bricks"); cv.set(x, g(66), z, "chiseled_deepslate")
            cv.set(x, g(70), z, "lantern") if False else None

def mushroom(cv, x, z, rng):
    h = rng.randint(4, 7)
    cv.fill(x, g(65), z, x, g(64 + h), z, "mushroom_stem")
    r = 2 if h < 6 else 3
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            if dx * dx + dz * dz <= r * r + 1: cv.set(x + dx, g(65 + h), z + dz, "red_mushroom_block" if rng.random() < 0.9 else "mushroom_stem")
    cv.set(x, g(66 + h), z, "red_mushroom_block")

def crystal(cv, x, z, h, rng):
    for k in range(h):
        w = max(0, 2 - k // 3)
        for dx in range(-w, w + 1):
            for dz in range(-w, w + 1):
                if abs(dx) + abs(dz) <= w + (1 if k < 2 else 0): cv.set(x + dx, g(65 + k), z + dz, "amethyst_block" if (k + dx + dz) % 3 else "purple_stained_glass")
    cv.set(x, g(65 + h), z, "sea_lantern")

def row_pack(cv, rect, rng, added, kind, rows, nmax):
    """pack lots left-to-right along rows (z offsets in `rows`); kind 'tower' (deepslate/stone mid-rise) or 'house'"""
    x1, z1, x2, z2 = rect; placed = 0
    for zr in rows:
        x = x1
        while x < x2 - 8 and placed < nmax:
            w, d = rng.choice(((12, 10), (10, 10), (10, 9)) if kind == "tower" else ((9, 8), (8, 8), (10, 9)))
            ok = False
            for dz in (0, 1, 2, 3):
                z = z1 + zr + dz
                if z + d > z2 or x + w > x2: continue
                mc = min(ceil_y(xx, zz) for xx in range(x, x + w + 1, 3) for zz in range(z, z + d + 1, 3))
                if kind == "tower":
                    F = min(rng.randint(2, 7), (mc - 64 - 8) // 4)
                    if F < 2: continue
                elif mc - 64 < 12: continue
                if not lot_free(x - 1, z - 1, x + w + 1, z + d + 2, 0): continue
                if kind == "tower": H.tower_lot(cv, added, [], 0, 0, x, z, w, d, F, rng.choice(("deepslate", "slate", "tuff")), "terrace", rng)
                else: H.house_lot(cv, added, [], 0, 0, x, z, w, d, rng.choice(["stone", "brick", "cottage"]), rng)
                placed += 1; ok = True; x += w + 3; break
            if not ok: x += 2
    return placed

def pave(cv, rect, blk):
    x1, z1, x2, z2 = rect
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if in_cave(x, z, 1) and (x, z) not in H.PROT and (x, z) not in H.OCC and (x, z) not in H.USED: cv.set(x, g(64), z, blk(x, z) if callable(blk) else blk)

def plaza(cv, cx, cz, rng):
    for x in range(cx - 10, cx + 11):
        for z in range(cz - 7, cz + 8):
            if in_cave(x, z, 1) and (x, z) not in H.PROT and (x, z) not in H.USED: cv.set(x, g(64), z, "smooth_stone" if (x + z) % 4 else "polished_andesite")
    if H.lot_free(cx - 3, cz - 3, cx + 3, cz + 3, 0):
        cv.fill(cx - 3, g(64), cz - 3, cx + 3, g(65), cz + 3, "stone_bricks"); cv.fill(cx - 2, g(65), cz - 2, cx + 2, g(65), cz + 2, "water")
        crystal(cv, cx, cz, 14, rng); H.mark(cx - 3, cz - 3, cx + 3, cz + 3)
    for k, col in enumerate(("red", "white", "yellow", "blue", "orange", "lime")):
        x = cx - 9 + (k % 3) * 7; z = cz + (-6 if k < 3 else 4)
        if not H.lot_free(x, z, x + 4, z + 2, 0): continue
        cv.fill(x, g(65), z, x, g(67), z, "oak_fence"); cv.fill(x + 4, g(65), z, x + 4, g(67), z, "oak_fence")
        cv.fill(x, g(68), z, x + 4, g(68), z + 2, f"{col}_wool"); cv.fill(x + 1, g(65), z + 1, x + 3, g(65), z + 1, "spruce_planks"); H.mark(x, z, x + 4, z + 2)

def lake(cv, lx, lz, rng):
    for x in range(lx - 12, lx + 13):
        for z in range(lz - 9, lz + 10):
            d = math.hypot((x - lx) / 12.0, (z - lz) / 9.0)
            if d < 1.0 and in_cave(x, z, 2) and (x, z) not in H.PROT and (x, z) not in H.USED:
                if d < 0.86: cv.fill(x, g(60), z, x, g(64), z, "water"); cv.set(x, g(59), z, "sand")
                else: cv.set(x, g(64), z, "stone_bricks")
    H.mark(lx - 12, lz - 9, lx + 12, lz + 9)
    wx, wz = lx + 6, lz - 6                                                           # waterfall: ONE source block at the ceiling vent (it falls into the lake; a column of sources would spread sideways)
    cv.set(wx, g(ceil_y(wx, wz)), wz, "water")
    for (px, pz) in ((lx - 13, lz), (lx + 13, lz), (lx, lz - 11), (lx, lz + 11)):
        if in_cave(px, pz, 3) and (px, pz) not in H.PROT: cv.fill(px, g(65), pz, px, g(68), pz, "iron_bars"); cv.set(px, g(69), pz, "sea_lantern")

def gardens(cv, rects, rng, n_m, n_c):
    for kind, n in (("m", n_m), ("c", n_c)):
        c = 0; tries = 0
        while c < n and tries < 400:
            tries += 1; x1, z1, x2, z2 = rng.choice(rects); x, z = rng.randint(x1, x2), rng.randint(z1, z2)
            if in_cave(x, z, 4) and H.lot_free(x - 2, z - 2, x + 2, z + 2, 0):
                if kind == "m": cv.fill(x - 2, g(64), z - 2, x + 2, g(64), z + 2, "moss_block"); mushroom(cv, x, z, rng)
                else: crystal(cv, x, z, rng.randint(5, 9), rng)
                H.mark(x - 2, z - 2, x + 2, z + 2); c += 1

def streets(cv, rng):
    """avenues (6 wide) along z=29 and z=51 and N-S connectors at x=124/150/176 where free: sidewalks, asphalt, centre dashes, lamps"""
    def road_cell(x, z, along, off):
        if not in_cave(x, z, 1) or (x, z) in H.PROT or (x, z) in H.OCC or (x, z) in H.USED: return
        if abs(off) == 3: cv.set(x, g(64), z, "polished_andesite")
        elif off == 0 and along % 4 < 2: cv.set(x, g(64), z, "yellow_concrete")
        else: cv.set(x, g(64), z, "black_concrete")
    for zc in (29, 51):
        for x in range(122, 179):
            for off in range(-3, 4): road_cell(x, zc + off, x, off)
            if (x - 122) % 9 == 4:
                for sd in (-3, 3):
                    z = zc + sd
                    if in_cave(x, z, 2) and (x, z) not in H.PROT and (x, z) not in H.USED: cv.fill(x, g(65), z, x, g(68), z, "iron_bars"); cv.set(x, g(69), z, "sea_lantern")
    for xc in (124, 150, 176):
        for z in range(8, 74):
            if 27 <= z <= 53: continue
            for off in range(-3, 4): road_cell(xc + off, z, z, off)

TILES = {(i, j): "x" for i in range(0, 2) for j in range(-1, 2)}                        # tiles the canvas may write to

def build(seed=5):
    allowed = set(TILES) | {(-1, 0), (2, 0), (-1, -1), (-1, 1), (2, -1), (2, 1)}
    cv = H.Canvas(allowed); info = {}; rng = random.Random(seed); added = []
    H.USED.clear()
    carve(cv)
    pave(cv, (122, 6, 178, 28), "polished_deepslate"); pave(cv, (122, 52, 178, 74), "cobbled_deepslate")
    info["towers"] = row_pack(cv, (124, 9, 177, 29), rng, added, "tower", (0,), 8)
    info["houses"] = row_pack(cv, (124, 52, 152, 74), rng, added, "house", (0, 11), 12) + row_pack(cv, (124, 20, 177, 29), rng, added, "house", (0,), 8)
    lake(cv, 164, 63, rng)
    plaza(cv, 166, 46, rng)
    gardens(cv, [(124, 30, 140, 34), (124, 46, 140, 50), (152, 7, 176, 28), (126, 54, 150, 72)], rng, 6, 6)
    streets(cv, rng)
    station(cv, rng)
    return cv, info

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(os.path.join(out, "structures", "cw"), exist_ok=True)
    cv, info = build(); cmds = []
    for (i, j), s2, x0, z0 in H.finish(cv, info):
        name = f"deep_{i}_{j}".replace("-", "m")
        s2.save(os.path.join(out, "structures", "cw", name + ".mcstructure")); cmds.append(f"structure load cw:{name} {x0} {H.Y0} {z0}")
        print(f"{name}: {info} height {s2.sy} palette {len(s2.palette)} support fixes {getattr(s2, 'support_fixes', None)}")
    open(os.path.join(out, "place_cmds.txt"), "w").write("\n".join(cmds) + "\n")
    if len(sys.argv) > 2 and sys.argv[2] == "preview":
        sys.path.insert(0, os.path.join(HERE, "pylibs")); import harbor_preview as V
        V.render(cv, os.path.join(out, "deep_preview"), box=(112, -6, 190, 90), clip=lambda x, z: ceil_y(x, z) - 57)
