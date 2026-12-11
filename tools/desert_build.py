#!/usr/bin/env python3
"""Sunscar Island - the desert island (SE ocean) with Sandport (quay + town), the Avenue of Sphinxes, the Great Sphinx, four pyramids (Great 63, Sun 45, Moon 33, Step 41), three satellite pyramids and an oasis.
usage: desert_build.py <outdir> [preview]    -> <outdir>/structures/cw/sun_<i>_<j>.mcstructure, place_cmds.txt, chests.txt, secrets_data.js lines
All pyramid interiors are verified offline with scene.Walk (entrance -> every chamber) before saving."""
import math, os, random, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import scene as S, isle, bldg
from bldg import stair, slab

G = 63
X1, Z1, X2, Z2 = 298, 360, 562, 574
CX, CZ = 424, 470
QX = 316                                   # west coast promenade (scenic, straight shore)
NQ = 397                                   # first land row of the north quay (the ship berth: water z <= 396, E-W, centre (330, 386))
BERTH = (330, 386)
# structures: name -> (cx, cz, base)
PYR = {"great": (426, 468, 63), "sun": (480, 424, 45), "moon": (484, 514, 33), "step": (424, 410, 41)}
SAT = [(476, 452, 17), (476, 468, 17), (476, 484, 17)]
SPHINX = (356, 388, 468)                   # x from, x to, z centre

def dredge(sc, x1, z1, x2, z2, y_bottom=48, y_top=62, air_to=80):
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            sc.fill(x, y_bottom, z, x, y_top, z, "water")
            if air_to: sc.fill(x, y_top + 1, z, x, air_to, z, "air")                     # old dunes / beach above the sea go too

