#!/usr/bin/env python3
"""Harbor City: a port city on the west shore of the bay / river mouth, built from 30x30 tiles like Metro Central.
usage: harbor_build.py <outdir> [preview]   -> <outdir>/structures/cw/harbor_<i>_<j>.mcstructure, place_cmds.txt, harbor_plan.json (+ harbor_preview.png when PIL is available)

Everything is drawn in WORLD coordinates into a Canvas that hands every cell to the 30x30 tile it falls into (tile (i,j) covers x = CX-15+30i .. +29, z = CZ-15+30j .. +29, CX,CZ = -150,122).
y in the canvas is 'g6' height: 6 = the ground surface block (world y63); a tile struct starts at world y49 (struct y = g6 + 8) so the waterfront can fill down into the bay.
Columns that belong to roads/rails (roads3.bin, any type != 0) or to settlements (occupied.json) are never touched (void)."""
import json, math, os, random, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mcstruct import Struct
import bldg, bldg2
from bldg import B, stair, slab

G = 6; YOFF = 8; Y0 = 63 - G - YOFF            # world y of struct y=0  (49)
CX, CZ, P = -150, 122, 30
HT = 112                                         # struct height of every tile (trimmed on save)
SEA = 62                                         # top water block (g6 5 = y62)
raw = open(os.path.join(HERE, "terrain_e.bin"), "rb").read()
def E(x, z): return 0 if (x < -288 or x > 271 or z < -224 or z > 223) else (raw[(x + 288) * 448 + (z + 224)] + 128) % 256 - 128
def wet(x, z): return E(x, z) <= -2             # real water (E=-1 is a dry sand beach at y62)

ROAD = {}
_rr = open(os.path.join(HERE, "roads3.bin"), "rb").read()
for _i in range(0, len(_rr), 7):
    _x, _z, _y, _t, _f = struct.unpack("<hhBBB", _rr[_i:_i + 7]); ROAD[(_x, _z)] = (_y, _t, _f)
RAIL = {c for c, v in ROAD.items() if v[2] & 0x3f}
PROT = {c for c, v in ROAD.items() if v[1] != 0}                                      # roads / rails / bridges / beds: untouchable
_occ_path = os.path.join(HERE, "occupied_cols.json")
OCC = {tuple(c) for c in json.load(open(_occ_path))} if os.path.exists(_occ_path) else set()

def tile_of(x, z): return ((x - (CX - 15)) // P, (z - (CZ - 15)) // P)
def tile_origin(i, j): return CX - 15 + P * i, CZ - 15 + P * j

class Canvas:
    """world-coordinate drawing surface; set/fill have the Struct API so the bldg builders can draw into it through B(cv, ox, oy, oz)"""
    def __init__(self, allowed): self.t = {}; self.allowed = allowed
    def tile(self, i, j):
        if (i, j) not in self.allowed: return None
        if (i, j) not in self.t:
            s = Struct(P, HT, P); s.fill_all("void"); self.t[(i, j)] = s
        return self.t[(i, j)]
    def set(self, x, y, z, b):
        i, j = tile_of(x, z); s = self.tile(i, j)
        if s is not None and 0 <= y + YOFF < HT: s.set(x - tile_origin(i, j)[0], y + YOFF, z - tile_origin(i, j)[1], b)
    def fill(self, x1, y1, z1, x2, y2, z2, b):
        x1, x2 = sorted((x1, x2)); y1, y2 = sorted((y1, y2)); z1, z2 = sorted((z1, z2))
        y1 = max(y1, -YOFF); y2 = min(y2, HT - 1 - YOFF)
        if y1 > y2: return
        for i in range(tile_of(x1, z1)[0], tile_of(x2, z2)[0] + 1):
            for j in range(tile_of(x1, z1)[1], tile_of(x2, z2)[1] + 1):
                s = self.tile(i, j)
                if s is None: continue
                ox, oz = tile_origin(i, j)
                s.fill(max(x1, ox) - ox, y1 + YOFF, max(z1, oz) - oz, min(x2, ox + P - 1) - ox, y2 + YOFF, min(z2, oz + P - 1) - oz, b)
    def get(self, x, y, z):
        i, j = tile_of(x, z); s = self.tile(i, j)
        if s is None: return "void"
        return s.get(x - tile_origin(i, j)[0], y + YOFF, z - tile_origin(i, j)[1])

USED = set()                                                                        # columns of buildings already placed (lots keep clear of them)
def mark(x1, z1, x2, z2):
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1): USED.add((x, z))

def free(cells, margin=1):
    """True when no cell of the set (x,z) is protected / settlement-occupied / water"""
    for (x, z) in cells:
        for dx in range(-margin, margin + 1):
            for dz in range(-margin, margin + 1):
                c = (x + dx, z + dz)
                if c in PROT or c in OCC or c in SHORE or c in USED or wet(*c): return False
    return True
def lot_free(x1, z1, x2, z2, margin=1): return free([(x, z) for x in range(x1, x2 + 1) for z in range(z1, z2 + 1)], margin)
def land(x, z): return E(x, z) >= -1 and (x, z) not in PROT and (x, z) not in OCC

def oak(cv, x, z, h, rng, G=G):
    cv.fill(x, G + 1, z, x, G + h, z, "oak_log")
    for dy, r in ((h - 1, 2), (h, 2), (h + 1, 1)):
        cv.fill(x - r, G + dy, z - r + (1 if r == 2 else 0), x + r, G + dy, z + r - (1 if r == 2 else 0), 'oak_leaves ["persistent_bit"=true]')
        if r == 2: cv.fill(x - r + 1, G + dy, z - r, x + r - 1, G + dy, z + r, 'oak_leaves ["persistent_bit"=true]')
    cv.set(x, G + h, z, "oak_log")

# ------------------------------------------------------------------------------------------------------------------------- plan
TILES = {(-2, 0): "midrise", (-1, 0): "railyard", (0, 0): "terminus", (1, 0): "headhouse",
         (-2, 1): "park_small", (-1, 1): "plaza_market", (0, 1): "core", (1, 1): "quay",
         (-1, 2): "lowrise", (0, 2): "docks"}
ALLOWED = set(TILES) | {(1, 2), (2, 0), (2, 1), (0, 3), (1, 3)}                       # water tiles that may receive piers / ships

