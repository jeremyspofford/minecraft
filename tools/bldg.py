#!/usr/bin/env python3
"""Building generators that draw into a Struct (see mcstruct.py).  All coordinates are tile-local; G = ground surface y of the tile.
  tower(b, x, z, w, d, F, pal, crown, G)  walkable skyscraper / mid-rise: shell, floor-line bands, stair core (2-wide switchback), furnished floors, roof.
Stairs: `weirdo_direction` = side the stair ASCENDS toward (E0 W1 S2 N3).  Door is on the SOUTH (+z) face."""
import random

DIR = {"E": 0, "W": 1, "S": 2, "N": 3}
ROT = 0                                                                    # building rotation (set by bldg2.RB): stairs are re-aimed accordingly
_CW = {"E": "S", "S": "W", "W": "N", "N": "E"}
def stair(mat, asc, top=False):
    for _ in range(ROT): asc = _CW[asc]
    return f'{mat}_stairs ["weirdo_direction"={DIR[asc]},"upside_down_bit"={"true" if top else "false"}]'
def slab(mat, top=False): return f'{mat}_slab ["minecraft:vertical_half"="{"top" if top else "bottom"}"]'
LANTERN_H = 'lantern ["hanging"=true]'

class B:
    """adapter over a Struct with an origin offset; same fill/put API as the command builders"""
    def __init__(self, st, ox=0, oy=0, oz=0): self.st, self.ox, self.oy, self.oz = st, ox, oy, oz
    def fill(self, x1, y1, z1, x2, y2, z2, b): self.st.fill(x1 + self.ox, y1 + self.oy, z1 + self.oz, x2 + self.ox, y2 + self.oy, z2 + self.oz, b)
    def put(self, x, y, z, b): self.st.set(x + self.ox, y + self.oy, z + self.oz, b)

PALETTES = {   # name: (frame, glass, accent)
    "glass_blue":  ("light_gray_concrete", "light_blue_stained_glass", "gray_concrete"),
    "glass_dark":  ("gray_concrete", "black_stained_glass", "black_concrete"),
    "glass_green": ("white_concrete", "lime_stained_glass", "light_gray_concrete"),
    "sand":        ("sandstone", "glass", "smooth_sandstone"),
    "brick":       ("bricks", "glass_pane", "stone_bricks"),
    "stone":       ("stone_bricks", "glass", "polished_andesite"),
    "white":       ("white_concrete", "glass", "light_gray_concrete"),
    "terracotta":  ("orange_terracotta", "glass_pane", "brown_terracotta"),
}

