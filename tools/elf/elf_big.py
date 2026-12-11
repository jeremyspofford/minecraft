#!/usr/bin/env python3
"""Big version (scale K) of the original elf on a bookshelf, with a more detailed face and hidden light blocks.

Shapes are defined in MODEL units (the v3 design, 48 x 72 x 26) and sampled at voxel centres / K.
Front = low z (the elf faces -z). Output: out_big/elf_a.mcstructure + elf_b.mcstructure (split in x, each <= 64 wide),
previews out_big/front.png, iso.png.
"""
import math, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from mcstruct import Struct
import elf_build as old  # reuse PNG writer + colour table

K = 1.6
MX, MY, MZ = 48, 72, 26
SX, SY, SZ = math.ceil(MX * K), math.ceil(MY * K), math.ceil(MZ * K)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out_big")

SKIN, GREEN, WHITE, GOLD, BLACK = "hardened_clay", "green_concrete", "white_concrete", "gold_block", "black_concrete"
RED = "red_concrete"
HAIR, BROW, CHEEK, PINK, FRECK = "brown_terracotta", "black_concrete", "pink_concrete", "pink_terracotta", "brown_terracotta"
LIGHT = "light_block_12"

V = {}


def m(i):  # voxel index -> model coordinate of its centre
    return (i + 0.5) / K


def vr(a, b, n):  # model interval -> voxel index range (clamped)
    return range(max(0, math.floor(a * K) - 1), min(n, math.ceil(b * K) + 1))


def put(x, y, z, b):
    if 0 <= x < SX and 0 <= y < SY and 0 <= z < SZ:
        V[(x, y, z)] = b


def box(x0, y0, z0, x1, y1, z1, b):
    """model box [x0,x1) x [y0,y1) x [z0,z1); b may be a function(mx,my,mz)."""
    for x in vr(x0, x1, SX):
        for y in vr(y0, y1, SY):
            for z in vr(z0, z1, SZ):
                px, py, pz = m(x), m(y), m(z)
                if x0 <= px < x1 and y0 <= py < y1 and z0 <= pz < z1:
                    bb = b(px, py, pz) if callable(b) else b
                    if bb: put(x, y, z, bb)


def ellipsoid(c, r, b):
    cx, cy, cz = c; rx, ry, rz = r
    for x in vr(cx - rx, cx + rx, SX):
        for y in vr(cy - ry, cy + ry, SY):
            for z in vr(cz - rz, cz + rz, SZ):
                px, py, pz = m(x), m(y), m(z)
                if ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 + ((pz - cz) / rz) ** 2 <= 1:
                    bb = b(px, py, pz) if callable(b) else b
                    if bb: put(x, y, z, bb)


def capsule(a, b, r, blk):
    ax, ay, az = a; bx, by, bz = b
    L2 = (bx - ax) ** 2 + (by - ay) ** 2 + (bz - az) ** 2
    for x in vr(min(ax, bx) - r, max(ax, bx) + r, SX):
        for y in vr(min(ay, by) - r, max(ay, by) + r, SY):
            for z in vr(min(az, bz) - r, max(az, bz) + r, SZ):
                px, py, pz = m(x), m(y), m(z)
                t = max(0, min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay) + (pz - az) * (bz - az)) / L2))
                qx, qy, qz = ax + t * (bx - ax), ay + t * (by - ay), az + t * (bz - az)
                if (px - qx) ** 2 + (py - qy) ** 2 + (pz - qz) ** 2 <= r * r:
                    bb = blk(t) if callable(blk) else blk
                    if bb: put(x, y, z, bb)


# ------------------------------------------------------------------ shelf (model units, same as v3)
SH_Z0, SH_Z1, SH_TOP = 7, 18, 17
CX, BZ, SEAT = 24.0, 13.0, 18