def ground(cv, x1, z1, x2, z2, paving=None):
    """level the land to y63: dirt body, grass top, clear air above.  water stays untouched.  paving(x,z)->block|None overrides the grass."""
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if not land(x, z): continue
            cv.fill(x, G - 7, z, x, G - 1, z, "dirt"); cv.set(x, G, z, "grass_block"); cv.fill(x, G + 1, z, x, HT - 1 - YOFF, z, "air")

def pave(cv, x1, z1, x2, z2, block):
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if land(x, z):
                cv.set(x, G, z, block(x, z) if callable(block) else block)

def street_tile(cv, i, j, rng, edges="NSEW"):
    """6-wide street on the tile border (3 blocks of each neighbouring tile): sidewalk ring, black asphalt, dashed centre line, lamps, street trees"""
    x0, z0 = tile_origin(i, j)
    for lx in range(P):
        for lz in range(P):
            x, z = x0 + lx, z0 + lz
            if not land(x, z): continue
            dd = {"W": lx, "E": P - 1 - lx, "N": lz, "S": P - 1 - lz}
            ds = min(v for k, v in dd.items() if k in edges)
            if ds == 2: cv.set(x, G, z, "polished_andesite")
            elif ds <= 1: cv.set(x, G, z, "black_concrete")
    for k in range(0, P, 4):
        for (side, lx, lz) in (("W", 0, k), ("E", P - 1, k), ("N", k, 0), ("S", k, P - 1)):
            if side in edges and land(x0 + lx, z0 + lz): cv.set(x0 + lx, G, z0 + lz, "yellow_concrete")
    for k in (8, 21):
        for (side, lx, lz) in (("W", 2, k), ("E", P - 3, k), ("N", k, 2), ("S", k, P - 3)):
            if side not in edges: continue
            x, z = x0 + lx, z0 + lz
            if land(x, z): cv.fill(x, G + 1, z, x, G + 4, z, "iron_bars"); cv.set(x, G + 5, z, "sea_lantern")
    for (side, lx, lz) in (("W", 2, 14), ("E", P - 3, 14), ("N", 14, 2), ("S", 14, P - 3)):
        x, z = x0 + lx, z0 + lz
        if side in edges and rng.random() < 0.8 and land(x, z) and (x, z) not in OCC: oak(cv, x, z, 4, rng)

def tower_lot(cv, added, skipped, x0, z0, x, z, w, d, F, pal, crown, rng):
    X, Z = x0 + x, z0 + z
    if not lot_free(X - 1, Z - 1, X + w + 1, Z + d + 2, 0): skipped.append((X, Z)); return
    added.append(dict(x=X, z=Z, w=w, d=d, F=F)); mark(X, Z, X + w - 1, Z + d)
    bldg.tower(B(cv, x0, 0, z0), x, z, w, d, F, pal, crown, G, rng)

def house_lot(cv, added, skipped, x0, z0, x, z, w, d, style, rng):
    X, Z = x0 + x, z0 + z
    if not lot_free(X - 1, Z - 1, X + w + 1, Z + d + 2, 0): skipped.append((X, Z)); return
    added.append(dict(x=X, z=Z, w=w, d=d, F=2)); mark(X, Z, X + w - 1, Z + d)
    bldg.house(B(cv, x0, 0, z0), x, z, w, d, style, G, rng)

def zone_tile(cv, i, j, zone, rng, edges="NSEW"):
    """the generic Metro-style zone tiles"""
    x0, z0 = tile_origin(i, j); added = []; skipped = []
    ground(cv, x0, z0, x0 + P - 1, z0 + P - 1)
    street_tile(cv, i, j, rng, edges)
    T = lambda *a: tower_lot(cv, added, skipped, x0, z0, *a, rng)
    if zone in ("core", "midrise", "old_quarter", "civic", "plaza_market"): pave(cv, x0 + 3, z0 + 3, x0 + 26, z0 + 26, "stone_bricks")
    if zone == "core":
        for (x, z, w, d) in ((4, 4, 11, 12), (16, 4, 10, 12)):
            T(x, z, w, d, rng.randint(13, 18), rng.choice(["glass_blue", "glass_dark", "glass_green", "white"]), rng.choice(["spire", "stepped", "helipad"]))
        T(8, 18, 12, 8, rng.randint(6, 10), rng.choice(["stone", "white", "glass_blue"]), "terrace")
    elif zone == "midrise":
        for (x, z, w, d) in ((4, 4, 10, 10), (15, 4, 10, 10), (4, 16, 10, 9), (15, 16, 10, 9)):
            T(x, z, w, d, rng.randint(5, 9), rng.choice(["brick", "stone", "sand", "terracotta", "white"]), "terrace")
    elif zone == "old_quarter":
        for (x, z, w, d) in ((4, 4, 9, 10), (14, 4, 9, 10), (4, 16, 9, 9), (14, 16, 9, 9)):
            T(x, z, w, d, rng.randint(3, 5), rng.choice(["brick", "terracotta", "stone"]), "terrace")
    elif zone == "lowrise":
        pave(cv, x0 + 3, z0 + 3, x0 + 26, z0 + 26, "grass_block")
        for (x, z) in ((4, 4), (15, 4), (4, 15), (15, 15)):
            house_lot(cv, added, skipped, x0, z0, x, z, rng.randint(8, 10), rng.randint(8, 9), rng.choice(["timber", "brick", "whitewash", "stone", "cottage", "terracotta"]), rng)
    elif zone in ("park", "park_small"):
        for k in range(8, 22):
            if land(x0 + k, z0 + 14): cv.set(x0 + k, G, z0 + 14, "dirt_path")
            if land(x0 + 14, z0 + k): cv.set(x0 + 14, G, z0 + k, "dirt_path")
        for _ in range(16):
            x, z = x0 + rng.randint(4, 25), z0 + rng.randint(4, 25)
            if lot_free(x - 2, z - 2, x + 2, z + 2, 0) and abs(x - (x0 + 14)) > 1 and abs(z - (z0 + 14)) > 1: oak(cv, x, z, rng.randint(4, 6), rng)
        for (x, z) in ((13, 17), (15, 17), (17, 13), (17, 15)):
            if land(x0 + x, z0 + z): cv.set(x0 + x, G + 1, z0 + z, stair("spruce", "N" if z > 14 else "S"))
    elif zone == "plaza_market":
        pave(cv, x0 + 3, z0 + 3, x0 + 26, z0 + 26, "smooth_stone")
        for k, col in enumerate(("red", "white", "yellow", "blue", "orange", "lime")):
            x = x0 + 5 + (k % 3) * 8; z = z0 + 6 + (k // 3) * 10
            if not lot_free(x, z, x + 4, z + 2, 0): continue
            cv.fill(x, G + 1, z, x, G + 3, z, "oak_fence"); cv.fill(x + 4, G + 1, z, x + 4, G + 3, z, "oak_fence")
            cv.fill(x, G + 4, z, x + 4, G + 4, z + 2, f"{col}_wool"); cv.fill(x + 1, G + 1, z + 1, x + 3, G + 1, z + 1, "spruce_planks")
        cv.fill(x0 + 13, G, z0 + 12, x0 + 16, G + 1, z0 + 15, "stone_bricks"); cv.fill(x0 + 14, G + 1, z0 + 13, x0 + 15, G + 1, z0 + 14, "water"); cv.set(x0 + 14, G + 2, z0 + 13, "sea_lantern")
    elif zone == "civic":
        T(6, 4, 18, 12, 5, "stone", "terrace")
    return added, skipped

def finish(cv, plan):
    """void out every protected / occupied column, trim the tile heights and save"""
    out = []
    for (i, j), s in sorted(cv.t.items()):
        x0, z0 = tile_origin(i, j)
        for lx in range(P):
            for lz in range(P):
                c = (x0 + lx, z0 + lz)
                if c in OCC: s.fill(lx, 0, lz, lx, HT - 1, lz, "void")
                elif c in PROT:                                              # keep the road/rail column (surface, rails, headroom); everything above it is ours (shed roof, bridges over streets ...)
                    top = ROAD[c][0] - (63 - G) + 7 + YOFF
                    s.fill(lx, 0, lz, lx, min(HT - 1, top), lz, "void")
        used = 0
        for y in range(HT - 1, -1, -1):
            if any(s.cells[s.idx(x, y, z)] > 0 for x in range(P) for z in range(P)): used = y; break
        hh = min(used + 2, HT); s2 = Struct(P, hh, P); s2.palette = s.palette; s2.pidx = s.pidx
        for x in range(P):
            for z in range(P):
                for y in range(hh): s2.cells[s2.idx(x, y, z)] = s.cells[s.idx(x, y, z)]
        yield (i, j), s2, x0, z0

# ------------------------------------------------------------------------------------------------------------------------- shoreline
BOX = (-245, 95, -96, 215)                                                         # x1 z1 x2 z2: where quays are generated
SHORE = set(); WALL = set()
for _x in range(BOX[0], BOX[2] + 1):
    for _z in range(BOX[1], BOX[3] + 1):
        if wet(_x, _z):
            if any(E(_x + a, _z + b) >= -1 for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))) and (_x, _z) not in PROT: WALL.add((_x, _z))
        elif land(_x, _z) and any(wet(_x + a, _z + b) for a in range(-3, 4) for b in range(-3, 4)): SHORE.add((_x, _z))

