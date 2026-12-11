#!/usr/bin/env python3
"""Atlantis: a glass-domed city on the seabed of the South Bay, reached by a glass lift shaft down the cliff at the end of the causeway.  usage: atlantis_build.py <outdir> [preview]
Dome: centre (-8,200), radius 22, base y27 (seabed); floor block y27 (walking surface y28).  Lift shaft x-10..-6, z173..177 from the causeway end (y64) to the dome gate.
Reuses harbor_build's Canvas (struct origin y24: YOFF=33).  'Atlantis Landing': a side platform for the South line on the west of the causeway."""
import json, math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import harbor_build as H
import bldg
from bldg import stair, slab
H.CX, H.CZ, H.YOFF = -16, 189, 40
Y0 = 63 - 6 - 40                                             # world y of struct y=0 (17): the moon-pool tunnel runs at y21..23
FLOOR = 27                                                   # floor block world y
GF = FLOOR - 57                                              # canvas level of the floor block (g6 = world - 57)
bldg.PALETTES["prism"] = ("prismarine_bricks", "cyan_stained_glass", "dark_prismarine")
bldg.PALETTES["pearl"] = ("quartz_block", "light_blue_stained_glass", "smooth_quartz")
bldg.PALETTES["coral"] = ("light_blue_concrete", "glass", "cyan_terracotta")
C = (-8, 199); R = 23; HH = 33                                  # horizontal radius, dome height (apex y60)
def g(y): return y - 57
def rr(x, z): return math.hypot(x - C[0], z - C[1])
def height_at(x, z): return int(HH * math.sqrt(max(0.0, 0.92 ** 2 - (rr(x, z) / R) ** 2)))               # free air above the floor surface (inside the shell)

H.wet = lambda x, z: False                                   # the dome stands in water: lots must not be rejected for it
_orig = H.lot_free
def lot_free(x1, z1, x2, z2, margin=1):
    for (x, z) in ((x1 + 1, z1 + 1), (x2 - 1, z1 + 1), (x1 + 1, z2 - 2), (x2 - 1, z2 - 2)):                     # the real footprint (the caller passes it with margins)
        if rr(x, z) > R - 2.4: return False
    return _orig(x1, z1, x2, z2, margin)
H.lot_free = lot_free

def shell_block(ang, y, x, z):
    """block of a shell cell: glass panels in prismarine ribs; sea lanterns at the rib crossings and every 3rd cell of the base ring (the domes glow like jewels)"""
    vr = ang % 20 < 3.2; hr = (y - FLOOR) % 8 == 0
    if y == FLOOR: return "sea_lantern" if (x + z) % 3 == 0 else "prismarine_bricks"
    if vr and hr: return "sea_lantern"
    return "prismarine_bricks" if (vr or hr) else "glass"