def shelf():
    box(1, 0, SH_Z0, 47, SH_TOP + 1, SH_Z1 + 1, "air")
    box(1, SH_TOP, SH_Z0 - 1, 47, SH_TOP + 1, SH_Z1 + 1, "dark_oak_planks")
    box(1, 0, SH_Z0, 47, 1, SH_Z1 + 1, "dark_oak_planks")
    for yy in (6, 11):
        box(1, yy, SH_Z0, 47, yy + 1, SH_Z1 + 1, "spruce_planks")
        box(1, yy, SH_Z0, 47, yy + 1, SH_Z0 + 1, "dark_oak_planks")
    box(1, 1, SH_Z1, 47, SH_TOP, SH_Z1 + 1, "spruce_planks")
    for (a, b) in ((1, 3), (45, 47), (23, 25)):
        box(a, 0, SH_Z0, b, SH_TOP + 1, SH_Z1 + 1, "dark_oak_planks")
    for (xa, xb) in ((3, 23), (25, 45)):
        for (ya, yb) in ((1, 6), (7, 11), (12, 17)):
            box(xa, ya, SH_Z1 - 2, xb, yb, SH_Z1, "bookshelf")
    presents = [(4, 1, 9, 3, "red_concrete", "yellow_wool"), (16, 1, 9, 4, "blue_wool", WHITE), (27, 1, 9, 3, "lime_wool", "red_concrete"),
                (38, 1, 9, 4, "purple_wool", "yellow_wool"), (6, 7, 9, 3, "yellow_wool", "red_concrete"), (35, 7, 9, 3, "red_concrete", WHITE),
                (8, 12, 9, 4, "light_blue_wool", "yellow_wool"), (30, 12, 9, 3, "magenta_wool", WHITE),
                (41, 12, 10, 2, "orange_wool", "lime_wool"), (19, 7, 10, 2, "cyan_wool", "yellow_wool")]
    for (px, py, pz, s, col, rib) in presents:
        cxr, czr = px + s / 2, pz + s / 2
        box(px, py, pz, px + s, py + s, pz + s,
            lambda x, y, z, col=col, rib=rib, cxr=cxr, czr=czr: rib if (abs(x - cxr) < 0.45 or abs(z - czr) < 0.45) else col)
        box(cxr - 0.6, py + s, czr - 0.6, cxr + 0.6, py + s + 0.8, czr + 0.6, rib)   # bow


# ------------------------------------------------------------------ elf
HEAD, HR = (CX, 43.0, BZ), 8.5


def legs():
    for s in (-1, 1):
        lx = CX + s * 4.0
        capsule((lx, SEAT + 2.5, BZ), (lx, SEAT + 2.5, 5.0), 3.0, RED)   # onesie legs
        capsule((lx, SEAT + 2.0, 3.8), (lx, 7.0, 3.8), 2.6, RED)                      # onesie lower legs (v5)
        ellipsoid((lx, 4.5, 3.2), (2.9, 2.3, 3.4), RED)                                # footed onesie feet (v5, no shoes)


def torso():
    def col(x, y, z):
        return RED                                                                      # red onesie, no belt
    for y in vr(SEAT, 33, SY):
        my = m(y)
        if not (SEAT <= my < 33): continue
        k = (my - SEAT) / 14
        rx, rz = 8.0 - 1.5 * k, 5.4 - 0.6 * k
        for x in range(SX):
            for z in range(SZ):
                if ((m(x) - CX) / rx) ** 2 + ((m(z) - BZ) / rz) ** 2 <= 1:
                    put(x, y, z, col(m(x), my, m(z)))
    def front(x, y):
        zs = [z for z in range(SZ) if V.get((x, y, z)) in (RED, GREEN, BLACK, GOLD)]
        return min(zs) if zs else None
    def paint_front(x0, x1, y0, y1, b):
        for x in vr(x0, x1, SX):
            for y in vr(y0, y1, SY):
                if x0 <= m(x) < x1 and y0 <= m(y) < y1:
                    f = front(x, y)
                    if f is not None: put(x, y, f, b); put(x, y, f + 1, b)
    # v5: belt, buckle and buttons removed (plain red onesie)


def arms():
    for s in (-1, 1):
        sh, el, ha = (CX + s * 7.0, 30.5, BZ), (CX + s * 9.5, 25.0, BZ - 2.5), (CX + s * 6.0, SEAT + 5.0, 6.5)
        capsule(sh, el, 2.4, RED)
        capsule(el, ha, 2.3, RED)
        ellipsoid(ha, (2.3, 2.1, 2.3), WHITE)                                      # white mittens (v5)
        ellipsoid((ha[0] - s * 2.0, ha[1] + 1.0, ha[2] - 0.3), (0.9, 1.1, 0.9), WHITE)  # mitten thumb