def quay(cv, rng):
    """promenade band along the shore + a stone-brick quay wall down into the water + bollards, lamps, benches"""
    for (x, z) in SHORE:
        cv.fill(x, G - 7, z, x, G - 1, z, "dirt"); cv.fill(x, G + 1, z, x, G + 8, z, "air")
        cv.set(x, G, z, "polished_andesite" if (x + z) % 5 else "stone_bricks")
    for (x, z) in WALL:
        fl = 63 + E(x, z)
        cv.fill(x, fl - 63 + G, z, x, G - 1, z, "stone_bricks"); cv.set(x, G, z, "stone_brick_slab" if False else "stone_bricks")
        cv.fill(x, G + 1, z, x, G + 3, z, "air")
    edge = sorted(c for c in SHORE if any((c[0] + a, c[1] + b) in WALL for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))))
    for n, (x, z) in enumerate(edge):
        if n % 7 == 3: cv.set(x, G + 1, z, "cobblestone_wall")                                       # bollard
    inner = sorted(c for c in SHORE if not any(wet(c[0] + a, c[1] + b) for a in range(-1, 2) for b in range(-1, 2)) and any(wet(c[0] + a, c[1] + b) for a in range(-3, 4) for b in range(-3, 4)))
    for n, (x, z) in enumerate(inner):
        if (x * 3 + z * 5) % 11 == 0 and free([(x, z)], 0): cv.fill(x, G + 1, z, x, G + 4, z, "iron_bars"); cv.set(x, G + 5, z, "sea_lantern")
        elif (x * 7 + z * 3) % 29 == 0: cv.set(x, G + 1, z, stair("spruce", "E"))