def terrain(seed=11):
    isl = isle.Island(X1, Z1, X2, Z2, CX, CZ, 134, 112, seed, wob=0.6, base=0.9, p=3.0)
    isl.force_water(X1, Z1, QX - 1, Z2)                                              # straight west coast
    isl.force_water(296, Z1, 394, NQ - 1)                                            # north quay: berth water
    isl.force_land(322, NQ, 394, NQ + 22); isl.pad(322, NQ, 394, NQ + 22, G, 5)
    isl.force_land(QX, 396, QX + 38, 536)                                            # Sandport strip
    for name, (cx, cz, b) in PYR.items(): isl.force_land(cx - b // 2 - 2, cz - b // 2 - 2, cx + b // 2 + 2, cz + b // 2 + 2)
    isl.force_land(SPHINX[0] - 4, SPHINX[2] - 11, SPHINX[1] + 4, SPHINX[2] + 11)
    for (cx, cz, b) in SAT: isl.force_land(cx - b // 2 - 5, cz - b // 2 - 5, cx + b // 2 + 5, cz + b // 2 + 5)
    cx_, cz_, _ = PYR['step']; isl.force_land(cx_ - 8, cz_ - 46, cx_ + 8, cz_ - 18); isl.pad(cx_ - 9, cz_ - 46, cx_ + 9, cz_ - 18, G, 6)
    isl.force_land(380, 510, 410, 540)                                               # oasis
    isl.pad(QX, 396, QX + 38, 536, G, 6)
    for name, (cx, cz, b) in PYR.items(): isl.pad(cx - b // 2 - 4, cz - b // 2 - 4, cx + b // 2 + 4, cz + b // 2 + 4, G, 12)
    isl.pad(SPHINX[0] - 5, SPHINX[2] - 12, SPHINX[1] + 5, SPHINX[2] + 12, G, 8)
    for (cx, cz, b) in SAT: isl.pad(cx - b // 2 - 4, cz - b // 2 - 4, cx + b // 2 + 4, cz + b // 2 + 4, G, 8)
    isl.pad(378, 508, 412, 542, G - 1, 8)
    isl.pad(QX, 464, 356, 472, G, 4)                                                 # the avenue
    isl.finish(amp=7.0, dune_wave=34)
    return isl


# ------------------------------------------------------------------------------------------------------------ decoration helpers
LEAF = 'jungle_leaves ["persistent_bit"=true]'
def palm(sc, x, z, h, rng, y=G):
    """curved palm: trunk leans one block every few levels, crown of fronds"""
    dx, dz = rng.choice(((1, 0), (-1, 0), (0, 1), (0, -1))); cx, cz = x, z
    for k in range(1, h + 1):
        if k in (h // 3, 2 * h // 3): cx += dx; cz += dz
        sc.set(cx, y + k, cz, "jungle_log")
    top = y + h
    for (ax, az) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        for r in (1, 2): sc.set(cx + ax * r, top + (1 if r == 1 else 0), cz + az * r, LEAF)
        sc.set(cx + ax * 3, top - 1, cz + az * 3, LEAF)
    for (ax, az) in ((1, 1), (-1, 1), (1, -1), (-1, -1)): sc.set(cx + ax, top, cz + az, LEAF)
    sc.set(cx, top + 1, cz, LEAF)
    if rng.random() < 0.5: sc.set(cx + 1, top - 1, cz, 'cocoa ["age"=2,"direction"=1]') if False else None

def cactus(sc, x, z, h, y):
    if sc.get(x, y, z) not in ("minecraft:sand", "minecraft:red_sand"): return                 # needs sand under it (one stood on the quay promenade and popped)
    if sc.get(x, y + 1, z) not in ("void", "minecraft:air"): return
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if sc.get(x + dx, y + 1, z + dz) not in ("void", "minecraft:air"): return
    sc.fill(x, y + 1, z, x, y + h, z, "cactus")

def obelisk(sc, x, z, h=14, y=G):
    sc.fill(x - 2, y + 1, z - 2, x + 2, y + 1, z + 2, "smooth_sandstone"); sc.fill(x - 1, y + 2, z - 1, x + 1, y + 2, z + 1, "chiseled_sandstone")
    for k in range(3, h):
        w = 1 if k < h - 4 else 0
        sc.fill(x - w, y + k, z - w, x + w, y + k, z + w, "cut_sandstone" if k % 4 else "chiseled_sandstone")
    sc.fill(x, y + h, z, x, y + h, z, "gold_block"); sc.set(x, y + h + 1, z, "gold_block")

def sphinx(sc, xa, zc, y=G):
    """lying sphinx facing west: paws at x=xa, head over the chest, haunches at the back (x = xa + 32)"""
    S_, C_, H_ = "smooth_sandstone", "cut_sandstone", "chiseled_sandstone"
    sc.fill(xa - 2, y, zc - 8, xa + 36, y, zc + 8, S_)                                       # plinth
    sc.fill(xa - 2, y + 1, zc - 8, xa - 2, y + 1, zc + 8, slab(S_))
    for side in (-1, 1):                                                                   # paws
        z0 = zc + side * 3
        sc.fill(xa, y + 1, z0 - 1, xa + 11, y + 2, z0 + 1, S_); sc.fill(xa, y + 3, z0 - 1, xa + 9, y + 3, z0 + 1, slab(S_))
        for k in range(3): sc.fill(xa, y + 1, z0 - 1 + k, xa, y + 1, z0 - 1 + k, H_)
    sc.fill(xa + 1, y + 1, zc - 1, xa + 10, y + 1, zc + 1, slab(CH if False else S_))
    for k in range(9, 33):                                                                 # body
        w = 3 if k < 22 else 4
        top = 7 if k < 22 else 9 - (k - 22) // 5
        sc.fill(xa + k, y + 1, zc - w, xa + k, y + top, zc + w, S_)
        sc.fill(xa + k, y + top + 1, zc - w + 1, xa + k, y + top + 1, zc + w - 1, slab(S_))
    sc.fill(xa + 22, y + 8, zc - 4, xa + 31, y + 9, zc + 4, S_)                            # haunches
    for k in range(9, 33, 4): sc.fill(xa + k, y + 4, zc - 5 + (1 if k < 22 else 0), xa + k, y + 4, zc - 4 + (1 if k < 22 else 0), H_) if False else None
    # head + nemes
    sc.fill(xa + 8, y + 8, zc - 4, xa + 18, y + 18, zc + 4, S_)
    sc.fill(xa + 7, y + 11, zc - 3, xa + 7, y + 16, zc + 3, C_)                           # face plane
    sc.fill(xa + 6, y + 12, zc - 1, xa + 6, y + 13, zc + 1, S_)                          # nose
    for sgn in (-1, 1): sc.set(xa + 6, y + 14, zc + sgn * 2, "black_concrete"); sc.set(xa + 7, y + 13, zc + sgn * 2, H_)
    sc.fill(xa + 7, y + 10, zc - 2, xa + 7, y + 10, zc + 2, "orange_terracotta")          # mouth line
    for k in range(8, 19):                                                                 # striped headdress
        col = "gold_block" if k % 2 else "lapis_block"
        for sgn in (-1, 1):
            sc.fill(xa + k, y + 9, zc + sgn * 4, xa + k, y + 17, zc + sgn * 4, col)
            if k >= 10: sc.fill(xa + k, y + 8, zc + sgn * 5, xa + k, y + 11, zc + sgn * 5, col)
        sc.fill(xa + k, y + 19, zc - 4, xa + k, y + 19, zc + 4, col)
    sc.fill(xa + 8, y + 19, zc - 4, xa + 8, y + 19, zc + 4, "gold_block"); sc.fill(xa + 8, y + 17, zc - 4, xa + 8, y + 18, zc + 4, "gold_block")
    sc.fill(xa + 12, y + 20, zc - 2, xa + 14, y + 20, zc + 2, slab(S_))

# ------------------------------------------------------------------------------------------------------------ build
FEAT = {}
def build(out, seed=11):
    rng = random.Random(seed); isl = terrain(seed)
    sc = S.Scene(266, Z1, X2, Z2, 26, 140)
    boxes = [(cx - b // 2 - 8, cz - b // 2 - 8, cx + b // 2 + 8, cz + b // 2 + 8) for (cx, cz, b) in list(PYR.values()) + SAT]
    print("island land cells:", isl.write(sc, top="sand", under="sand", deep="sandstone", red=0.05, rng=rng, deep_boxes=boxes))
    # ---- quay + Sandport
    dredge(sc, 290, 366, 400, NQ - 1)                                                                    # ship berth (north quay): water >= 13 deep, no beach apron
    for x in range(QX, QX + 6):                                                                           # west shore promenade (scenic)
        for z in range(396, 537): sc.set(x, G, z, "stone_bricks" if (x + z) % 7 else "smooth_stone")
    for z in range(400, 534, 12): sc.fill(QX + 1, G + 1, z, QX + 1, G + 1, z, "cobblestone_wall"); sc.set(QX + 1, G + 2, z, 'lantern ["hanging"=false]')
    for x in range(322, 395):                                                                             # north quay: wall down into the water, promenade z NQ..NQ+5
        sc.fill(x, 40, NQ, x, G, NQ, "stone_bricks")
        for z in range(NQ, NQ + 6): sc.set(x, G, z, "stone_bricks" if (x + z) % 7 else "smooth_stone")
        if x % 12 == 6: sc.fill(x, G + 1, NQ, x, G + 1, NQ, "cobblestone_wall"); sc.set(x, G + 2, NQ, 'lantern ["hanging"=false]')
    bldg.HSTYLES  # desert style registered in bldg.py
    b = bldg.B(sc, 0, 0, 0); houses = []
    rows = [(NQ + 8, 8), (NQ + 20, 8), (486, 8), (498, 8), (510, 8)]
    for (z0, d) in rows:
        x = 325
        while x < (354 if z0 > 440 else 392):
            w = rng.choice((7, 8, 9))
            if x + w > (355 if z0 > 440 else 393): break
            if isl.is_land(x, z0) and isl.is_land(x + w, z0 + d):
                bldg.house(b, x, z0, w, d, "desert", G, rng, garden=False); houses.append((x, z0, w, d))
            x += w + 1
        for xx in range(QX + 6, 356 if z0 > 440 else 394):
            for dz in range(3): sc.set(xx, G, z0 + d + dz, "smooth_sandstone" if dz != 1 else "cut_sandstone")
    print("Sandport houses:", len(houses))
    for xx in range(QX + 6, 352):                                                                         # the Avenue of Sphinxes
        for zz in range(464, 473): sc.set(xx, G, zz, "smooth_sandstone" if zz not in (468,) else "cut_sandstone")
    for xx in range(326, 352, 6):
        for zz in (463, 473): sc.fill(xx, G + 1, zz, xx, G + 3, zz, "chiseled_sandstone"); sc.set(xx, G + 4, zz, 'lantern ["hanging"=false]')
    obelisk(sc, 338, 460); obelisk(sc, 338, 476)
    sphinx(sc, SPHINX[0], SPHINX[2])
    # ---- pyramids
    allp = []; fails = 0
    for name, fn, args in (("great", S_great, ()), ("sun", S_sun, ()), ("moon", S_moon, ()), ("step", S_step, ())):
        cx, cz, bs = PYR[name]; p, start = fn(sc, cx, cz, G, *args); allp.append((p, start))
    for (cx, cz, bs), f in zip(SAT, ("W", "W", "W")):
        p, start = P.small(sc, cx, cz, G, f); allp.append((p, start))
    import isle_fix, isle_features as F
    FEAT["sun_discs"] = F.sun_discs(allp[1][0]); FEAT["marquee"] = F.neon_marquee(sc)
    import isle_fix                                                                                   # dark corridors / ramps: lanterns wherever block light would stay < 8 inside the pyramids
    for (p, start) in allp:
        h = p.half + 2; isle_fix.auto_light(sc, [start], (p.cx - h, p.G - 12, p.cz - h, p.cx + h, p.G + 40, p.cz + h), [s["box"] for s in p.secrets], label=p.name)
    for (p, start) in allp: fails += 0 if P.check(sc, p, start) else 1
    # ---- oasis
    for x in range(380, 411):
        for z in range(510, 541):
            r = math.hypot(x - 395, z - 525)
            if r <= 9: sc.set(x, G - 1, z, "water"); sc.set(x, G - 2, z, "clay") if r > 7 else sc.set(x, G - 2, z, "water"); sc.set(x, G, z, "water") if False else None
    for x in range(380, 411):
        for z in range(510, 541):
            r = math.hypot(x - 395, z - 525)
            if r <= 9: sc.set(x, G - 1, z, "water")
            if r <= 9.5 and r > 8.2: sc.set(x, G - 1, z, "sand")
            if 9.5 < r <= 15 and rng.random() < 0.55: sc.set(x, G, z, "grass_block") ; sc.set(x, G + 1, z, rng.choice(("short_grass", "short_grass", "tall_grass", "fern")) if rng.random() < 0.7 else "air")
    for k in range(34):
        a = rng.random() * 6.283; r = rng.uniform(5, 15); x, z = int(395 + r * math.cos(a)), int(525 + r * math.sin(a))
        palm(sc, x, z, rng.randint(6, 10), rng, y=G - (1 if math.hypot(x - 395, z - 525) <= 9.5 else 0))
    # ---- dunes decor
    for k in range(400):
        x, z = rng.randint(X1 + 5, X2 - 5), rng.randint(Z1 + 5, Z2 - 5)
        if not isl.is_land(x, z) or isl.coast_d(x, z) < 6: continue
        y = isl.surf_h(x, z)
        if sc.get(x, y + 1, z) != "void": continue
        near = any(abs(x - cx) < b_ // 2 + 5 and abs(z - cz) < b_ // 2 + 5 for (cx, cz, b_) in list(PYR.values()) + SAT) or (SPHINX[0] - 6 < x < SPHINX[1] + 6 and abs(z - SPHINX[2]) < 14) or (QX - 2 < x < QX + 40)
        if near or (370 < x < 415 and 500 < z < 545): continue
        r = rng.random()
        if r < 0.5: cactus(sc, x, z, rng.randint(1, 3), y)
        elif r < 0.8: sc.set(x, y + 1, z, "dead_bush")
        else: palm(sc, x, z, rng.randint(5, 8), rng, y=y)
    import isle_fix; print("vegetation passes:", isle_fix.all_passes(sc, desert=True))
    cmds = sc.save(out, "sun")
    open(os.path.join(out, "chests.txt"), "w").write("\n".join(f"{x} {y} {z} {t}" for (p, _) in allp for (x, y, z, t) in p.chests) + "\n")
    sec = [d for (p, _) in allp for d in p.secrets]
    json.dump(sec, open(os.path.join(out, "secrets.json"), "w")); json.dump(sec, open(os.path.join(HERE, "secrets_sun.json"), "w"))
    print("pieces:", len(cmds), "| chests:", sum(len(p.chests) for p, _ in allp), "| secrets:", len(sec), "| walk failures:", fails)
    return sc, isl

import pyramids as P
def S_great(sc, cx, cz, G): return P.great(sc, cx, cz, G)
def S_sun(sc, cx, cz, G): return P.sun(sc, cx, cz, G)
def S_moon(sc, cx, cz, G): return P.moon(sc, cx, cz, G)
def S_step(sc, cx, cz, G): return P.step(sc, cx, cz, G)

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    if len(sys.argv) > 2 and sys.argv[2] == "preview":
        isl = terrain(); pts = [(cx, cz, n, (255, 0, 0)) for n, (cx, cz, b) in PYR.items()] + [(SPHINX[0], SPHINX[2], "sphinx", (0, 0, 255)), (QX + 3, 466, "quay", (0, 120, 0))]
        isl.preview(os.path.join(out, "sun_preview.png"), pts); print("land", int(isl.land.sum()))
    else: build(out)