def face(mx, my):
    for s in (-1, 1):
        ex, ey = CX + s * 3.6, 44.6
        dx, dy = mx - ex, my - ey
        e = (dx / 2.45) ** 2 + (dy / 3.1) ** 2
        if e <= 1:
            ix, iy = ex - s * 0.4, ey - 0.6
            ddx, ddy = mx - ix, my - iy
            if math.hypot(mx - (ix - s * 0.55), my - (iy + 0.85)) < 0.5: return WHITE        # big sparkle
            if math.hypot(mx - (ix + s * 0.5), my - (iy - 0.75)) < 0.3: return WHITE         # small sparkle
            if (ddx / 0.85) ** 2 + (ddy / 1.1) ** 2 <= 1: return BLACK                        # pupil
            if (ddx / 1.25) ** 2 + (ddy / 1.65) ** 2 <= 1: return "orange_terracotta"      # iris (v6: golden brown)
            if (ddx / 1.6) ** 2 + (ddy / 2.1) ** 2 <= 1: return "brown_concrete"              # iris rim (v6: reddish brown)
            return WHITE
        if (dx / 2.8) ** 2 + (dy / 3.45) ** 2 <= 1 and dy > 0.6: return BLACK                # upper lid / lash line
        if abs(dx - s * 2.6) < 0.45 and 2.0 < dy < 3.3: return BLACK                          # outer lash flick
        if abs(dy - (4.3 - 0.15 * dx * dx)) < 0.45 and abs(dx) < 2.7: return BROW             # eyebrows
        if math.hypot(mx - (CX + s * 5.4), my - 41.0) <= 1.7: return CHEEK                    # cheeks
    d = mx - CX
    top, bot = 38.7 + 0.05 * d * d, 36.6 + 0.2 * d * d                                  # v7: smaller smile
    if bot <= my <= top + 0.5 and abs(d) <= 3.3:
        if my >= top - 0.6: return WHITE                                                       # teeth
        if my <= bot + 0.6 and abs(d) < 1.5: return "red_concrete"                              # tongue
        return BLACK
    if bot - 0.55 <= my < bot and abs(d) < 2.8: return PINK                                    # lower lip
    if top + 0.4 < my < top + 1.2 and 2.8 < abs(d) < 3.7: return BROW                          # smile corners
    for (fx, fy) in ((-6.2, 40.0), (-5.0, 39.2), (-7.0, 39.0), (-5.8, 38.4), (6.2, 40.0), (5.0, 39.2), (7.0, 39.0), (5.8, 38.4)):
        if math.hypot(mx - (CX + fx), my - fy) < 0.38: return FRECK
    if 47.6 + 0.9 * abs(math.sin(mx * 1.1)) <= my < 50 and abs(d) < 7: return HAIR            # scalloped fringe
    return None


def head():
    hx, hy, hz = HEAD
    ellipsoid(HEAD, (HR, HR, HR), SKIN)
    shell = 2.3 / K
    for (x, y, z), b in list(V.items()):
        if b != SKIN: continue
        px, py, pz = m(x), m(y), m(z)
        r = math.dist((px, py, pz), HEAD)
        if r < HR - shell or not (30 < py < 53): continue
        if 44 <= py <= 50 and (pz > hz - 2 or abs(px - hx) > 6.6):
            put(x, y, z, HAIR); continue
        if pz < hz:
            f = face(px, py)
            if f: put(x, y, z, f)
    ellipsoid((hx, hy - 1.6, hz - HR - 0.2), (1.4, 1.3, 1.6), SKIN)                          # nose
    for s in (-1, 1):
        ellipsoid((hx + s * 0.6, hy - 2.7, hz - HR - 0.5), (0.35, 0.3, 0.5), FRECK)          # nostrils
    for sd in (-1, 1):                                                                          # regular ears
        ex, ey, ez = hx + sd * (HR - 0.2), hy + 0.3, hz + 0.5
        def ear(px, py, pz, sd=sd, ex=ex, ey=ey, ez=ez):
            if (px - hx) * sd <= HR - 1.5: return None
            inner = abs(py - ey) < 1.5 and (px - hx) * sd > HR + 0.3 and pz < ez
            return PINK if inner else SKIN
        ellipsoid((ex, ey, ez), (1.9, 2.9, 1.9), ear)