def tower(b, x, z, w, d, F, pal, crown, G, rng):
    frame, gl, accent = PALETTES[pal]
    y0 = G + 1; top = y0 + 4 * F
    ix0, ix1, iz0, iz1 = x + 1, x + w - 2, z + 1, z + d - 2
    xm = x + w // 2
    # ---- shell: solid frame box, hollow, glass between frame columns, door + canopy, parapet
    b.fill(x, y0, z, x + w - 1, top, z + d - 1, frame); b.fill(ix0, y0, iz0, ix1, top - 1, iz1, "air")
    b.fill(ix0, y0 + 1, z, ix1, top - 1, z, gl); b.fill(ix0, y0 + 1, z + d - 1, ix1, top - 1, z + d - 1, gl)
    b.fill(x, y0 + 1, iz0, x, top - 1, iz1, gl); b.fill(x + w - 1, y0 + 1, iz0, x + w - 1, top - 1, iz1, gl)
    for xi in range(x + 1, x + w - 1, 4):
        b.fill(xi, y0 + 1, z, xi, top - 1, z, accent); b.fill(xi, y0 + 1, z + d - 1, xi, top - 1, z + d - 1, accent)
    for zi in range(z + 1, z + d - 1, 4):
        b.fill(x, y0 + 1, zi, x, top - 1, zi, accent); b.fill(x + w - 1, y0 + 1, zi, x + w - 1, top - 1, zi, accent)
    b.fill(xm - 1, y0, z + d - 1, xm + 1, y0 + 2, z + d - 1, "air")                     # door (street level: y0 is floor level, ground G is the sidewalk)
    b.fill(xm - 2, y0 + 3, z + d, xm + 2, y0 + 3, z + d + 1, slab("quartz"))             # canopy
    b.fill(ix0, G, iz0, ix1, G, iz1, "smooth_quartz")                                     # lobby floor
    for k in range(1, F): b.fill(ix0, y0 + 4 * k, iz0, ix1, y0 + 4 * k, iz1, "smooth_quartz")
    b.fill(ix0, top, iz0, ix1, top, iz1, frame)
    for k in range(1, F):                                                                  # floor-line bands
        yy = y0 + 4 * k
        b.fill(x, yy, z, x + w - 1, yy, z, frame); b.fill(x, yy, z + d - 1, x + w - 1, yy, z + d - 1, frame)
        b.fill(x, yy, z, x, yy, z + d - 1, frame); b.fill(x + w - 1, yy, z, x + w - 1, yy, z + d - 1, frame)
    # ---- stair core: even flights ascend N in columns P, odd flights ascend S in columns Q
    f = [y0] + [y0 + 4 * k + 1 for k in range(1, F + 1)]
    R = [f[k + 1] - f[k] for k in range(F)]
    P, Q = (x + 1, x + 2), (x + 3, x + 4)
    first = iz1; flights = []
    for k in range(F):
        n, fk = R[k], f[k]
        if k % 2 == 0: cols, asc, rows = P, "N", [first - i for i in range(n)]; nxt = rows[-1] - 1
        else:          cols, asc, rows = Q, "S", [first + i for i in range(n)]; nxt = rows[-1] + 1
        flights.append(dict(k=k, n=n, fk=fk, cols=cols, asc=asc, rows=rows, access=nxt)); first = nxt
    assert min(min(fl["rows"]) for fl in flights) >= iz0 and max(max(fl["rows"]) for fl in flights) <= iz1, "core does not fit"
    for fl in flights:
        s = fl["fk"] + fl["n"] - 1
        b.fill(fl["cols"][0], s, min(fl["rows"]), fl["cols"][1], s, max(fl["rows"]), "air")
    for fl in flights:
        for i, row in enumerate(fl["rows"]):
            y = fl["fk"] + i
            b.fill(fl["cols"][0], y, row, fl["cols"][1], y, row, stair("quartz", fl["asc"]))
            if i: b.fill(fl["cols"][0], fl["fk"], row, fl["cols"][1], y - 1, row, "smooth_quartz")
    solid = {}
    for fl in flights:
        for row in fl["rows"]:
            for cx in fl["cols"]: solid.setdefault(fl["fk"], set()).add((cx, row))
    for fl in flights:
        lvl = f[fl["k"] + 1]
        hole = {(cx, r) for cx in fl["cols"] for r in fl["rows"]}; access = {(cx, fl["access"]) for cx in fl["cols"]}
        for (hx, hz) in sorted(hole):
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (hx + dx, hz + dz)
                if n in hole or n in access or n in solid.get(lvl, set()): continue
                if not (ix0 <= n[0] <= ix1 and iz0 <= n[1] <= iz1): continue
                b.put(n[0], lvl, n[1], "iron_bars")
    # ---- rooms (east block)
    ex0, ex1 = x + 5, ix1
    for k in range(F):
        lvl = f[k]; ceil_y = (f[k + 1] - 1) - 1
        for lx in range(ex0 + 1, ex1, 3):
            for lz in range(iz0 + 1, iz1, 4): b.put(lx, ceil_y, lz, LANTERN_H)
        kind = "lobby" if k == 0 else ("office", "cubicle", "lounge")[(k - 1) % 3]
        if kind == "lobby":
            b.fill(xm - 1, lvl, iz0 + 3, xm + 1, lvl, iz1, "red_carpet"); b.fill(xm - 2, lvl, iz0 + 2, xm + 2, lvl, iz0 + 2, "spruce_planks")
            b.put(xm - 2, lvl + 1, iz0 + 2, "lantern"); b.put(xm + 2, lvl + 1, iz0 + 2, "lantern"); b.fill(xm - 2, lvl, iz0, xm + 2, lvl + 1, iz0, "bookshelf")
        elif kind == "office":
            b.fill(ex0, lvl, iz0, ex1, lvl, iz1, "light_gray_carpet")
            for rz in range(iz0 + 1, iz1 - 2, 3):
                for dx in range(ex0 + 1, ex1, 3):
                    b.fill(dx, lvl, rz, dx + 1, lvl, rz, "spruce_planks"); b.put(dx, lvl + 1, rz, "black_concrete"); b.put(dx, lvl, rz + 1, stair("dark_oak", "S"))
        elif kind == "cubicle":
            b.fill(ex0, lvl, iz0, ex1, lvl, iz1, "gray_carpet")
            for rz in range(iz0 + 2, iz1 - 2, 4):
                b.fill(ex0 + 1, lvl, rz, ex1, lvl + 1, rz, "light_gray_wool"); b.fill(ex0 + 1, lvl, rz + 1, ex1, lvl, rz + 1, "spruce_planks")
                for dx in range(ex0 + 1, ex1 + 1, 2): b.put(dx, lvl + 1, rz + 1, "black_concrete"); b.put(dx, lvl, rz + 2, stair("birch", "S"))
        else:
            b.fill(ex0, lvl, iz0, ex1, lvl, iz1, "blue_carpet"); cx, cz = (ex0 + ex1) // 2, (iz0 + iz1) // 2
            b.fill(cx - 1, lvl, cz - 1, cx + 1, lvl, cz + 1, "spruce_planks"); b.put(cx, lvl + 1, cz, "lantern")
            for off in (-2, 2): b.fill(cx - 1, lvl, cz + off, cx + 1, lvl, cz + off, stair("quartz", "S" if off > 0 else "N"))
    # ---- roof: terrace + safety rail, then a crown
    L = f[F]
    for (a1, c1, a2, c2) in ((x, z, x + w - 1, z), (x, z + d - 1, x + w - 1, z + d - 1), (x, z, x, z + d - 1), (x + w - 1, z, x + w - 1, z + d - 1)):
        b.fill(a1, L + 1, c1, a2, L + 1, c2, "iron_bars")
        b.fill(a1, L, c1, a2, L, c2, frame)
    cx, cz = (x + 6 + x + w - 3) // 2, z + d // 2        # crowns live in the east block, clear of the stair core (x+1..x+4) and its roof exit
    if crown == "spire":
        b.fill(cx - 1, L, cz - 1, cx + 1, L + 1, cz + 1, accent); b.fill(cx, L + 2, cz, cx, L + 14, cz, "iron_bars"); b.put(cx, L + 15, cz, "sea_lantern")
    elif crown in ("stepped", "helipad"):
        b.fill(cx - 1, L, cz - 1, cx + 1, L, cz + 1, accent); b.fill(cx - 1, L + 1, cz - 1, cx + 1, L + 1, cz + 1, frame) if crown == "stepped" else None
        b.put(cx, L + 2 if crown == "stepped" else L + 1, cz, "sea_lantern")
    else:                                                                                   # terrace: planters + benches + corner lamps
        for (px, pz) in ((ex0 + 1, iz0 + 1), (ex1 - 1, iz0 + 1), (ex0 + 1, iz1 - 1), (ex1 - 1, iz1 - 1)):
            b.put(px, L, pz, "spruce_planks"); b.put(px, L + 1, pz, "azalea")
        for (qx, qz) in ((x, z), (x + w - 1, z), (x, z + d - 1), (x + w - 1, z + d - 1)): b.put(qx, L + 2, qz, "lantern")
    return top + 20 if crown == "spire" else top + 6


