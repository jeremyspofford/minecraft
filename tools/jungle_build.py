#!/usr/bin/env python3
"""Verdant Isle - the jungle island: Port Liana (quay + cabins), giant jungle trees, bamboo, a river with a waterfall, a rope bridge and the hidden Temple of the Jaguar
(stepped temple, overgrown, rooftop shrine with a hidden button that opens the rear door; inside: vine bridge over a pit, Hall of the Serpent with three jaguar-eye buttons that open the stair to the underground sanctum).
usage: jungle_build.py <outdir> [preview]  -> structures/cw/vrd_<i>_<j>.mcstructure, place_cmds.txt, chests.txt, secrets.json (also tools/secrets_vrd.json)"""
import math, os, random, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import scene as S, isle, bldg, pyramids as P
from bldg import stair, slab

G = 63
X1, Z1, X2, Z2 = 108, 356, 284, 480
CX, CZ = 196, 414
QZ = 384                                  # first land row of the quay (north coast); the ship berth is the water at z <= 383
TEMPLE = (186, 430, 37)                   # centre x, z, base
LEAF = 'jungle_leaves ["persistent_bit"=true]'
RIVER = [(226, 441), (224, 430), (226, 420), (230, 410), (236, 400), (240, 392), (241, 384)]       # waterfall pool -> mouth on the north coast
POOL = (227, 447, 6.4)                     # waterfall pool centre + radius (cells with x <= 232)
CLIFF_X, FALL_Z = 233, 447

def seg_dist(pts, xs, zs):
    best = np.full(xs.shape, 1e9)
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        dx, dz = bx - ax, bz - az; t = np.clip(((xs - ax) * dx + (zs - az) * dz) / (dx * dx + dz * dz), 0, 1)
        best = np.minimum(best, np.hypot(xs - (ax + t * dx), zs - (az + t * dz)))
    return best