def neck():
    capsule((CX, 32, BZ), (CX, 36, BZ), 3.2, SKIN)


def collar():
    """v5: fancy white collar - a ring around the neck with 8 rounded petals that droop onto the shoulders/chest"""
    for x in range(SX):
        for z in range(SZ):
            dx, dz = m(x) - CX, m(z) - BZ
            if math.hypot(dx, dz) < 2.9: continue                       # neck hole
            th = math.atan2(dz, dx)
            p = abs(math.cos(4 * th))                                   # 8 petals
            d = math.hypot(dx / 8.6, dz / 6.6)
            if d > 0.72 + 0.48 * p ** 1.5: continue
            top = 34.8 - 3.6 * d * d
            for y in vr(top - 2.2, top, SY):
                my = m(y)
                if top - 2.2 <= my < top and V.get((x, y, z)) in (None, "air", RED, SKIN):
                    put(x, y, z, WHITE)


def hat():
    hx, hy, hz = HEAD
    for y in vr(48, 50, SY):
        if not 48 <= m(y) < 50: continue
        for x in range(SX):
            for z in range(SZ):
                if math.hypot(m(x) - hx, m(z) - hz) <= HR + 0.9: put(x, y, z, WHITE)          # white brim
    top = 69
    for y in vr(50, top, SY):
        my = m(y)
        if not 50 <= my < top: continue
        h = my - 50; k = h / (top - 50)
        r = (HR + 0.4) * (1 - k) ** 1.15 + 0.6
        ox, oz = hx, hz                                          # straight up (v5)
        for x in range(SX):
            for z in range(SZ):
                if math.hypot(m(x) - ox, m(z) - oz) <= r: put(x, y, z, RED)


def soles():
    for (x, y, z), b in list(V.items()):
        if b == GREEN and m(y) < 3.0 and m(z) < 7.5: put(x, y, z, BLACK)


def lights():
    """hidden light blocks in the air in front of the elf so it is lit at night"""
    for (lx, ly, lz) in ((16, 46, 1.0), (32, 46, 1.0), (24, 36, 1.0), (24, 54, 2.0), (12, 27, 1.0), (36, 27, 1.0),
                         (24, 12, 0.4), (14, 62, 8.0), (34, 62, 8.0), (24, 22, 1.0)):
        x, y, z = int(lx * K), int(ly * K), int(lz * K)
        if (x, y, z) not in V or V[(x, y, z)] == "air": put(x, y, z, LIGHT)


def build():
    shelf(); legs(); torso(); arms(); neck(); head(); collar(); hat()
    for k in [k for k, b in V.items() if b is None]: del V[k]
    soles(); lights()
    os.makedirs(OUT, exist_ok=True)
    half = SX // 2
    for name, xa, xb in (("elf_a", 0, half), ("elf_b", half, SX)):
        s = Struct(xb - xa, SY, SZ); s.fill_all("void")
        for (x, y, z), b in V.items():
            if xa <= x < xb: s.set(x - xa, y, z, b)
        s.save(os.path.join(OUT, name + ".mcstructure"))
    from collections import Counter
    c = Counter(V.values())
    print(f"size {SX}x{SY}x{SZ} split at x={half}; blocks:", sum(n for b, n in c.items() if b != "air"),
          "top y:", max(y for (x, y, z), b in V.items() if b not in ("air", LIGHT)) + 1)
    print(dict(c.most_common()))
    # previews via the old renderer
    old.V.clear(); old.V.update({k: b for k, b in V.items() if b != LIGHT})
    old.SX, old.SY, old.SZ, old.OUT = SX, SY, SZ, OUT
    old.COL.update({"hardened_clay": (152, 94, 67), "brown_terracotta": (77, 51, 35), "blue_concrete": (45, 47, 143)})
    old.render("front.png", "front", 5); old.render("iso.png", "iso", 5)


if __name__ == "__main__":
    build()