# ------------------------------------------------------------------------------------------------------------------------- piers, ships, cranes, lighthouse
def pier(cv, x, z, length, rng):
    """wooden pier heading east: 3-wide deck at quay level on log piles, fence rails, lamps"""
    for xx in range(x, x + length):
        for zz in range(z, z + 3):
            if (xx, zz) in PROT or (xx, zz) in OCC: continue
            cv.set(xx, G, zz, "spruce_planks" if (xx // 2 + zz) % 2 else "dark_oak_planks")
            cv.fill(xx, G + 1, zz, xx, G + 6, zz, "air")
        if (xx - x) % 4 == 0:
            for zz in (z, z + 2):
                fl = E(xx, zz) + G
                if fl < G: cv.fill(xx, fl, zz, xx, G - 1, zz, "stripped_oak_log")
        if (xx - x) % 2 == 1:
            for zz in (z, z + 2): cv.set(xx, G + 1, zz, "oak_fence")
        if (xx - x) % 6 == 3:
            for zz in (z, z + 2): cv.fill(xx, G + 1, zz, xx, G + 3, zz, "oak_fence"); cv.set(xx, G + 4, zz, "lantern")
    for zz in range(z, z + 3): cv.set(x + length - 1, G + 1, zz, "oak_fence")

def hull_ok(x1, x2, zc, hw, depth=4):
    return all(E(x, z) <= -depth for x in range(x1, x2 + 1) for z in range(zc - hw, zc + hw + 1))

def steamer(cv, x0, zc, rng, L=24):
    """cargo steamer, bow east, 7 wide: black hull with red waterline, white superstructure, striped funnel, mast, cargo hatches"""
    def hw(u): return 3 if 2 <= u <= L - 9 else (u + 1 if u < 2 else int(round(3 * (L - 1 - u) / 7)))
    for u in range(L):
        x = x0 + u; w = hw(u)
        for dz in range(-w, w + 1):
            z = zc + dz; edge = abs(dz) == w
            cv.fill(x, 3, z, x, 4, z, "red_concrete"); cv.fill(x, 5, z, x, 6, z, "black_concrete")
            cv.set(x, 7, z, "dark_oak_planks" if not edge else "gray_concrete")
            cv.fill(x, 8, z, x, 12, z, "air")
            if edge and u % 2 == 0: cv.set(x, 8, z, "iron_bars")
    for u in range(L - 7, L - 1):                                                       # cargo hatches forward
        for dz in (-1, 0, 1):
            if u % 3: cv.set(x0 + u, 8, zc + dz, "dark_oak_trapdoor ['open_bit'=false]".replace("'", '"') if False else "gray_concrete")
    for u in range(3, 10):                                                              # superstructure (stern)
        for dz in range(-2, 3):
            x, z = x0 + u, zc + dz
            shell = u in (3, 9) or abs(dz) == 2
            cv.fill(x, 8, z, x, 11, z, ("white_concrete" if shell else "air")); 
            if shell and u not in (3, 9) and abs(dz) == 2 and 9 <= 10: cv.set(x, 10, z, "glass")
            cv.set(x, 12, z, "light_gray_concrete")
    cv.fill(x0 + 5, 13, zc - 1, x0 + 7, 14, zc + 1, "white_concrete"); cv.fill(x0 + 5, 15, zc - 1, x0 + 7, 15, zc + 1, "glass")                # bridge
    cv.fill(x0 + 5, 16, zc - 1, x0 + 7, 16, zc + 1, "light_gray_concrete")
    cv.fill(x0 + 7, 13, zc, x0 + 8, 17, zc + 1, "black_concrete"); cv.fill(x0 + 7, 15, zc, x0 + 8, 15, zc + 1, "red_concrete")                 # funnel
    cv.fill(x0 + L - 8, 8, zc, x0 + L - 8, 15, zc, "oak_fence"); cv.fill(x0 + 4, 12, zc, x0 + 4, 17, zc, "oak_fence")

def galleon(cv, x0, zc, rng, L=22):
    """three-masted sailing ship, bow east: wooden hull with raised stern, white square sails"""
    def hw(u): return 3 if 2 <= u <= L - 8 else (u + 1 if u < 2 else int(round(3 * (L - 1 - u) / 6)))
    for u in range(L):
        x = x0 + u; w = hw(u)
        for dz in range(-w, w + 1):
            z = zc + dz; edge = abs(dz) == w
            cv.fill(x, 3, z, x, 5, z, "dark_oak_planks"); cv.fill(x, 6, z, x, 6, z, "spruce_planks" if edge else "dark_oak_planks")
            cv.set(x, 7, z, "spruce_planks"); cv.fill(x, 8, z, x, 20, z, "air")
            if edge: cv.set(x, 8, z, "dark_oak_fence")
            if u < 5: cv.set(x, 8, z, "dark_oak_planks"); cv.set(x, 9, z, "dark_oak_fence" if edge else "air")           # raised stern castle
    for (u, h) in ((6, 16), (11, 19), (16, 15)):                                         # masts + square sails
        x = x0 + u; cv.fill(x, 8, zc, x, 8 + h, zc, "stripped_spruce_log")
        for tier, (ya, wd) in enumerate(((10, 3), (10 + h // 2 - 1, 3))):
            if ya + 4 > 8 + h: continue
            cv.fill(x - 1, ya, zc - wd, x - 1, ya + 3, zc + wd, "white_wool"); cv.fill(x, ya + 4, zc - wd - 1, x, ya + 4, zc + wd + 1, "oak_fence")
    cv.set(x0 + L - 1, 8, zc, "dark_oak_fence"); cv.fill(x0 + L, 8, zc, x0 + L + 2, 9, zc, "oak_fence")                     # bowsprit

def fishing_boat(cv, x0, zc, rng, L=9):
    def hw(u): return 1 if 1 <= u <= L - 3 else (0 if u == 0 or u == L - 1 else 1)
    for u in range(L):
        x = x0 + u; w = hw(u)
        for dz in range(-w, w + 1):
            z = zc + dz
            cv.fill(x, 4, z, x, 5, z, "spruce_planks"); cv.set(x, 6, z, "oak_planks"); cv.set(x, 7, z, "oak_planks" if abs(dz) < w or w == 0 else "oak_slab")
            cv.fill(x, 8, z, x, 11, z, "air")
    for u in range(2, 5):
        for dz in (-1, 0, 1):
            cv.fill(x0 + u, 8, zc + dz, x0 + u, 9, zc + dz, "white_concrete" if (u in (2, 4) or abs(dz) == 1) else "air")
        cv.set(x0 + u, 10, zc, "white_concrete")
    cv.fill(x0 + 6, 8, zc, x0 + 6, 12, zc, "oak_fence"); cv.set(x0 + 6, 12, zc + 1, "white_wool") if False else None
    cv.fill(x0 + 6, 10, zc + 1, x0 + 7, 11, zc + 1, "orange_wool")

def gantry_crane(cv, x, z, rng):
    """quay gantry crane: four yellow legs, girder over the quay and out over the water (jib east), cab, hoist cable"""
    for dx in (0, 4):
        for dz in (0, 8):
            cv.fill(x + dx, G + 1, z + dz, x + dx + 1, G + 14, z + dz + 1, "yellow_concrete")
    for dz in (0, 8):
        cv.fill(x, G + 14, z + dz, x + 5, G + 14, z + dz + 1, "gray_concrete")
    cv.fill(x, G + 15, z, x + 1, G + 15, z + 9, "gray_concrete"); cv.fill(x + 4, G + 15, z, x + 5, G + 15, z + 9, "gray_concrete")
    for ex in range(x + 5, x + 16):                                                         # jib over the water
        cv.fill(ex, G + 15, z + 3, ex, G + 15, z + 6, "yellow_concrete"); cv.set(ex, G + 16, z + 4, "iron_bars"); cv.set(ex, G + 16, z + 5, "iron_bars")
    cv.fill(x + 2, G + 16, z + 3, x + 4, G + 18, z + 6, "white_concrete"); cv.fill(x + 2, G + 17, z + 3, x + 4, G + 17, z + 3, "glass")   # operator cab
    cv.fill(x + 12, G + 8, z + 4, x + 12, G + 14, z + 4, "chain" if False else "iron_bars"); cv.fill(x + 11, G + 5, z + 3, x + 13, G + 7, z + 5, rng.choice(["red_concrete", "blue_concrete", "orange_concrete"]))

def containers(cv, x1, z1, x2, z2, rng):
    """container yard: stacks of 6x3 coloured containers up to 3 high"""
    cols = ["red", "blue", "orange", "green", "yellow", "light_gray", "brown", "cyan"]
    for x in range(x1, x2 - 4, 7):
        for z in range(z1, z2 - 2, 4):
            if not lot_free(x, z, x + 5, z + 2, 0) or rng.random() < 0.18: continue
            for lvl in range(rng.randint(1, 3)):
                cv.fill(x, G + 1 + lvl * 2, z, x + 5, G + 2 + lvl * 2, z + 2, rng.choice(cols) + "_concrete")
                cv.fill(x, G + 2 + lvl * 2, z + 1, x + 5, G + 2 + lvl * 2, z + 1, "gray_concrete") if False else None

def lighthouse(cv, x, z, rng):
    """round white/red tower on a stone base: ladder shaft (north side) up to a gallery with a hatch, glass lantern room with a beacon, conical roof"""
    def disc(r, y, blk):
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if dx * dx + dz * dz <= r * r + r // 2: cv.set(x + dx, y, z + dz, blk)
    def ring(r, y, blk):
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                d = dx * dx + dz * dz
                if r * r - r <= d <= r * r + r: cv.set(x + dx, y, z + dz, blk)
    for y in range(G - 4, G + 1): disc(6, y, "stone_bricks")
    H1 = 26; top = G + 1 + H1
    for k in range(H1):
        y = G + 1 + k
        ring(4, y, "stone_bricks" if k < 3 else ("red_concrete" if ((k - 3) // 4) % 2 else "white_concrete")); disc(3, y, "air")
    cv.fill(x - 1, G + 1, z + 4, x + 1, G + 3, z + 4, "air")                               # doorway on the south face
    for y in range(G + 1, top + 1): cv.set(x, y, z - 3, 'ladder ["facing_direction"=3]')   # ladder on the inside of the north wall, up through the gallery hatch
    disc(5, top, "gray_concrete"); cv.set(x, top, z - 3, 'ladder ["facing_direction"=3]')
    ring(5, top + 1, "iron_bars")
    for k in range(1, 5): ring(2, top + k, "glass")
    disc(1, top + 1, "sea_lantern"); disc(1, top + 2, "sea_lantern")
    for k in range(3): disc(3 - k, top + 5 + k, "red_concrete")
    cv.fill(x - 1, top + 8, z - 1, x + 1, top + 8, z + 1, "iron_block"); cv.set(x, top + 9, z, "beacon")      # a real beacon (3x3 iron pyramid under it): the lighthouse beam, visible over the whole bay

def place_warehouses(cv, rng, region, n, dmin=9):
    """greedily put up to n warehouses (largest that fit, w 12..24, d 9..10) inside region=(x1,z1,x2,z2) without overlapping each other"""
    x1, z1, x2, z2 = region; placed = []
    cands = []
    for w in range(24, 11, -2):
        for d in (10, 9):
            for x in range(x1, x2 - w + 2, 2):
                for z in range(z1, z2 - d + 2, 2):
                    if lot_free(x - 1, z - 1, x + w, z + d + 1, 0): cands.append((w * d, x, z, w, d))
    cands.sort(key=lambda c: (-c[0], c[1], c[2]))
    for (_, x, z, w, d) in cands:
        if len(placed) >= n: break
        if any(not (x + w + 3 < px or px + pw + 3 < x or z + d + 3 < pz or pz + pd + 3 < z) for (px, pz, pw, pd) in placed): continue
        if warehouse(cv, x, z, w, d, rng): placed.append((x, z, w, d))
    return placed

def warehouse(cv, x, z, w, d, rng, rot=0):
    """long brick warehouse, ridge along x, three loading bays on the south face, crates inside; w >= 18, d >= 9"""
    if not lot_free(x - 1, z - 1, x + w, z + d + 1, 0): return False
    pal = rng.choice(["bricks", "stone_bricks"]); mark(x - 1, z - 1, x + w, z + d + 1)
    cv.fill(x, G - 2, z, x + w - 1, G - 1, z + d - 1, "stone_bricks"); cv.fill(x, G, z, x + w - 1, G, z + d - 1, "polished_andesite")
    for yy in range(G + 1, G + 8):
        cv.fill(x, yy, z, x + w - 1, yy, z + d - 1, pal)
        cv.fill(x + 1, yy, z + 1, x + w - 2, yy, z + d - 2, "air")
    for k in range(3, w - 3, 6):                                                          # loading bays (south = +z) and a man door north
        cv.fill(x + k, G + 1, z + d - 1, x + k + 3, G + 4, z + d - 1, "air"); cv.fill(x + k, G + 5, z + d - 1, x + k + 3, G + 5, z + d - 1, "dark_oak_planks")
        cv.fill(x + k, G + 1, z, x + k + 3, G + 4, z, "air")
    for k in range(5, w - 3, 6):                                                          # high windows
        cv.fill(x + k, G + 6, z, x + k + 1, G + 6, z, "glass_pane"); cv.fill(x + k, G + 6, z + d - 1, x + k + 1, G + 6, z + d - 1, "glass_pane")
    yb = G + 8
    h = bldg2.gable(B(cv, 0, 0, 0), x, z, w, d, yb, "stone_brick", "stone_brick", pal)
    for k in range(rng.randint(5, 9)):                                                     # crates / barrels inside, along the walls
        cx, cz = x + rng.randint(2, w - 3), z + rng.choice([1, 2, d - 3, d - 2])
        cv.fill(cx, G + 1, cz, cx + 1, G + rng.randint(1, 3), cz, rng.choice(["barrel", "oak_planks", "spruce_planks"]))
    for xx in range(x + 2, x + w - 2, 6): cv.set(xx, G + 7, z + d // 2, 'lantern ["hanging"=true]')
    return True

# ------------------------------------------------------------------------------------------------------------------------- terminus station
RAIL_Y = 8                                                                          # g6 level of the rail blocks (bed block at 7, platform surface at 7)
TRACK_Z = 122; SHED_X0, SHED_X1 = -172, -142                                        # barrel-vault train shed over the platforms (x range); track ends at x=-142
HALL_X0, HALL_X1, HALL_Z0, HALL_Z1 = -141, -132, 108, 136                            # head house (concourse hall)

def terminus(cv, rng):
    PV = 7
    zc = TRACK_Z
    # --- ground under the whole station area at platform level, platforms k=3..6 + stair edge k=7 (both sides), track bed cells are untouched (protected)
    xs = range(SHED_X0 + 1, SHED_X1 - 1)
    for side in (-1, 1):
        for x in xs:
            for k in range(3, 8):
                z = zc + side * k
                if (x, z) in PROT: continue
                cv.fill(x, G - 7, z, x, G - 1, z, "dirt"); cv.set(x, G, z, "stone_bricks"); cv.fill(x, PV + 1, z, x, HT - 1 - YOFF, z, "air")
                if k == 3: cv.set(x, PV, z, "yellow_concrete")
                elif k == 7: cv.set(x, PV, z, stair("stone_brick", "S" if side == -1 else "N"))       # ascends toward the track
                else: cv.set(x, PV, z, "polished_andesite" if (x + k) % 5 else "smooth_stone")
    # --- barrel-vault shed: ribs every 6, glass between, columns on the outer edges, glass gable at the west end
    A = 13; YS = 14; RISE = 8                                                         # half span, springing level, rise
    def prof(dz): return YS + int(round(RISE * math.sqrt(max(0.0, 1 - (dz / A) ** 2))))
    for x in range(SHED_X0, SHED_X1 + 1):
        rib = (x - SHED_X0) % 6 == 0
        for dz in range(-A, A + 1):
            z = zc + dz
            y1 = prof(dz); y0 = min(y1, prof(dz - 1 if dz > 0 else dz + 1))
            blk = "stone_bricks" if rib else "glass"
            for yy in range(y0, y1 + 1): cv.set(x, yy, z, blk)
        if rib:
            for dz in (-A, A):
                cv.fill(x, PV + 1, zc + dz, x, YS - 1, zc + dz, "dark_oak_log")
            for dz in (-6, 0, 6):
                if (x, zc + dz) not in PROT: cv.set(x, prof(dz) - 1, zc + dz, 'lantern ["hanging"=true]')

    for dz in range(-A, A + 1):                                                        # east gable above the hall roof line (the hall wall tops out at y11)
        z = zc + dz
        for yy in range(14, prof(dz) + 1):
            cv.set(SHED_X1, yy, z, "iron_bars" if yy % 5 == 0 or dz % 5 == 0 else "glass")
    for dz in range(-A, A + 1):                                                        # west gable: glass wall with the train opening
        z = zc + dz; y1 = prof(dz)
        for yy in range(PV + 1, y1 + 1):
            if abs(dz) <= 4 and yy <= YS: continue
            if (x := SHED_X0) and (z, yy) and (z - zc) % 5 == 0 or yy % 5 == 0: cv.set(SHED_X0, yy, z, "iron_bars")
            else: cv.set(SHED_X0, yy, z, "glass")
    for x in range(SHED_X0, SHED_X1 + 1):                                              # lamps on the platforms under the shed
        if (x - SHED_X0) % 6 == 3:
            for side in (-1, 1): cv.set(x, PV + 4, zc + side * 5, 'lantern ["hanging"=true]') if False else None
    for x in range(SHED_X0 + 4, SHED_X1 - 3, 9):                                       # benches
        for side in (-1, 1): cv.set(x, PV + 1, zc + side * 5, stair("spruce", "S" if side == -1 else "N"))
    # --- buffer stop at the end of the track (west face of the hall is the stop)
    for dz in (-1, 0, 1): cv.set(HALL_X0, PV + 1, zc + dz, "red_concrete"); cv.set(HALL_X0, PV + 2, zc + dz, "white_concrete")

def head_house(cv, rng):
    """concourse hall at the end of the tracks: brick walls with arched glass windows, five openings to the platforms (west) and the forecourt (east), gable roof, clock tower"""
    X0, X1, Z0, Z1 = HALL_X0, HALL_X1, HALL_Z0, HALL_Z1; PV = 7; zc = TRACK_Z
    cv.fill(X0, G - 7, Z0, X1, G, Z1, "stone_bricks")
    for x in range(X0, X1 + 1):
        for z in range(Z0, Z1 + 1): cv.set(x, PV, z, "polished_andesite" if (x + z) % 7 else "smooth_stone")          # hall floor at platform level
    WH = 11                                                                          # wall top (last wall block)
    for y in range(PV + 1, WH + 1):
        for x in range(X0, X1 + 1):
            for z in range(Z0, Z1 + 1):
                if x in (X0, X1) or z in (Z0, Z1): cv.set(x, y, z, "bricks" if y > PV + 1 else "stone_bricks")
                else: cv.set(x, y, z, "air")
    for z in range(Z0 + 2, Z1 - 1, 4):                                                # tall arched windows on the north/south walls... and on both long faces between openings
        for (x, ) in ((X0,), (X1,)):
            if abs(z - zc) in (0, 1, 2, 3, 4, 5, 6, 7): continue
            cv.fill(x, PV + 3, z, x, PV + 7, z + 1, "glass_pane")
    for z in (Z0 + 3, Z1 - 3):
        for x in range(X0 + 2, X1 - 1, 3): cv.fill(x, PV + 3, z + (1 if z == Z0 + 3 else -1) * 0, x + 1, PV + 6, z, "glass_pane") if False else None
    for xx in range(X0 + 2, X1 - 1, 3):
        for z in (Z0, Z1): cv.fill(xx, PV + 3, z, xx + 1, PV + 7, z, "glass_pane")
    for (za, zb) in ((115, 119), (125, 129)):                                         # platform openings (west face) and matching forecourt doors (east face)
        for x in (X0, X1):
            cv.fill(x, PV + 1, za, x, PV + 6, zb, "air")
            for z in range(za, zb + 1): cv.set(x, PV + 7, z, "stone_bricks")
    for x in (X1,):
        cv.fill(x, PV + 1, 120, x, PV + 7, 124, "air")
    for (za, zb) in ((120, 124),):
        for z in range(za, zb + 1): cv.set(X1, PV + 8, z, "stone_bricks")
    for (za, zb) in ((115, 119), (125, 129)):                                         # one stair row outside each forecourt door (the hall floor is 1 block above the forecourt)
        for z in range(za, zb + 1):
            if land(X1 + 1, z): cv.set(X1 + 1, PV, z, stair("stone_brick", "W"))
    # roof: gable with the ridge along z; eaves at WH+1
    xs = range(X0 - 1, X1 + 2); yr = WH + 1; k = 0
    lo, hi = X0 - 1, X1 + 1
    while lo <= hi:
        for z in range(Z0 - 1, Z1 + 2):
            if lo == hi: cv.set(lo, yr + k, z, slab("stone_brick"))
            else:
                cv.set(lo, yr + k, z, stair("stone_brick", "E")); cv.set(hi, yr + k, z, stair("stone_brick", "W"))
                for x in range(lo + 1, hi): cv.set(x, yr + k, z, "air") if k == 0 and False else None
        lo += 1; hi -= 1; k += 1
    for x in range(X0, X1 + 1):                                                       # flat ceiling at the wall top (lanterns hang from it; the pitched roof above is the attic)
        for z in range(Z0, Z1 + 1): cv.set(x, WH + 1, z, "dark_oak_planks")
    for y in range(yr, yr + k):                                                       # gable end walls (north / south)
        for x in range(X0 + (y - yr) + 1, X1 - (y - yr)):
            for z in (Z0, Z1): cv.set(x, y, z, "bricks")
    for y in range(WH + 1, yr + k):
        for x in range(X0, X1 + 1):
            for z in range(Z0 + 1, Z1):
                if cv.get(x, y, z) == "void": cv.set(x, y, z, "air")
    # interior: ticket counters, departure board, benches, hanging lanterns
    for z in range(Z0 + 3, Z1 - 2):
        if not (113 <= z <= 131 and 118 <= z <= 126 or False): pass
    for z in range(Z0 + 2, 114): cv.set(X0 + 2, PV + 1, z, "dark_oak_planks"); cv.set(X0 + 2, PV + 2, z, "lantern") if z % 3 == 1 else None
    for z in range(131, Z1 - 1): cv.set(X0 + 2, PV + 1, z, "dark_oak_planks"); cv.set(X0 + 2, PV + 2, z, "lantern") if z % 3 == 1 else None
    for z in range(Z0 + 2, Z1 - 1):
        for y in (PV + 4, PV + 5):
            if (z + y) % 3 and (X1 - 1, y, z) and not (118 <= z <= 126): cv.set(X1 - 1, y, z, rng.choice(["black_concrete", "black_concrete", "lime_concrete", "yellow_concrete", "orange_concrete"]))
    for z in range(Z0 + 3, Z1 - 3, 4):
        for x in (X0 + 4, X0 + 7): cv.set(x, WH, z, 'lantern ["hanging"=true]')
    for z in (111, 133):
        for x in range(X0 + 4, X1 - 2, 2): cv.set(x, PV + 1, z, stair("spruce", "S" if z == 111 else "N"))
    # clock tower over the forecourt face
    TX0, TX1, TZ0, TZ1 = X1 - 3, X1 + 1, zc - 2, zc + 2
    cv.fill(TX0, PV + 1, TZ0, TX1, PV + 28, TZ1, "stone_bricks")
    cv.fill(TX0 + 1, PV + 1, TZ0 + 1, TX1 - 1, PV + 27, TZ1 - 1, "air")
    for y in range(PV + 1, PV + 28):
        for (x, z) in ((TX0, TZ0), (TX1, TZ0), (TX0, TZ1), (TX1, TZ1)): cv.set(x, y, z, "bricks")
    cv.fill(TX0, PV + 1, zc, TX0, PV + 2, zc, "air")                                   # door from the hall into the tower (ladder inside)
    cy = PV + 22
    for (cx, cz, face) in ((TX1, zc, "E"), (TX0, zc, "W"), (zc * 0 + (TX0 + TX1) // 2, TZ0, "N"), ((TX0 + TX1) // 2, TZ1, "S")):
        for d in (-1, 0, 1):
            for e in (-1, 0, 1):
                px, pz = (cx, cz + d) if face in "EW" else (cx + d, cz)
                cv.set(px, cy + e, pz, "white_concrete")
        cv.set(cx, cy, cz, "black_concrete"); cv.set(cx, cy + 1, cz, "black_concrete")
    for k in range(4):
        lo, hi = TX0 - 1 + k, TX1 + 1 - k; zl, zh = TZ0 - 1 + k, TZ1 + 1 - k
        for x in range(lo, hi + 1):
            for z in range(zl, zh + 1):
                if x in (lo, hi) or z in (zl, zh): cv.set(x, PV + 29 + k, z, stair("dark_oak", "E" if x == lo else "W" if x == hi else "S" if z == zl else "N"))
                else: cv.set(x, PV + 29 + k, z, "dark_oak_planks")
    cv.set((TX0 + TX1) // 2, PV + 33, zc, "dark_oak_planks"); cv.fill((TX0 + TX1) // 2, PV + 34, zc, (TX0 + TX1) // 2, PV + 36, zc, "iron_bars"); cv.set((TX0 + TX1) // 2, PV + 37, zc, "sea_lantern")
    # tower stair: a ladder shaft inside so it can be climbed
    for y in range(PV + 1, PV + 27): cv.set((TX0 + TX1) // 2, y, zc - 1, 'ladder ["facing_direction"=3]')

def forecourt(cv, rng):
    """forecourt between the hall and the river quay: paving, planters, a fountain, lamps; the quay promenade runs along the water"""
    X0, X1 = HALL_X1 + 2, HALL_X1 + 9
    for x in range(X0, X1 + 1):
        for z in range(HALL_Z0 - 2, HALL_Z1 + 3):
            if not land(x, z): continue
            cv.fill(x, G - 7, z, x, G - 1, z, "dirt"); cv.set(x, G, z, "smooth_stone" if (x + z) % 4 else "polished_andesite"); cv.fill(x, G + 1, z, x, G + 12, z, "air")
    for z in (HALL_Z0 + 2, HALL_Z1 - 2):
        for x in range(X0 + 1, X1, 3):
            if land(x, z): cv.fill(x, G + 1, z, x, G + 1, z, "stone_bricks"); oak(cv, x, z, rng.randint(3, 4), rng)
    cv.fill(X0 + 3, G, 120, X0 + 6, G + 1, 124, "stone_bricks"); cv.fill(X0 + 4, G + 1, 121, X0 + 5, G + 1, 123, "water"); cv.set(X0 + 4, G + 2, 122, "sea_lantern")
    for z in range(HALL_Z0, HALL_Z1 + 1, 6):
        if land(X1, z): cv.fill(X1, G + 1, z, X1, G + 4, z, "iron_bars"); cv.set(X1, G + 5, z, "sea_lantern")


def prune_orphan_leaves(cv):
    """street trees whose trunk column was voided (road/rail/settlement columns, bollards written over the trunk) leave floating canopies: remove every leaf block that has no log within 3 blocks horizontally / 6 below"""
    removed = 0
    for (i, j), s in cv.t.items():
        x0, z0 = tile_origin(i, j)
        leaf_ids = {k for k, (n, st) in enumerate(s.palette) if n.endswith("_leaves")}
        if not leaf_ids: continue
        for lx in range(P):
            for lz in range(P):
                for ly in range(HT):
                    if s.cells[s.idx(lx, ly, lz)] in leaf_ids:
                        X, Y, Z = x0 + lx, ly - YOFF, z0 + lz
                        if not any(cv.get(X + dx, Y + dy, Z + dz).endswith("_log") for dx in range(-3, 4) for dz in range(-3, 4) for dy in range(-6, 2)):
                            s.cells[s.idx(lx, ly, lz)] = s._id("air"); removed += 1
    print("orphan leaves removed:", removed)

# ------------------------------------------------------------------------------------------------------------------------- the city
EDGES = {(-2, 0): "NSW", (-1, 0): "NS", (0, 0): "NS", (1, 0): "NS", (-2, 1): "NSW", (-1, 1): "NS", (0, 1): "NSE", (1, 1): "NS", (-1, 2): "NSW", (0, 2): "SW"}
PIERS = [(-125, 141, 28), (-131, 152, 30), (-135, 163, 30), (-146, 176, 30)]               # x, z, length (deck z..z+2)
SHIPS = [("steamer", -117, 141 + 1 + 5), ("galleon", -121, 141 - 4), ("galleon", -122, 152 - 4), ("fishing", -124, 152 + 1 + 4), ("fishing", -113, 152 + 1 + 4),
         ("steamer", -128, 163 - 4), ("fishing", -118, 163 + 6), ("fishing", -108, 163 + 6), ("steamer", -138, 176 + 6)]

def build(seed=7):
    cv = Canvas(ALLOWED); info = {}
    for (i, j), zone in sorted(TILES.items()):
        rng = random.Random(seed * 131 + i * 17 + j * 5)
        x0, z0 = tile_origin(i, j)
        if zone in ("core", "midrise", "old_quarter", "lowrise", "park", "park_small", "plaza_market", "civic"):
            a, s_ = zone_tile(cv, i, j, zone, rng, EDGES.get((i, j), "NSEW")); info[(i, j)] = dict(zone=zone, buildings=len(a), skipped=len(s_))
        else:
            ground(cv, x0, z0, x0 + P - 1, z0 + P - 1); street_tile(cv, i, j, rng, EDGES.get((i, j), "NSEW")); info[(i, j)] = dict(zone=zone)
    quay(cv, random.Random(seed))
    rng = random.Random(seed)
    # railyard (-1,0): goods shed, water tower, lawns
    x0, z0 = tile_origin(-1, 0)
    pave(cv, x0 + 3, z0 + 3, x0 + 26, z0 + 26, "grass_block")
    print('yard sheds:', place_warehouses(cv, rng, (x0 + 3, z0 + 3, x0 + 27, z0 + 27), 2))
    for _ in range(10):
        x, z = x0 + rng.randint(4, 25), z0 + rng.randint(4, 25)
        if lot_free(x - 3, z - 3, x + 3, z + 3, 1): oak(cv, x, z, rng.randint(4, 6), rng)
    terminus(cv, rng); head_house(cv, rng); forecourt(cv, rng)
    # docks (0,2): two warehouses, container yard, cranes, lighthouse
    x0, z0 = tile_origin(0, 2)
    print("warehouses:", place_warehouses(cv, rng, (-180, 168, -146, 205), 3))
    containers(cv, x0 + 3, z0 + 13, x0 + 28, z0 + 16, rng)
    for (cz, ) in ((171,), (186,)):                                                         # gantry cranes: the easternmost quay spot at that latitude where the legs stand on land and the jib reaches water
        for cx in range(-125, -170, -1):
            if all(land(xx, zz) and (xx, zz) not in SHORE or (xx, zz) in SHORE for xx in range(cx, cx + 6) for zz in range(cz, cz + 10)) and wet(cx + 12, cz + 4) and all(not wet(xx, zz) for xx in range(cx, cx + 6) for zz in range(cz, cz + 10)):
                gantry_crane(cv, cx, cz, rng); print("crane at", cx, cz); break
    for (lx_, lz_) in ((-143, 168),):
        lighthouse(cv, lx_, lz_, rng); print("lighthouse at", lx_, lz_)
    for (px, pz, ln) in PIERS: pier(cv, px, pz, ln, rng)
    for (kind, sx, sz) in SHIPS:
        w = {"steamer": 3, "galleon": 3, "fishing": 1}[kind]; L = {"steamer": 24, "galleon": 23, "fishing": 9}[kind]
        if hull_ok(sx, sx + L - 1, sz, w, 3): {"steamer": steamer, "galleon": galleon, "fishing": fishing_boat}[kind](cv, sx, sz, rng)
        else: print("ship skipped (too shallow):", kind, sx, sz)
    prune_orphan_leaves(cv)
    return cv, info

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(os.path.join(out, "structures", "cw"), exist_ok=True)
    cv, info = build()
    cmds = []
    for (i, j), s2, x0, z0 in finish(cv, info):
        name = f"harbor_{i}_{j}".replace("-", "m")
        s2.save(os.path.join(out, "structures", "cw", name + ".mcstructure"))
        cmds.append(f"structure load cw:{name} {x0} {Y0} {z0}")
        print(f"{name}: {info.get((i, j), {})} height {s2.sy} palette {len(s2.palette)} support fixes {getattr(s2, 'support_fixes', None)}")
    open(os.path.join(out, "place_cmds.txt"), "w").write("\n".join(cmds) + "\n")
    json.dump({f"{i},{j}": v for (i, j), v in info.items()}, open(os.path.join(out, "harbor_plan.json"), "w"))
    if len(sys.argv) > 2 and sys.argv[2] == "preview":
        sys.path.insert(0, os.path.join(HERE, "pylibs"))
        import harbor_preview; harbor_preview.render(cv, os.path.join(out, "harbor_preview"))
