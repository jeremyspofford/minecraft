#!/usr/bin/env python3
"""Village / town buildings.  Every generator draws in a building frame (x east, z south, door on the +z face) through an adapter `RB` that rotates the whole
building by 0/90/180/270 degrees (also re-aiming stairs), so a building can face any street.   rot k: the door faces S, W, N, E for k = 0, 1, 2, 3."""
import bldg
from bldg import stair, slab, HSTYLES

class RB:
    def __init__(self, st, ox, oz, w, d, rot=0, oy=0):
        self.st, self.ox, self.oz, self.oy, self.w, self.d, self.rot = st, ox, oz, oy, w, d, rot % 4
    def _t(self, x, z):
        w, d = self.w, self.d
        return [(x, z), (d - 1 - z, x), (w - 1 - x, d - 1 - z), (z, w - 1 - x)][self.rot]
    def footprint(self):                                     # (width, depth) of the rotated frame
        return (self.w, self.d) if self.rot % 2 == 0 else (self.d, self.w)
    def put(self, x, y, z, b):
        tx, tz = self._t(x, z); self.st.set(tx + self.ox, y + self.oy, tz + self.oz, b)
    def fill(self, x1, y1, z1, x2, y2, z2, b):
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for z in range(min(z1, z2), max(z1, z2) + 1):
                tx, tz = self._t(x, z)
                self.st.fill(tx + self.ox, min(y1, y2) + self.oy, tz + self.oz, tx + self.ox, max(y1, y2) + self.oy, tz + self.oz, b)
    def __enter__(self): bldg.ROT = self.rot; return self
    def __exit__(self, *a): bldg.ROT = 0

def gable(b, x, z, w, d, yb, rmat, rslab, wall):
    """gable roof, ridge along x, eaves at yb, overhang 1; returns ridge height above yb"""
    zs, zn, k = z + d, z - 1, 0
    while True:
        y = yb + k
        if zs - zn <= 1: b.fill(x - 1, y, zs, x + w, y, zs, slab(rslab)); break
        b.fill(x - 1, y, zs, x + w, y, zs, stair(rmat, "N")); b.fill(x - 1, y, zn, x + w, y, zn, stair(rmat, "S"))
        b.fill(x, y, zn + 1, x, y, zs - 1, wall); b.fill(x + w - 1, y, zn + 1, x + w - 1, y, zs - 1, wall)
        if zs - zn == 2: b.fill(x - 1, y, zn + 1, x + w, y, zn + 1, slab(rslab)); break
        zs -= 1; zn += 1; k += 1
    b.fill(x + 1, yb, z + 1, x + w - 2, yb, z + d - 2, "air")
    return k + 1