def terrain(seed=21):
    isl = isle.Island(X1, Z1, X2, Z2, CX, CZ, 76, 66, seed, wob=0.45, base=0.86, p=2.6)
    isl.force_water(X1, Z1, X2, QZ - 1)                                                  # north coast: straight quay line
    isl.force_land(142, QZ, 238, QZ + 30)
    tx, tz, tb = TEMPLE; isl.force_land(tx - tb // 2 - 6, tz - tb // 2 - 6, tx + tb // 2 + 6, tz + tb // 2 + 6)
    isl.pad(142, QZ, 238, QZ + 30, G, 6); isl.pad(tx - tb // 2 - 4, tz - tb // 2 - 4, tx + tb // 2 + 4, tz + tb // 2 + 4, G, 10)
    def hills(xs, zs, d):
        r1 = np.exp(-(((xs - 252) / 14.0) ** 2 + ((zs - 450) / 26.0) ** 2)) * 30                    # the ridge behind the waterfall
        r2 = np.exp(-(((xs - 160) / 16.0) ** 2 + ((zs - 448) / 14.0) ** 2)) * 10
        r3 = np.exp(-(((xs - 215) / 14.0) ** 2 + ((zs - 405) / 10.0) ** 2)) * 6
        return r1 + r2 + r3
    isl.finish(amp=4.0, dune_wave=20, hills=hills)
    band = np.abs(isl.zs - 447) <= 14
    isl.h = np.where(isl.land & band & (isl.xs >= 217) & (isl.xs <= 232), G, isl.h)                  # flat plaza + pool in front of the cliff
    isl.h = np.where(isl.land & band & (isl.xs >= 233), np.maximum(isl.h, G + 22), isl.h)            # the cliff
    # river: lower the bed
    riv = seg_dist(RIVER, isl.xs, isl.zs) <= 2.6
    pool = (np.hypot(isl.xs - POOL[0], isl.zs - POOL[1]) <= POOL[2]) & (isl.xs <= 232)
    isl.river = (riv | pool) & isl.land
    isl.h = np.where(isl.river, 61, isl.h)
    return isl

# ------------------------------------------------------------------------------------------------------------ vegetation
def vine(sc, x, y, z, bits): sc.set(x, y, z, f'vine ["vine_direction_bits"={bits}]')

def giant_tree(sc, x, z, y, rng, free):
    """2x2 trunk (16..26), root flare, 5 leaf layers, hanging vines"""
    H = rng.randint(16, 26)
    for dx in (0, 1):
        for dz in (0, 1): sc.fill(x + dx, y + 1, z + dz, x + dx, y + H, z + dz, "jungle_log")
    for (dx, dz) in ((-1, 0), (-1, 1), (2, 0), (2, 1), (0, -1), (1, -1), (0, 2), (1, 2)):
        if free(x + dx, z + dz): sc.fill(x + dx, y + 1, z + dz, x + dx, y + rng.randint(1, 3), z + dz, "jungle_log")
    cx, cz = x + 0.5, z + 0.5
    for k, r in enumerate((3.0, 5.0, 6.2, 5.6, 3.8, 2.0)):
        yy = y + H - 3 + k
        ri = int(math.ceil(r))
        for ax in range(-ri, ri + 1):
            for az in range(-ri, ri + 1):
                if math.hypot(ax - 0.5, az - 0.5) <= r and rng.random() < 0.93: sc.set(x + ax, yy, z + az, LEAF)
    for k in range(5):                                                                    # a few branches with leaf clumps
        a = rng.random() * 6.283; bx, bz = int(x + 0.5 + 4 * math.cos(a)), int(z + 0.5 + 4 * math.sin(a)); by = y + H - rng.randint(5, 9)
        sc.fill(x, by, z, bx, by, bz, "jungle_log") if abs(bx - x) <= 1 or abs(bz - z) <= 1 else None
    for k in range(14):                                                                   # vines hanging from the lowest leaf layer
        a = rng.random() * 6.283; r = rng.uniform(3, 5.5); vx, vz = int(cx + r * math.cos(a)), int(cz + r * math.sin(a)); vy = y + H - 4
        if sc.get(vx, vy + 1, vz) != "void" and sc.get(vx, vy, vz) in ("void", "minecraft:air"):
            cur = None                                                                    # a hanging chain keeps the bit of the vine above (Bedrock/Java support rule) unless a leaf is beside it
            for ln in range(rng.randint(3, 9)):
                nb = None
                for bit, (dx, dz) in ((1, (0, 1)), (2, (-1, 0)), (4, (0, -1)), (8, (1, 0))):
                    if "leaves" in sc.get(vx + dx, vy - ln, vz + dz): nb = bit; break
                if nb is None: nb = cur
                if nb is None: break
                cur = nb; vine(sc, vx, vy - ln, vz, nb)
    for k in range(3):                                                                    # cocoa pods on the trunk
        dx, dz, d = rng.choice(((-1, 0, 3), (2, 0, 1), (0, -1, 0), (0, 2, 2)))
        if rng.random() < 0.7: sc.set(x + dx if dx in (-1, 2) else x, y + rng.randint(3, 8), z + dz if dz in (-1, 2) else z, f'cocoa ["age"=2,"direction"={d}]') if False else None

def tree(sc, x, z, y, rng, H=None):
    H = H or rng.randint(7, 13)
    sc.fill(x, y + 1, z, x, y + H, z, "jungle_log")
    for k, r in enumerate((1.6, 2.7, 3.3, 2.7, 1.6)):
        yy = y + H - 2 + k; ri = int(math.ceil(r))
        for ax in range(-ri, ri + 1):
            for az in range(-ri, ri + 1):
                if math.hypot(ax, az) <= r and rng.random() < 0.92: sc.set(x + ax, yy, z + az, LEAF)
    sc.set(x, y + H, z, "jungle_log")
    for k in range(4):
        a = rng.random() * 6.283; vx, vz = int(x + 2.5 * math.cos(a)), int(z + 2.5 * math.sin(a)); vy = y + H - 2
        if sc.get(vx, vy, vz) in ("void", "minecraft:air"):
            cur = 0
            for ln in range(rng.randint(2, 5)):
                bit = 0
                for b_, (dx, dz) in ((1, (0, 1)), (2, (-1, 0)), (4, (0, -1)), (8, (1, 0))):
                    if "leaves" in sc.get(vx + dx, vy - ln, vz + dz): bit = b_; break
                bit = bit or cur
                if not bit: break
                cur = bit; vine(sc, vx, vy - ln, vz, bit)

BSOIL = ("minecraft:grass_block", "minecraft:dirt", "minecraft:podzol", "minecraft:moss_block", "minecraft:coarse_dirt")
def bamboo(sc, x, z, y, rng, isl=None):
    """clump of up to 3 stalks.  Every stalk starts on the surface of ITS OWN column (the old code used the first stalk's height for all three, so on slopes they floated or sank) and needs soil under it"""
    for dx, dz in ((0, 0), (1, 0), (0, 1)):
        if rng.random() >= 0.8: continue
        h = rng.randint(5, 12)                                                  # (drawn first: keeps the random stream identical to the deployed layout)
        xx, zz = x + dx, z + dz
        yy = isl.surf_h(xx, zz) if isl is not None else y
        if yy is None or yy < G or isl.river[xx - isl.x1, zz - isl.z1] or sc.get(xx, yy, zz) not in BSOIL: continue
        for k in range(1, h + 1):
            if sc.get(xx, yy + k, zz) not in ("void", "minecraft:air"): h = k - 1; break
        if h >= 3: sc.fill(xx, yy + 1, zz, xx, yy + h, zz, 'bamboo ["bamboo_stalk_thickness"="thin","age_bit"=false]')

def bush(sc, x, z, y):
    sc.set(x, y + 1, z, "jungle_log"); sc.set(x, y + 2, z, LEAF)
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)): sc.set(x + dx, y + 2, z + dz, LEAF)

