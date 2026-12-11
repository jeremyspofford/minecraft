#!/usr/bin/env python3
"""District planner for hand-carved halls and caverns (Underworld districts, Erebus; later Metro Central growth).
Canvas coordinates are world x,z and g-levels (g(y) = y - 57 in the Underworld).  Every building opens to +z (south), so the layout is a stack of E-W "strips":
    lot row (depth d)  |  3 cells of garden / canopy  |  3-wide street  |  next lot row ...
Lots are placed left to right with 1-2 cell alleys; lots that would touch a reserved rectangle, leave the shape (inside predicate) or cross an avenue are skipped.
"""
import math, random
import harbor_build as H
import bldg
from bldg import stair, slab

def strip_city(cv, rng, G, rect, inside, th, reserved=(), avenue=None, zstart=None):
    """G = canvas level of the floor block.  rect = (x1, z1, x2, z2) floor area.  inside(x, z) -> bool for lot corners.  avenue(x, z) -> bool (cells that must stay clear).
    th: houses [styles], towers [palettes], tower_p, hd (depths), hw (widths), td, tw, fn(cx, cz) -> floors, crowns, garden, street, line, lamp(x, z, G)"""
    x1, z1, x2, z2 = rect; H.G = G; placed = {"house": 0, "tower": 0}
    def blocked(x, z): return any(a <= x <= c and b <= z <= e for (a, b, c, e) in reserved) or (avenue is not None and avenue(x, z))
    def ok(x, z): return inside(x, z) and not blocked(x, z)
    z = z1 + 3 if zstart is None else zstart
    while True:
        tower_row = rng.random() < th["tower_p"]
        d = rng.choice(th["td"] if tower_row else th["hd"]); front = 3
        sz = z + d + front
        if z + d + 2 > z2 - 2: break
        x = x1 + 1
        while x < x2:
            w = rng.choice(th["tw"] if tower_row else th["hw"])
            if x + w > x2: break
            pts = [(x, z), (x + w - 1, z), (x, z + d + 1), (x + w - 1, z + d + 1), (x + w // 2, z + d + 1), (x + w // 2, z + d // 2)]
            if all(ok(px, pz) for (px, pz) in pts):
                b = H.B(cv, 0, 0, 0)
                if tower_row:
                    F = max(1, th["fn"](x + w // 2, z + d // 2))
                    bldg.tower(b, x, z, w, d, F, rng.choice(th["towers"]), rng.choice(th["crowns"]), G, rng); placed["tower"] += 1
                else:
                    bldg.house(b, x, z, w, d, rng.choice(th["houses"]), G, rng, garden=th.get("garden", True)); placed["house"] += 1
                x += w + rng.choice((1, 2))
            else:
                x += 2
        for xx in range(x1, x2 + 1):                                               # the street in front of the row
            for dz in range(3):
                zz = sz + dz
                if inside(xx, zz) and not blocked(xx, zz): cv.set(xx, G, zz, th["line"] if (dz == 1 and xx % 3 == 0) else th["street"])
        for xx in range(x1 + 4, x2, 7):
            if inside(xx, sz) and not blocked(xx, sz) and not blocked(xx, sz + 2): th["lamp"](cv, xx, sz + 2, G)
        z = sz + 3 + 1
    return placed

def basin(cv, x1, z1, x2, z2, G, rim, liquid="water", wall=None, bottom=None):
    """a rectangular pool one block deep, flush with the floor: rim ring at floor level (optionally a 1-high wall on top of it), liquid sources at floor level over a solid bottom"""
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if x in (x1, x2) or z in (z1, z2):
                cv.set(x, G, z, rim)
                if wall: cv.set(x, G + 1, z, wall)
            else:
                cv.set(x, G, z, liquid); cv.set(x, G - 1, z, bottom or ("polished_basalt" if liquid == "lava" else "smooth_stone"))

def vent_waterfall(cv, x, z, y_top, G):
    """ONE water source in the last air cell under the ceiling, walled on four sides so it only falls straight down"""
    cv.set(x, y_top, z, "water")
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)): cv.set(x + dx, y_top, z + dz, "stone_bricks")

def stall(cv, x, z, G, col, counter="quartz_slab"):
    """3x3 market stall (non-flammable: quartz + stained glass)"""
    for dx in (-1, 1):
        for dz in (-1, 1): cv.fill(x + dx, G + 1, z + dz, x + dx, G + 3, z + dz, "quartz_pillar")
    cv.fill(x - 1, G + 4, z - 1, x + 1, G + 4, z + 1, f"{col}_stained_glass")
    cv.fill(x - 1, G + 1, z, x + 1, G + 1, z, counter)
    cv.set(x, G + 2, z, "lantern")


def pack_city(cv, rng, G, rect, inside, th, reserved=(), avenue=None, center=None, nmax=200):
    """dense greedy packing (for round caverns): candidate lots sorted from `center` outwards (towers where the sort says 'near'), 1-cell alleys, doors face +z with `front` free cells"""
    x1, z1, x2, z2 = rect; H.G = G; occ = set(); placed = {"house": 0, "tower": 0}; front = th.get("front", 2)
    def blocked(x, z): return any(a <= x <= c and b <= z <= e for (a, b, c, e) in reserved) or (avenue is not None and avenue(x, z))
    def ok(x, z): return inside(x, z) and not blocked(x, z)
    cands = []
    for x in range(x1, x2):
        for z in range(z1, z2):
            cands.append((math.hypot(x - center[0], z - center[1]) + rng.random() * 4 if center else rng.random(), x, z))
    cands.sort()
    for (_, x, z) in cands:
        if sum(placed.values()) >= nmax: break
        tower = rng.random() < th["tower_p"] * (1.4 if center and math.hypot(x - center[0], z - center[1]) < 30 else 0.8)
        w = rng.choice(th["tw"] if tower else th["hw"]); d = rng.choice(th["td"] if tower else th["hd"])
        foot = [(fx, fz) for fx in range(x - 1, x + w + 1) for fz in range(z - 1, z + d + front)]
        if any(c in occ for c in foot): continue
        pts = [(x, z), (x + w - 1, z), (x, z + d + front - 1), (x + w - 1, z + d + front - 1), (x + w // 2, z + d + 1), (x + w // 2, z + d // 2)]
        if not all(ok(px, pz) for (px, pz) in pts): continue
        b = H.B(cv, 0, 0, 0)
        if tower:
            bldg.tower(b, x, z, w, d, max(1, th["fn"](x + w // 2, z + d // 2)), rng.choice(th["towers"]), rng.choice(th["crowns"]), G, rng); placed["tower"] += 1
        else:
            bldg.house(b, x, z, w, d, rng.choice(th["houses"]), G, rng, garden=th.get("garden", True)); placed["house"] += 1
        occ.update(foot)
    return placed