def dome(cv):
    """ellipsoid shell: rho = sqrt((r/R)^2 + (h/HH)^2) in (0.92, 1.0]  (1.8+ blocks thick = watertight); glass panels in prismarine ribs"""
    for x in range(C[0] - R - 2, C[0] + R + 3):
        for z in range(C[1] - R - 2, C[1] + R + 3):
            r = rr(x, z)
            if r > R + 1.5: continue
            ang = math.degrees(math.atan2(z - C[1], x - C[0])) % 360
            if r <= R * 0.99:
                cv.fill(x, g(24), z, x, g(FLOOR - 1), z, "stone")
                cv.set(x, g(FLOOR), z, "prismarine_bricks" if (int(r) // 3) % 2 else "dark_prismarine" if (x + z) % 9 == 0 else "smooth_quartz")
            for y in range(FLOOR, FLOOR + HH + 3):
                rho = math.sqrt((r / R) ** 2 + ((y - FLOOR) / HH) ** 2)
                if rho <= 0.92:
                    if y > FLOOR: cv.set(x, g(y), z, "air")
                elif rho <= 1.0:
                    cv.set(x, g(y), z, shell_block(ang, y, x, z))

def dome_shell(cv):
    """re-apply the shell cells only (after the buildings: a tower's roof clearing must never leave a hole in the dome)"""
    for x in range(C[0] - R - 2, C[0] + R + 3):
        for z in range(C[1] - R - 2, C[1] + R + 3):
            r = rr(x, z)
            if r > R + 1.5: continue
            ang = math.degrees(math.atan2(z - C[1], x - C[0])) % 360
            for y in range(FLOOR, FLOOR + HH + 3):
                rho = math.sqrt((r / R) ** 2 + ((y - FLOOR) / HH) ** 2)
                if 0.92 < rho <= 1.0:
                    cv.set(x, g(y), z, shell_block(ang, y, x, z))

def monument(cv):
    x, z = C
    for dx in range(-4, 5):
        for dz in range(-4, 5):
            d = math.hypot(dx, dz)
            if d <= 3.2: cv.set(x + dx, g(FLOOR), z + dz, "sea_lantern" if d < 1.5 else "prismarine_bricks")
            if 2.2 < d <= 3.2: cv.fill(x + dx, g(FLOOR + 1), z + dz, x + dx, g(FLOOR + 1), z + dz, "dark_prismarine")
    cv.fill(x, g(FLOOR + 1), z, x, g(FLOOR + 15), z, "dark_prismarine")
    for dx in (-2, 0, 2): cv.fill(x + dx, g(FLOOR + 15), z, x + dx, g(FLOOR + 19), z, "gold_block")
    cv.fill(x - 2, g(FLOOR + 14), z, x + 2, g(FLOOR + 14), z, "gold_block"); cv.set(x, g(FLOOR + 20), z, "sea_lantern")
    for dx in (-4, 4): cv.fill(x + dx, g(FLOOR + 1), z, x + dx, g(FLOOR + 3), z, "iron_bars"); cv.set(x + dx, g(FLOOR + 4), z, "sea_lantern")
    for dz in (-4, 4): cv.fill(x, g(FLOOR + 1), z + dz, x, g(FLOOR + 3), z + dz, "iron_bars"); cv.set(x, g(FLOOR + 4), z + dz, "sea_lantern")

def streets(cv, rng):
    """ring road r 8..11 and four avenues (N-S, E-W) 5 wide: dark paving with light lines + sea lantern lamps"""
    for x in range(C[0] - R, C[0] + R + 1):
        for z in range(C[1] - R, C[1] + R + 1):
            r = rr(x, z)
            if r > R - 2 or (x, z) in H.USED: continue
            ring = 12.5 <= r <= 15.5; ax = abs(x - C[0]) <= 2 and r > 4.5; az = abs(z - C[1]) <= 2 and r > 4.5
            if ring or ax or az:
                line = (ring and abs(r - 14.0) < 0.6) or (ax and (x - C[0]) == 0) or (az and (z - C[1]) == 0)
                cv.set(x, g(FLOOR), z, ("sea_lantern" if (x + z) % 4 == 0 else "light_blue_concrete") if line else "gray_concrete")
    for k in range(8):
        a = math.radians(k * 45 + 22.5)
        x, z = int(round(C[0] + 16.0 * math.cos(a))), int(round(C[1] + 16.0 * math.sin(a)))
        cv.fill(x, g(FLOOR + 1), z, x, g(FLOOR + 5), z, "iron_bars"); cv.set(x, g(FLOOR + 6), z, "sea_lantern")

def row_lots(cv, rng, added):
    """inner towers (quadrants around the plaza, rc 7..12) and outer houses (rc 16.5..19.8); lots keep clear of the avenues"""
    placed = {"tower": 0, "small": 0}
    for kind, sizes, rlo, rhi, nmax in (("tower", ((10, 9), (9, 9), (9, 8), (8, 8)), 6.0, 11.5, 4), ("small", ((7, 7), (8, 7), (7, 8), (8, 8)), 12.0, 18.0, 12)):
        cands = []
        for (w, d) in sizes:
            for x in range(C[0] - 22, C[0] + 22):
                for z in range(C[1] - 22, C[1] + 22): cands.append((x, z, w, d))
        rng.shuffle(cands)
        for x, z, w, d in cands:
            if placed[kind] >= nmax: break
            rc = rr(x + w / 2, z + d / 2)
            if rc < rlo or rc > rhi: continue
            if (x < C[0] + 3 and x + w > C[0] - 3) or (z < C[1] + 3 and z + d > C[1] - 3): continue                    # the two avenues (5 wide + sidewalk)
            mh = min(height_at(xx, zz) for (xx, zz) in ((x + w // 2, z), (x + w // 2, z + d), (x, z + d // 2), (x + w, z + d // 2)))
            F = min(rng.randint(2, 4) if kind == "tower" else rng.randint(1, 3), (mh - 8) // 4)
            if F < (2 if kind == "tower" else 1): continue
            if not lot_free(x - 1, z - 1, x + w + 1, z + d + 2, 0): continue
            H.tower_lot(cv, added, [], 0, 0, x, z, w, d, F, rng.choice(("prism", "pearl", "coral")), rng.choice(("terrace", "stepped")), rng)
            placed[kind] += 1
    return placed

def pond(cv):
    px, pz = C[0] + 15, C[1] - 4
    for x in range(px - 4, px + 5):
        for z in range(pz - 3, pz + 4):
            if math.hypot((x - px) / 4.2, (z - pz) / 3.2) <= 1.0 and rr(x, z) < R - 4 and (x, z) not in H.USED:
                cv.fill(x, g(FLOOR - 2), z, x, g(FLOOR), z, "water"); cv.set(x, g(FLOOR - 3), z, "sand")
    H.mark(px - 5, pz - 4, px + 5, pz + 4)

def lift_shaft(cv):
    """glass shaft (5x5 outside, 3x3 inside) x-10..-6, z173..177, y28..68: ribs, doorway into the dome (south) at the bottom and onto the causeway (north) at the top, pavilion roof"""
    x1, x2, z1, z2 = -10, -6, 173, 177
    ytop = 68
    for y in range(FLOOR, ytop + 1):
        for x in range(x1, x2 + 1):
            for z in range(z1, z2 + 1):
                edge = x in (x1, x2) or z in (z1, z2)
                if not edge: cv.set(x, g(y), z, "air"); continue
                rib = (x in (x1, x2) and z in (z1, z2)) or (y - FLOOR) % 8 == 0
                cv.set(x, g(y), z, "prismarine_bricks" if rib else "glass")
    cv.fill(x1, g(FLOOR), z1, x2, g(FLOOR), z2, "dark_prismarine")                                 # bottom floor
    for z in range(z1, z2 + 1):
        for x in range(x1, x2 + 1): cv.set(x, g(FLOOR), z, "sea_lantern" if (x == -8 and z == 175) else "dark_prismarine")
    # doorways: south wall at the bottom into the dome (3 wide, 4 high), north wall at the top onto the causeway
    cv.fill(-9, g(FLOOR + 1), z2, -7, g(FLOOR + 4), z2, "air")
    for dz in range(0, 4): cv.fill(-9, g(FLOOR + 1), z2 + 1 + dz, -7, g(FLOOR + 4), z2 + 1 + dz, "air")      # through the dome shell
    # top deck: floor at y63 (walking surface 64) = causeway level, door north
    cv.fill(x1 + 1, g(63), z1 + 1, x2 - 1, g(63), z2 - 1, "smooth_quartz"); cv.fill(x1 + 1, g(FLOOR + 1), z1 + 1, x2 - 1, g(62), z2 - 1, "air")        # the 3x3 deck: the runtime removes it while the lift travels
    cv.fill(-9, g(64), z1, -7, g(67), z1, "air")
    for x in (-9, -8, -7): cv.set(x, g(64), 172, stair("stone_brick", "N"))                                 # ramp: deck surface y64.0 -> promenade surface y65.0 (the 1-block step needed a jump)
    for x in range(x1 - 1, x2 + 2):
        for z in range(z1 - 1, z2 + 2):
            if x in (x1 - 1, x2 + 1) or z in (z1 - 1, z2 + 1): pass
    cv.fill(x1, g(ytop), z1, x2, g(ytop), z2, "prismarine_bricks"); cv.fill(x1 + 1, g(ytop + 1), z1 + 1, x2 - 1, g(ytop + 1), z2 - 1, "glass")
    cv.set(-8, g(ytop - 1), 175, 'lantern ["hanging"=true]')
    # lift controls.  OUTSIDE (warped = CALL): top on the north faces of the corner posts, bottom on two posts flanking the gate inside the dome.
    # INSIDE the shaft (crimson = GO, the cab rider can reach them): panels in the west/east shaft walls at eye level of a seated rider, top (y66) and bottom (y30)
    cv.set(-10, g(65), 172, 'warped_button ["facing_direction"=2,"button_pressed_bit"=false]'); cv.set(-6, g(65), 172, 'warped_button ["facing_direction"=2,"button_pressed_bit"=false]')
    for px in (-11, -5):
        for yy in (FLOOR + 1, FLOOR + 2, FLOOR + 3): cv.set(px, g(yy), 181, "dark_prismarine")
        cv.set(px, g(FLOOR + 4), 181, "sea_lantern")
    cv.set(-10, g(FLOOR + 2), 181, 'warped_button ["facing_direction"=5,"button_pressed_bit"=false]'); cv.set(-6, g(FLOOR + 2), 181, 'warped_button ["facing_direction"=4,"button_pressed_bit"=false]')
    for yb in (66, 30):
        cv.set(-10, g(yb), 175, "dark_prismarine"); cv.set(-6, g(yb), 175, "dark_prismarine")
        cv.set(-10, g(yb + 1), 175, "sea_lantern"); cv.set(-6, g(yb + 1), 175, "sea_lantern")
        cv.set(-9, g(yb), 175, 'crimson_button ["facing_direction"=5,"button_pressed_bit"=false]'); cv.set(-7, g(yb), 175, 'crimson_button ["facing_direction"=4,"button_pressed_bit"=false]')
    for y in range(FLOOR + 8, ytop + 1, 8):                                                        # glowing corner posts at every rib level: the shaft is a lit tower
        for (x, z) in ((x1, z1), (x2, z1), (x1, z2), (x2, z2)): cv.set(x, g(y), z, "sea_lantern")
    # support piles: under the top deck down to the seabed, outside corners
    for (x, z) in ((x1 - 1, z2 + 1), (x2 + 1, z2 + 1)): cv.fill(x, g(FLOOR), z, x, g(62), z, "prismarine_bricks")
    # bottom connection tube through the water from the shaft to the dome gate: shell cells replaced above (air); floor
    for z in range(z2 + 1, z2 + 5):
        for x in range(-10, -5): cv.set(x, g(FLOOR), z, "dark_prismarine")

def landing(cv, rng):
    """Atlantis Landing: side platform on the west of the South line (x-15..-11, z132..158) with a canopy, benches, lamps; promenade from the platform to the lift (z159..172)"""
    for z in range(132, 159):
        for k in range(3, 8):
            x = -8 - k
            if (x, z) in H.PROT or not H.land(x, z): continue
            cv.fill(x, g(60), z, x, g(63), z, "dirt") if False else None
            cv.set(x, g(64), z, "yellow_concrete" if k == 3 else ("polished_andesite" if (z + k) % 5 else "smooth_stone"))
            cv.fill(x, g(65), z, x, g(75), z, "air")
        if (z - 132) % 8 == 3:
            x = -8 - 6; cv.fill(x, g(65), z, x, g(69), z, "iron_bars"); cv.set(x, g(70), z, "sea_lantern")
        if (z - 132) % 9 == 5: cv.set(-8 - 5, g(65), z, stair("spruce", "E"))
    for z in range(134, 158):                                                          # canopy: posts on the outer edge + slab roof over the platform
        if (z - 134) % 6 == 0:
            cv.fill(-15, g(65), z, -15, g(69), z, "dark_oak_log")
        for x in range(-15, -10): cv.set(x, g(70), z, slab("prismarine_brick")) if (x, z) not in H.PROT else None
    for z in range(159, 173):                                                          # promenade to the lift
        for x in range(-16, -3):
            if (x, z) in H.PROT or not H.land(x, z): continue
            cv.set(x, g(64), z, "polished_andesite" if (x + z) % 4 else "stone_bricks")
        if (z - 159) % 6 == 2:
            for x in (-15, -4):
                cv.fill(x, g(65), z, x, g(68), z, "iron_bars"); cv.set(x, g(69), z, "sea_lantern")

def build(seed=3, cv=None, clear=True):
    allowed = {(0, -1), (0, 0), (1, 0), (0, 1), (1, 1), (1, -1)}
    cv = cv or H.Canvas(allowed); rng = random.Random(seed); added = []; info = {}
    if clear: H.USED.clear()
    H.G = GF
    dome(cv); monument(cv); H.mark(C[0] - 3, C[1] - 3, C[0] + 3, C[1] + 3)
    info.update(row_lots(cv, rng, added)); streets(cv, rng); landing(cv, rng)
    dome_shell(cv); lift_shaft(cv)                                                        # shell again (towers may have cleared air through it), then the shaft with its doorway
    H.G = 6
    return cv, info

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(os.path.join(out, "structures", "cw"), exist_ok=True)
    cv, info = build(); cmds = []
    for (i, j), s2, x0, z0 in H.finish(cv, info):
        name = f"atl_{i}_{j}".replace("-", "m")
        s2.save(os.path.join(out, "structures", "cw", name + ".mcstructure")); cmds.append(f"structure load cw:{name} {x0} {Y0} {z0}")
        print(f"{name}: {info} height {s2.sy} palette {len(s2.palette)} support fixes {getattr(s2, 'support_fixes', None)}")
    open(os.path.join(out, "place_cmds.txt"), "w").write("\n".join(cmds) + "\n")
    if len(sys.argv) > 2 and sys.argv[2] == "preview":
        sys.path.insert(0, os.path.join(HERE, "pylibs")); import harbor_preview as V
        for yy in (FLOOR + 1, FLOOR + 6):
            V.slice_h(cv, os.path.join(out, f"atl_slice_{yy}.png"), g(yy), (-36, 170, 18, 226))
        V.section(cv, os.path.join(out, "atl_sec_x-8.png"), "x", -8, 140, 226, 22, 78, 24, 78) if False else None