# ------------------------------------------------------------------------------------------------------------ the temple (Maya step temple)
class Temple(P.Pyr):
    pass

def temple(sc, G):
    cx, cz, b = TEMPLE; half = b // 2
    p = Temple(sc, cx, cz, b, G, "W", "temple"); p.half = 99                              # local -v = west face (rear door), local +v = east (grand stairway)
    MB, SB, CB, CS = "mossy_stone_bricks", "stone_bricks", "cracked_stone_bricks", "chiseled_stone_bricks"
    moss = [MB, SB, CB, MB, "mossy_cobblestone"]
    tiers = [(18, 0, 4), (15, 5, 9), (12, 10, 14), (9, 15, 19)]
    rng = random.Random(7)
    for (hf, h0, h1) in tiers:
        for h in range(h0, h1 + 1):
            for u in range(-hf, hf + 1):
                for v in range(-hf, hf + 1):
                    p.set(u, v, h, rng.choice(moss) if (abs(u) == hf or abs(v) == hf) else SB)
        for t in range(-hf, hf + 1):
            for (u, v) in ((t, -hf), (t, hf), (-hf, t), (hf, t)): p.set(u, v, h0 + 2, CS); p.set(u, v, h1, MB)
    # ---- rooms first
    kw = dict(wall=MB, ceil=MB)
    p.room(-3, -17, 3, -11, 0, 5, floor="mossy_cobblestone", **kw)                       # vestibule (rear door in its west wall at v=-18)
    p.room(-2, -10, 2, -3, -7, 5, floor=SB, **kw)                                        # the pit hall: floor 7 down
    p.room(-7, 0, 7, 11, 0, 8, floor="mossy_cobblestone", **kw)                          # Hall of the Serpent
    p.room(-8, 19, 8, 29, -7, -1, floor=CS, **kw)                                        # sanctum (underground)
    # ---- pit: water + clay bottom, the 1-wide bridge, an escape stair on the east wall
    p.fill(-2, -10, -7, 2, -3, -7, "clay"); p.fill(-2, -10, -6, 2, -3, -6, "water")
    p.fill(0, -10, -7, 0, -3, -1, MB)
    for v in range(-10, -2): p.set(0, v, 0, "mossy_cobblestone")
    for i in range(7):
        v, h = -9 + i, -6 + i
        p.fill(2, v, -7, 2, v, h - 1, SB); p.set(2, v, h, stair("stone_brick", p.ld((0, 1))))
    # ---- openings between rooms (vestibule -> pit hall at v=-11, pit hall -> hall at v=-2 and -1)
    for (v, h1, h2) in ((-11, 1, 3), (-2, 1, 3), (-1, 1, 3)):
        for u in (-1, 0, 1): p.fill(u, v, h1, u, v, h2, "air")
    for u in (-2, 2): p.fill(u, -2, 1, u, -1, 3, "air")
    # ---- stair down to the sanctum behind the gate (closed until the three eyes are pressed)
    p.ramp((0, 1), 5, 12, 0, 7, 3, up=False, hc=4, wall=MB, ceil=MB, mat="stone_brick")
    p.fill(4, 12, 1, 6, 12, 4, MB)
    for (u, v) in ((-6, 1), (6, 1), (-6, 9), (6, 9)): p.fill(u, v, 1, u, v, 7, CS)         # (a pillar at (0,10) used to stand right in front of the 3rd eye button)
    for (u, v) in ((-5, 3), (5, 3), (-5, 7), (5, 7), (0, 2)): p.light(u, v, 8)
    eyes = [(-6, 5, 3, (1, 0)), (6, 5, 3, (-1, 0)), (0, 11, 3, (0, -1))]                 # (u, v, h, direction the button faces)
    btn_world = []
    for (u, v, h, fc) in eyes:
        fd = {"N": 2, "S": 3, "W": 4, "E": 5}[p.ld(fc)]
        p.fill(u - fc[0], v - fc[1], h, u - fc[0], v - fc[1], h + 1, CS)                  # carved eye block behind the button
        p.set(u, v, h, f'stone_button ["facing_direction"={fd},"button_pressed_bit"=false]')
        x, z = p.w(u, v); btn_world.append([x, G + h, z])
    import isle_features as F; FEAT["eye_lamps"] = F.eye_lamps(p, eyes)
    gx1, gz1 = p.w(4, 12); gx2, gz2 = p.w(6, 12)
    p.secrets.append(dict(id="temple_gate", btns=btn_world, window=30, box=[min(gx1, gx2), G + 1, min(gz1, gz2), max(gx1, gx2), G + 4, max(gz1, gz2)], closed=MB, seconds=45))
    # ---- sanctum
    for (u, v) in ((-7, 20), (7, 20), (-7, 28), (7, 28), (0, 28)): p.fill(u, v, -6, u, v, -2, CS)
    for (u, v) in ((-4, 21), (4, 21), (-4, 27), (4, 27), (0, 21)): p.light(u, v, -1)
    p.fill(-3, 23, -6, 3, 26, -6, "gold_block"); p.fill(-2, 24, -5, 2, 25, -5, "gold_block"); p.fill(-1, 24, -4, 1, 25, -4, "emerald_block"); p.set(0, 24, -3, "gold_block")
    for (u, v, fc) in ((-6, 22, (1, 0)), (6, 22, (-1, 0)), (-6, 27, (1, 0)), (6, 27, (-1, 0))): p.chest(u, v, -6, fc, "chests/jungle_temple")
    # ---- outside: stairway (1:1 wedge) on the east face from the ground up to the rooftop shrine at h20
    def body_top(v):                                                                  # height of the tiered body at depth v (the wedge only needs filling ABOVE it: the old code filled from h0 and
        for (hf, h0, h1) in reversed(tiers):                                          # buried the east end of the Hall of the Serpent (u -2..2, v 9..11) incl. the 3rd jaguar-eye button)
            if v <= hf: return h1
        return -1
    for h in range(1, 21):
        v = 29 - h; lo = body_top(v) + 1
        for u in range(-2, 3):
            p.fill(u, v, lo, u, v, h - 1, SB); p.set(u, v, h, stair("stone_brick", p.ld((0, -1)))); p.fill(u, v, h + 1, u, v, h + 5, "air")
        for u in (-3, 3): p.fill(u, v, max(lo, 0), u, v, h + 1, MB)
    # ---- rooftop shrine + the hidden jaguar button that opens the rear door
    p.fill(-9, -9, 19, 9, 9, 19, SB); p.fill(-4, -4, 20, 4, 4, 20, MB)
    for (u, v) in ((-4, -4), (4, -4), (-4, 4), (4, 4), (0, -4), (-4, 0), (4, 0)): p.fill(u, v, 21, u, v, 24, CS)
    p.fill(-5, -5, 25, 5, 5, 25, MB); p.fill(-4, -4, 26, 4, 4, 26, slab("stone_brick")); p.set(0, 0, 27, "gold_block")
    p.fill(-1, -1, 21, 1, 1, 21, "gold_block"); p.set(0, 0, 22, 'lantern ["hanging"=false]')
    p.fill(4, 3, 21, 4, 3, 22, CS)                                                       # jaguar relief
    bx, bz = p.w(3, 3); fd = {"N": 2, "S": 3, "W": 4, "E": 5}[p.ld((-1, 0))]
    p.set(3, 3, 21, f'stone_button ["facing_direction"={fd},"button_pressed_bit"=false]')
    dx1, dz1 = p.w(-1, -18); dx2, dz2 = p.w(1, -18)
    p.secrets.append(dict(id="temple_rear", btn=[bx, G + 21, bz], box=[min(dx1, dx2), G + 1, min(dz1, dz2), max(dx1, dx2), G + 3, max(dz1, dz2)], closed=MB, seconds=70))
    p.fill(-1, -18, 1, 1, -18, 3, MB)                                                    # the rear door (closed)
    # ---- overgrowth: vines on the outside walls
    for (hf, h0, h1) in tiers:
        for t in range(-hf, hf + 1, 2):
            for (u, v, tow) in ((t, -hf - 1, (0, 1)), (t, hf + 1, (0, -1)), (-hf - 1, t, (1, 0)), (hf + 1, t, (-1, 0))):
                if rng.random() < 0.55:
                    wd = p.ld(tow); vb = {"S": 1, "W": 2, "N": 4, "E": 8}[wd]
                    for k in range(rng.randint(2, 4)):
                        x, z = p.w(u, v); y = G + h1 - k
                        if sc.get(x, y, z) in ("void", "minecraft:air"): vine(sc, x, y, z, vb)
    p.probe("vestibule", 0, -14, 1); p.probe("hall", 0, 5, 1); p.probe("sanctum", 0, 22, -6); p.probe("roof", 2, 2, 21)
    return p