# ======================================================================= houses
HSTYLES = {    # wall, trim (corner posts), roof stairs material, roof slab material, base course
    "timber":     ("oak_planks",          "stripped_oak_log",    "spruce",     "spruce",     "cobblestone"),
    "brick":      ("bricks",              "stone_bricks",        "dark_oak",   "dark_oak",   "stone_bricks"),
    "whitewash":  ("white_concrete",      "dark_oak_log",        "dark_oak",   "dark_oak",   "stone_bricks"),
    "stone":      ("stone_bricks",        "oak_log",             "cobblestone", "cobblestone", "cobblestone"),
    "cottage":    ("birch_planks",        "stripped_birch_log",  "brick",      "brick",      "cobblestone"),
    "terracotta": ("orange_terracotta",   "stripped_acacia_log", "stone_brick", "stone_brick", "stone_bricks"),
    "desert":     ("cut_sandstone",       "chiseled_sandstone",  "sandstone",  "sandstone",  "smooth_sandstone"),
    "jungle":     ("jungle_planks",       "stripped_jungle_log", "bamboo_mosaic", "jungle", "mossy_cobblestone"),
}

def house(b, x, z, w, d, style, G, rng, garden=True):
    """gabled house, ridge along x, door on the south (+z) face.  w>=7, d>=7."""
    wall, trim, rmat, rslab, base = HSTYLES[style]
    y0 = G + 1; xm = x + w // 2
    b.fill(x, G, z, x + w - 1, G, z + d - 1, base)                                        # plinth
    b.fill(x, y0, z, x + w - 1, y0 + 3, z + d - 1, wall); b.fill(x + 1, y0, z + 1, x + w - 2, y0 + 3, z + d - 2, "air")
    b.fill(x + 1, G, z + 1, x + w - 2, G, z + d - 2, "oak_planks")                         # floor
    for (cx, cz) in ((x, z), (x + w - 1, z), (x, z + d - 1), (x + w - 1, z + d - 1)): b.fill(cx, y0, cz, cx, y0 + 3, cz, trim)
    b.fill(xm, y0, z + d - 1, xm, y0 + 1, z + d - 1, "air"); b.put(xm, y0 + 2, z + d - 1, trim)         # doorway + lintel
    for wx in range(x + 2, x + w - 2, 3):                                                  # windows front and back
        if abs(wx - xm) >= 2: b.fill(wx, y0 + 1, z + d - 1, wx, y0 + 2, z + d - 1, "glass_pane")
        b.fill(wx, y0 + 1, z, wx, y0 + 2, z, "glass_pane")
    for wz in range(z + 2, z + d - 2, 3):
        b.fill(x, y0 + 1, wz, x, y0 + 2, wz, "glass_pane"); b.fill(x + w - 1, y0 + 1, wz, x + w - 1, y0 + 2, wz, "glass_pane")
    # roof: stairs rising toward the ridge, overhang 1, gable ends filled with the wall material
    zs, zn, k = z + d, z - 1, 0
    while zs - zn >= 1:
        y = y0 + 4 + k
        if zs - zn == 1 or zs == zn:                                                       # ridge row
            b.fill(x - 1, y, zs, x + w, y, zs, slab(rslab)); break
        b.fill(x - 1, y, zs, x + w, y, zs, stair(rmat, "N")); b.fill(x - 1, y, zn, x + w, y, zn, stair(rmat, "S"))
        b.fill(x, y, zn + 1, x, y, zs - 1, wall); b.fill(x + w - 1, y, zn + 1, x + w - 1, y, zs - 1, wall)
        if zs - zn == 2: b.fill(x - 1, y, zn + 1, x + w, y, zn + 1, slab(rslab)); break
        zs -= 1; zn += 1; k += 1
    b.fill(x + 1, y0 + 4, z + 1, x + w - 2, y0 + 4, z + d - 2, "air")
    ch = x + w - 3; b.fill(ch, y0, z + 1, ch, y0 + 4 + (d // 2) + 2, z + 1, "stone_bricks")      # chimney on the north slope
    # interior: bed (wool), table + lantern, chest, bookshelf, a hanging lantern
    b.fill(x + 1, y0, z + 1, x + 1, y0, z + 2, "white_wool"); b.put(x + 1, y0, z + 3, "red_wool") if d > 8 else None
    b.fill(x + w - 3, y0, z + d - 3, x + w - 2, y0, z + d - 3, "spruce_planks"); b.put(x + w - 3, y0 + 1, z + d - 3, "lantern")
    b.put(x + 1, y0, z + d - 3, "chest"); b.fill(x + w - 2, y0, z + 2, x + w - 2, y0 + 1, z + 2, "bookshelf")
    b.put(xm - 1, y0 + 3, z + d // 2, 'lantern ["hanging"=true]')
    if garden:                                                                             # front path + low fence + a few flowers
        for zz in range(z + d, z + d + 3): b.put(xm, G, zz, "dirt_path")
        for xx in range(x - 1, x + w + 1):
            if xx != xm: b.put(xx, y0, z + d + 2, "oak_fence")
        for fx in (x, x + w - 1): b.put(fx, y0, z + d + 1, rng.choice(["poppy", "dandelion", "azure_bluet", "cornflower"]))
    return y0 + 4 + (d + 2) // 2 + 1