def house_tall(b, x, z, w, d, style, G, rng, floors=2, garden=True, awning=None):
    """2-3 storey house.  Ground floor at G, upper floors at G+4k; internal stairs along the west wall (ascending north from the door side)."""
    wall, trim, rmat, rslab, base = HSTYLES[style]
    y0 = G + 1; xm = x + w // 2; top = y0 + 4 * floors - 2
    b.fill(x, G, z, x + w - 1, G, z + d - 1, base)
    b.fill(x, y0, z, x + w - 1, top, z + d - 1, wall); b.fill(x + 1, y0, z + 1, x + w - 2, top, z + d - 2, "air")
    b.fill(x + 1, G, z + 1, x + w - 2, G, z + d - 2, "oak_planks")
    for k in range(1, floors):                                         # intermediate floors: plank row at y0+4k-1
        b.fill(x + 1, y0 + 4 * k - 1, z + 1, x + w - 2, y0 + 4 * k - 1, z + d - 2, "oak_planks")
    for k in range(1, floors):                                         # one 4-step flight per floor; odd flights in column x+1 (ascending N), even in x+2 (ascending S)
        yy = y0 + 4 * k - 1; base = y0 + 4 * (k - 1); odd = (k % 2 == 1); col = x + 1 if odd else x + 2
        for s in range(4):
            sz = z + d - 3 - s if odd else z + d - 6 + s; sy = base + s
            b.put(col, sy, sz, stair("oak", "N" if odd else "S"))
            if s: b.fill(col, base, sz, col, sy - 1, sz, "oak_planks")
            if s < 3: b.put(col, yy, sz, "air")
    for (cx, cz) in ((x, z), (x + w - 1, z), (x, z + d - 1), (x + w - 1, z + d - 1)): b.fill(cx, y0, cz, cx, top, cz, trim)
    for k in range(1, floors):                                         # band course between storeys
        yy = y0 + 4 * k - 1
        b.fill(x, yy, z, x + w - 1, yy, z, trim); b.fill(x, yy, z + d - 1, x + w - 1, yy, z + d - 1, trim)
        b.fill(x, yy, z, x, yy, z + d - 1, trim); b.fill(x + w - 1, yy, z, x + w - 1, yy, z + d - 1, trim)
    b.fill(xm, y0, z + d - 1, xm, y0 + 1, z + d - 1, "air"); b.put(xm, y0 + 2, z + d - 1, trim)
    for k in range(floors):                                            # windows on every storey
        wy = y0 + 4 * k + 1
        for wx in range(x + 2, x + w - 2, 3):
            if k > 0 or abs(wx - xm) >= 2: b.fill(wx, wy, z + d - 1, wx, wy + 1, z + d - 1, "glass_pane")
            b.fill(wx, wy, z, wx, wy + 1, z, "glass_pane")
        for wz in range(z + 2, z + d - 2, 3):
            b.fill(x, wy, wz, x, wy + 1, wz, "glass_pane"); b.fill(x + w - 1, wy, wz, x + w - 1, wy + 1, wz, "glass_pane")
    rh = gable(b, x, z, w, d, top + 1, rmat, rslab, wall)
    ch = x + w - 3; b.fill(ch, y0, z + 1, ch, top + 1 + (d // 2) + 2, z + 1, "stone_bricks")
    # furniture
    b.fill(x + w - 3, y0, z + 2, x + w - 2, y0, z + 2, "spruce_planks"); b.put(x + w - 3, y0 + 1, z + 2, "lantern"); b.put(x + w - 2, y0, z + d - 3, "chest")
    b.fill(x + w - 2, y0, z + 4, x + w - 2, y0 + 1, z + 4, "bookshelf")
    for k in range(1, floors):
        yy = y0 + 4 * k
        b.fill(x + w - 3, yy, z + 1, x + w - 2, yy, z + 2, "white_wool"); b.put(x + w - 2, yy, z + 3, "red_wool"); b.put(x + w - 2, yy, z + d - 3, "chest")
    for k in range(floors): b.put(xm - 1, y0 + 4 * k + 2, z + d // 2, 'lantern ["hanging"=true]')
    if awning:                                                         # shop awning over the door side
        for xx in range(x, x + w): b.put(xx, y0 + 3, z + d, f"{awning}_wool"); b.put(xx, y0 + 3, z + d + 1, f"{awning}_wool") if False else None
        for xx in range(x, x + w): b.put(xx, y0 + 2, z + d, slab(rslab, top=True)) if False else None
    if garden:
        for zz in range(z + d, z + d + 3): b.put(xm, G, zz, "dirt_path")
        for xx in range(x - 1, x + w + 1):
            if xx != xm: b.put(xx, y0, z + d + 2, "oak_fence")
        for fx in (x, x + w - 1): b.put(fx, y0, z + d + 1, rng.choice(["poppy", "dandelion", "azure_bluet", "cornflower"]))
    return top + 1 + rh

def barn(b, x, z, w, d, G, rng):
    """w x d barn (w ~ 9, d ~ 13); double doors on the south face"""
    y0 = G + 1; xm = x + w // 2; H = 5
    b.fill(x, G, z, x + w - 1, G, z + d - 1, "cobblestone")
    b.fill(x, y0, z, x + w - 1, y0 + H - 1, z + d - 1, "dark_oak_planks"); b.fill(x + 1, y0, z + 1, x + w - 2, y0 + H - 1, z + d - 2, "air")
    b.fill(x + 1, G, z + 1, x + w - 2, G, z + d - 2, "dirt")
    for zz in range(z, z + d, 4):                                       # frame posts
        for xx in (x, x + w - 1): b.fill(xx, y0, zz, xx, y0 + H - 1, zz, "dark_oak_log")
    b.fill(x + w // 2 - 1, y0, z + d - 1, x + w // 2 + 1, y0 + 2, z + d - 1, "air")                    # double door opening
    b.fill(x + w // 2 - 2, y0, z + d - 1, x + w // 2 - 2, y0 + 3, z + d - 1, "dark_oak_log"); b.fill(x + w // 2 + 2, y0, z + d - 1, x + w // 2 + 2, y0 + 3, z + d - 1, "dark_oak_log")
    b.fill(x + w // 2 - 1, y0 + 3, z + d - 1, x + w // 2 + 1, y0 + 3, z + d - 1, "dark_oak_log")
    for zz in range(z + 2, z + d - 2, 4):
        b.fill(x, y0 + 2, zz, x, y0 + 2, zz + 1, "glass_pane"); b.fill(x + w - 1, y0 + 2, zz, x + w - 1, y0 + 2, zz + 1, "glass_pane")
    rh = gable(b, x, z, w, d, y0 + H, "dark_oak", "dark_oak", "dark_oak_planks")
    for zz in range(z + 2, z + d - 3, 2):                               # hay bales, stalls, a loft
        b.put(x + 1, y0, zz, "hay_block"); b.put(x + 1, y0 + 1, zz, "hay_block") if zz % 4 == 0 else None
    for zz in range(z + 2, z + d - 3, 3): b.fill(x + w - 3, y0, zz, x + w - 2, y0, zz, "oak_fence")
    b.fill(x + 1, y0 + 3, z + 1, x + w - 2, y0 + 3, z + 4, "spruce_planks"); b.put(x + w // 2, y0 + 4, z + 2, "lantern")
    for zz in range(z + 5, z + d - 2, 4): b.put(xm, y0 + 3, zz, 'lantern ["hanging"=true]')
    for xx in range(x - 1, x + w + 1):
        if abs(xx - xm) > 2: b.put(xx, y0, z + d + 2, "oak_fence")
    for zz in range(z + d, z + d + 3): b.fill(xm - 1, G, zz, xm + 1, G, zz, "dirt_path")
    return y0 + H + rh

def well(b, x, z, G):
    y0 = G + 1
    b.fill(x, G, z, x + 2, G, z + 2, "cobblestone"); b.fill(x, y0, z, x + 2, y0, z + 2, "stone_bricks"); b.put(x + 1, y0, z + 1, "water"); b.put(x + 1, G, z + 1, "water")
    for (px, pz) in ((x, z), (x + 2, z), (x, z + 2), (x + 2, z + 2)): b.fill(px, y0 + 1, pz, px, y0 + 3, pz, "oak_fence")
    b.fill(x, y0 + 4, z, x + 2, y0 + 4, z + 2, slab("oak")); b.fill(x + 1, y0 + 4, z + 1, x + 1, y0 + 4, z + 1, "oak_planks")
    b.put(x + 1, y0 + 3, z + 1, 'lantern ["hanging"=true]')

def stall(b, x, z, G, color):
    y0 = G + 1
    for (px, pz) in ((x, z), (x + 3, z), (x, z + 2), (x + 3, z + 2)): b.fill(px, y0, pz, px, y0 + 2, pz, "oak_fence")
    for xx in range(x, x + 4):
        for zz in range(z, z + 3): b.put(xx, y0 + 3, zz, f"{color}_wool" if (xx + zz) % 2 else "white_wool")
    b.fill(x + 1, y0, z, x + 2, y0, z, "spruce_planks"); b.put(x + 1, y0 + 1, z, "barrel"); b.put(x + 2, y0 + 1, z, "hay_block"); b.put(x + 1, y0 + 2, z + 1, 'lantern ["hanging"=true]') if False else None

def church(b, x, z, w, d, G, rng):
    """stone church: nave w x d (w odd ~ 9, d ~ 17), bell tower over the entrance (south), red carpet aisle, pews"""
    y0 = G + 1; xm = x + w // 2; H = 8; tw = 5; tx = xm - tw // 2; tz = z + d - 1
    b.fill(x, G, z, x + w - 1, G, z + d - 2, "stone_bricks")
    b.fill(x, y0, z, x + w - 1, y0 + H - 1, z + d - 2, "stone_bricks"); b.fill(x + 1, y0, z + 1, x + w - 2, y0 + H - 1, z + d - 3, "air")
    b.fill(x + 1, G, z + 1, x + w - 2, G, z + d - 3, "polished_andesite")
    for zz in range(z, z + d - 1, 4):
        for xx in (x, x + w - 1): b.fill(xx, y0, zz, xx, y0 + H - 1, zz, "stone_brick_wall") if False else b.fill(xx, y0, zz, xx, y0 + H - 1, zz, "polished_andesite")
    for zz in range(z + 2, z + d - 3, 4):
        for xx in (x, x + w - 1): b.fill(xx, y0 + 1, zz, xx, y0 + 5, zz + 1, "light_blue_stained_glass")
    rh = gable(b, x, z, w, d - 1, y0 + H, "stone_brick", "stone_brick", "stone_bricks")
    # tower on the south face: tw x tw, rises well above the roof
    th = H + 9
    b.fill(tx, G, tz, tx + tw - 1, G, tz + tw - 1, "stone_bricks")
    b.fill(tx, y0, tz, tx + tw - 1, y0 + th, tz + tw - 1, "stone_bricks"); b.fill(tx + 1, y0, tz + 1, tx + tw - 2, y0 + th - 1, tz + tw - 2, "air")
    b.fill(tx + 1, G, tz + 1, tx + tw - 2, G, tz + tw - 2, "polished_andesite")
    b.fill(xm, y0, tz + tw - 1, xm, y0 + 2, tz + tw - 1, "air"); b.put(xm, y0 + 3, tz + tw - 1, "stone_bricks")            # entrance
    b.fill(xm, y0, tz, xm, y0 + 3, tz, "air")                                                                          # tower -> nave opening
    b.fill(xm, y0, z + d - 2, xm, y0 + 3, z + d - 2, "air")                                                            # ... through the nave's south wall
    for k in range(3): b.put(xm, y0 + 4 + k, tz + tw - 1, "light_blue_stained_glass") if False else None
    for yy in (y0 + th - 4, y0 + th - 3):                                                                              # belfry openings
        for (ax, az) in ((xm, tz), (xm, tz + tw - 1), (tx, tz + 2), (tx + tw - 1, tz + 2)): b.put(ax, yy, az, "air")
    b.put(xm, y0 + th - 3, tz + 2, "bell") if False else b.put(xm, y0 + th - 4, tz + 2, "iron_bars")
    for k in range(4):                                                                                                 # spire
        lo, hi = tx - 0 + k, tx + tw - 1 - k
        for xx in range(lo, hi + 1):
            for zz in range(tz + k, tz + tw - k):
                edge = xx in (lo, hi) or zz in (tz + k, tz + tw - 1 - k)
                if edge: b.put(xx, y0 + th + 1 + k, zz, stair("dark_oak", "S" if zz == tz + k else "N" if zz == tz + tw - 1 - k else "E" if xx == lo else "W"))
                else: b.put(xx, y0 + th + 1 + k, zz, "dark_oak_planks")
    b.fill(xm, y0 + th + 5, tz + 2, xm, y0 + th + 8, tz + 2, "iron_bars")
    # interior: carpet, pews (stairs facing the altar to the north), altar, candles
    b.fill(xm, y0 - 1 + 1, z + 2, xm, y0, tz - 1, "red_carpet") if False else b.fill(xm, y0, z + 2, xm, y0, tz - 1, "red_carpet")
    for zz in range(z + 5, tz - 1, 2):
        for xx in list(range(x + 2, xm - 1)) + list(range(xm + 2, x + w - 2)): b.put(xx, y0, zz, stair("spruce", "N"))
    b.fill(xm - 1, y0, z + 1, xm + 1, y0, z + 1, "quartz_block"); b.put(xm, y0 + 1, z + 1, "lantern"); b.fill(xm - 1, y0 + 1, z + 1, xm - 1, y0 + 1, z + 1, "candle") if False else None
    for zz in range(z + 3, tz - 1, 4):
        b.put(x + 1, y0 + 4, zz, 'lantern ["hanging"=true]'); b.put(x + w - 2, y0 + 4, zz, 'lantern ["hanging"=true]')
    for zz in range(tz + tw, tz + tw + 3): b.put(xm, G, zz, "dirt_path")
    return y0 + th + 9

def windmill(b, x, z, G, rng):
    """stone tower 5x5 -> 3x3 with a wooden cap and four sails on the south face"""
    y0 = G + 1; cx, cz = x + 2, z + 2
    for k, (r, hh) in enumerate(((2, 4), (2, 4), (1, 4))):
        yb = y0 + sum(hh2 for _, hh2 in ((2, 4), (2, 4), (1, 4))[:k])
        b.fill(cx - r, yb, cz - r, cx + r, yb + hh - 1, cz + r, "white_concrete" if k < 2 else "stone_bricks")
        b.fill(cx - r + 1, yb, cz - r + 1, cx + r - 1, yb + hh - 1, cz + r - 1, "air")
    b.fill(x, G, z, x + 4, G, z + 4, "cobblestone"); b.fill(cx - 1, G, cz - 1, cx + 1, G, cz + 1, "oak_planks")
    b.fill(cx, y0, cz + 2, cx, y0 + 1, cz + 2, "air")
    cap = y0 + 12
    for k in range(3): b.fill(cx - 2 + k, cap + k, cz - 2 + k, cx + 2 - k, cap + k, cz + 2 - k, "dark_oak_planks")
    hub = (cx, y0 + 9, cz + 3)
    b.put(*hub, "stripped_oak_log")
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):                                                                   # sails
        for s in range(1, 7):
            b.put(hub[0] + dx * s, hub[1] + dy * s, hub[2], "oak_fence" if s < 3 else "white_wool" if s % 2 else "oak_planks")
    for yy in (y0 + 3, y0 + 7): b.put(cx, yy, cz + 2, "glass_pane")
    for (qx, qz) in ((cx - 1, cz - 1), (cx + 1, cz - 1)): b.put(qx, y0, qz, "hay_block"); b.put(qx, y0 + 1, qz, "barrel") if False else None
    for zz in range(cz + 3, cz + 6): b.put(cx, G, zz, "dirt_path")
    return y0 + 15

def field(st, x, z, w, d, G, crop, rng, rot=0):
    """w x d farm field: rows of crops on farmland with a water channel through the middle, fenced"""
    for xx in range(x, x + w):
        for zz in range(z, z + d):
            edge = xx in (x, x + w - 1) or zz in (z, z + d - 1)
            if edge: st.set(xx, G + 1, zz, "oak_fence") if (xx + zz) % 2 == 0 or True else None; st.set(xx, G, zz, "grass_block"); continue
            if (xx - x) % 4 == 2: st.set(xx, G, zz, "water"); st.set(xx, G + 1, zz, "air"); continue
            st.set(xx, G, zz, 'farmland ["moisturized_amount"=7]')
            st.set(xx, G + 1, zz, f'{crop} ["growth"={rng.choice([5, 6, 7, 7])}]')
    st.set(x + w // 2, G + 1, z, "air")                                                                                # gate gap


def station_house(b, x, z, w, d, G, rng):
    """small railway station building: stone-brick hall (door + glass front on the +z face, towards the platform), gable roof, canopy over the entrance, counter and benches"""
    y0 = G + 1; xm = x + w // 2; H = 4
    b.fill(x, G, z, x + w - 1, G, z + d - 1, "stone_bricks")
    b.fill(x, y0, z, x + w - 1, y0 + H - 1, z + d - 1, "stone_bricks"); b.fill(x + 1, y0, z + 1, x + w - 2, y0 + H - 1, z + d - 2, "air")
    b.fill(x + 1, G, z + 1, x + w - 2, G, z + d - 2, "polished_andesite")
    for xx in range(x + 1, x + w - 1):                                       # glass front between piers, 2 high
        if (xx - x) % 3 != 0 and abs(xx - xm) > 1: b.fill(xx, y0 + 1, z + d - 1, xx, y0 + 2, z + d - 1, "glass_pane")
    b.fill(xm - 1, y0, z + d - 1, xm + 1, y0 + 2, z + d - 1, "air"); b.fill(xm - 1, y0 + 3, z + d - 1, xm + 1, y0 + 3, z + d - 1, "dark_oak_planks")      # wide doorway
    for zz in range(z + 2, z + d - 2, 2): b.put(x, y0 + 1, zz, "glass_pane"); b.put(x + w - 1, y0 + 1, zz, "glass_pane")
    gable(b, x, z, w, d, y0 + H, "dark_oak", "dark_oak", "stone_bricks")
    for xx in range(x - 1, x + w + 1): b.put(xx, y0 + 3, z + d, slab("dark_oak")); b.put(xx, y0 + 3, z + d + 1, slab("dark_oak"))          # entrance canopy
    for xx in (x - 1, x + w): b.fill(xx, y0, z + d + 1, xx, y0 + 2, z + d + 1, "oak_fence")
    b.fill(x + 2, y0, z + 1, x + w - 3, y0, z + 1, "spruce_planks"); b.fill(x + 2, y0 + 1, z + 1, x + w - 3, y0 + 1, z + 1, "spruce_slab") if False else None
    for xx in range(x + 3, x + w - 3, 3): b.put(xx, y0 + 1, z + 1, "lantern")
    b.fill(x + 3, y0 + 3, z + 1, x + w - 4, y0 + 3, z + 1, "black_concrete")                 # departure board
    for zz in (z + 3, z + 5) if d >= 7 else (z + 3,):
        for xx in (x + 2, x + 3, x + w - 4, x + w - 3): b.put(xx, y0, zz, stair("spruce", "N"))
    b.fill(xm, y0, z + 2, xm, y0, z + d - 1, "red_carpet")
    for xx in (x + 1, x + w - 2): b.put(xx, y0, z + 1, "flowering_azalea")
    for zz in range(z + d + 2, z + d + 5): b.put(xm, G, zz, "dirt_path")
    return y0 + H + 4