def check_temple(sc, p, start):
    return P.check(sc, p, start)

# ------------------------------------------------------------------------------------------------------------ build
FEAT = {}
def build(out, seed=21):
    rng = random.Random(seed); isl = terrain(seed)
    sc = S.Scene(108, Z1, X2, Z2, 24, 135)
    tx_, tz_, tb_ = TEMPLE
    n = isl.write(sc, top="grass_block", under="dirt", deep="stone", rng=rng, deep_boxes=[(tx_ - 24, tz_ - 24, tx_ + 42, tz_ + 24)]); print("island land cells:", n)
    # ground cover: podzol / moss / coarse dirt patches, mud near the river
    noise = isle.vnoise(isl.nx, isl.nz, 9, 77)
    for ix in range(isl.nx):
        for iz in range(isl.nz):
            if not isl.land[ix, iz]: continue
            x, z = isl.x1 + ix, isl.z1 + iz; h = int(isl.h[ix, iz])
            if h <= G - 1 and not isl.river[ix, iz]: sc.set(x, h, z, "sand"); continue
            if isl.river[ix, iz]: sc.set(x, h, z, rng.choice(("clay", "gravel", "sand")) if h == 61 else "sand"); continue
            v = noise[ix, iz]
            sc.set(x, h, z, "podzol" if v < 0.28 else "moss_block" if v < 0.40 else "coarse_dirt" if v > 0.88 else "grass_block")
    # river water + waterfall
    for ix in range(isl.nx):
        for iz in range(isl.nz):
            if isl.river[ix, iz]: sc.set(isl.x1 + ix, 62, isl.z1 + iz, "water")
    dredge_berth(sc)
    # ---- quay + Port Liana
    for x in range(142, 239):
        for z in range(QZ, QZ + 5): sc.set(x, G, z, "jungle_planks" if (x + z) % 5 else "stripped_jungle_log")
        sc.fill(x, 40, QZ - 1, x, G, QZ - 1, "stone_bricks")
    for x in range(146, 238, 12):
        sc.fill(x, G + 1, QZ, x, G + 1, QZ, "jungle_fence"); sc.set(x, G + 2, QZ, 'lantern ["hanging"=false]')
    b = bldg.B(sc, 0, 0, 0); cabins = 0
    for (z0, d) in ((QZ + 6, 8), (QZ + 18, 8)):
        x = 146
        while x < 236:
            w = rng.choice((7, 8))
            if rng.random() < 0.8 and isl.is_land(x + w, z0 + d) and abs(x + w // 2 - 190) > 0: bldg.house(b, x, z0, w, d, "jungle", G, rng, garden=False); cabins += 1
            x += w + rng.choice((2, 3))
        for xx in range(142, 239):
            for dz in range(3): sc.set(xx, G, z0 + d + dz, "jungle_planks" if dz != 1 else "mossy_cobblestone")
    print("cabins:", cabins)
    # footpath to the temple (mossy cobblestone, 3 wide) from the port: (190,414) -> temple stairway (east face)
    # ---- temple
    p = temple(sc, G)
    import isle_features as F
    FEAT["lighthouse"] = F.lighthouse(sc)
    # ---- waterfall: one source on top of the cliff (walled on 3 sides) falls into the pool
    top_y = G + 22
    for y in range(G + 1, top_y + 1):
        for z in range(FALL_Z - 14, FALL_Z + 15): sc.set(CLIFF_X, y, z, "mossy_cobblestone" if (y + z) % 3 else "stone")
    sc.set(CLIFF_X, top_y + 1, FALL_Z, "water")
    for (dx, dz) in ((1, 0), (0, 1), (0, -1)): sc.set(CLIFF_X + dx, top_y + 1, FALL_Z + dz, "mossy_stone_bricks")
    for z in (FALL_Z - 1, FALL_Z + 1): sc.fill(CLIFF_X - 1, G + 1, z, CLIFF_X - 1, top_y, z, "air")
    # ---- footpath (overgrown mossy cobblestone) from the port to the foot of the temple stairway
    PATH = [(190, 389), (194, 402), (204, 414), (212, 424), (216, 430)]
    path_cells = set()
    for (ax, az), (bx, bz) in zip(PATH, PATH[1:]):
        n = int(max(abs(bx - ax), abs(bz - az))) * 2
        for k in range(n + 1):
            px, pz = ax + (bx - ax) * k / n, az + (bz - az) * k / n
            for dx in range(-2, 3):
                for dz in range(-2, 3):
                    x, z = int(round(px)) + dx, int(round(pz)) + dz
                    if math.hypot(x - px, z - pz) <= 1.6 and isl.is_land(x, z) and not isl.river[x - isl.x1, z - isl.z1]: path_cells.add((x, z))
    for (x, z) in path_cells:
        y = isl.surf_h(x, z)
        if y is not None and rng.random() < 0.82: sc.set(x, y, z, rng.choice(("mossy_cobblestone", "mossy_cobblestone", "cobblestone", "mossy_stone_bricks")))
    for (x, z) in sorted(path_cells)[::37]:
        y = isl.surf_h(x, z)
        if y is not None and (x + z) % 2 == 0: sc.fill(x + 2, y + 1, z, x + 2, y + 1, z, "jungle_fence"); sc.set(x + 2, y + 2, z, 'lantern ["hanging"=false]')
    # ---- vegetation
    free = lambda x, z: isl.is_land(x, z) and not isl.river[x - isl.x1, z - isl.z1]
    pad_boxes = [(142, QZ - 1, 239, QZ + 31), (TEMPLE[0] - 28, TEMPLE[1] - 24, TEMPLE[0] + 28, TEMPLE[1] + 24)]
    def blocked(x, z): return (x, z) in path_cells or any((x + dx, z + dz) in path_cells for dx in (-1, 0, 1) for dz in (-1, 0, 1)) or any(a <= x <= c and bb <= z <= e for (a, bb, c, e) in pad_boxes) or not isl.is_land(x, z) or isl.river[x - isl.x1, z - isl.z1] or isl.coast_d(x, z) < 3
    tree_pts = []; grid = {}
    def clear_of(x, z, r):
        gx, gz = x // 8, z // 8
        for ax in range(gx - 1, gx + 2):
            for az in range(gz - 1, gz + 2):
                for (a, c, rr) in grid.get((ax, az), ()):
                    if (x - a) ** 2 + (z - c) ** 2 < max(r, rr) ** 2: return False
        return True
    for tries in range(40000):
        x, z = rng.randint(X1 + 2, X2 - 2), rng.randint(Z1 + 2, Z2 - 2)
        if blocked(x, z) or blocked(x + 1, z + 1): continue
        y = isl.surf_h(x, z)
        if y is None or y < G: continue
        kind = rng.random(); r = 5.5 if kind < 0.22 else 2.8 if kind < 0.66 else 2.0
        if not clear_of(x, z, r): continue
        if kind < 0.22: giant_tree(sc, x, z, y, rng, free)
        elif kind < 0.66: tree(sc, x, z, y, rng)
        elif kind < 0.78: bamboo(sc, x, z, y, rng, isl)
        else: bush(sc, x, z, y)
        tree_pts.append((x, z, r)); grid.setdefault((x // 8, z // 8), []).append((x, z, r))
    print("trees/bamboo/bushes:", len(tree_pts))
    for k in range(9000):                                                                   # undergrowth
        x, z = rng.randint(X1 + 2, X2 - 2), rng.randint(Z1 + 2, Z2 - 2)
        if blocked(x, z) or isl.coast_d(x, z) < 4: continue
        y = isl.surf_h(x, z)
        if y is None or y < G or sc.get(x, y + 1, z) not in ("void", "minecraft:air"): continue
        sc.set(x, y + 1, z, rng.choice(("fern", "short_grass", "short_grass", "tall_grass", "fern", "red_mushroom", "brown_mushroom")))
    # ---- walk checks: quay -> temple stairway -> roof ; quay -> (rear door open) -> sanctum
    start = (190, G + 1, QZ + 1)
    import isle_fix; isle_fix.auto_light(sc, [start], (TEMPLE[0] - 22, G - 12, TEMPLE[1] - 22, TEMPLE[0] + 30, G + 30, TEMPLE[1] + 22), [s["box"] for s in p.secrets], label="temple")
    fails = 0 if P.check(sc, p, start) else 1
    import isle_fix; print("vegetation passes:", isle_fix.all_passes(sc))
    cmds = sc.save(out, "vrd")
    open(os.path.join(out, "chests.txt"), "w").write("\n".join(f"{x} {y} {z} {t}" for (x, y, z, t) in p.chests) + "\n")
    json.dump(p.secrets, open(os.path.join(out, "secrets.json"), "w")); json.dump(p.secrets, open(os.path.join(HERE, "secrets_vrd.json"), "w"))
    print("pieces:", len(cmds), "| chests:", len(p.chests), "| secrets:", len(p.secrets), "| walk failures:", fails)
    return sc, isl

def dredge_berth(sc, x1=120, z1=358, x2=270, z2=QZ - 1, y_bottom=48, y_top=62):
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1): sc.fill(x, y_bottom, z, x, y_top, z, "water")

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    if len(sys.argv) > 2 and sys.argv[2] == "preview":
        isl = terrain(); isl.preview(os.path.join(out, "vrd_preview.png"), [(TEMPLE[0], TEMPLE[1], "temple", (255, 0, 0)), (190, QZ + 2, "port", (0, 120, 0)), (POOL[0], POOL[1], "pool", (0, 0, 255))])
        print("land", int(isl.land.sum()))
    else: build(out)
