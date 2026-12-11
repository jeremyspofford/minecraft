#!/usr/bin/env python3
"""Atlantis v2: the main dome (atlantis_build.py) + a chain of four satellite domes along z=199 joined by glass tunnels, and a swim-in 'moon pool' entrance.
  W2 Observatory (-89,199) R14 | W1 Coral Gardens (-53,199) R16 | M Atlantis (-8,199) R23 | E1 Pearl Market (37,199) R16 | E2 Dive Dock (73,199) R14 with the moon pool.
usage: atlantis2_build.py <outdir> [preview]  -> structures/cw/atl_<i>_<j>.mcstructure + place_cmds.txt + domes.json.   Struct origin y17 (the moon-pool tunnel is at y21..23)."""
import json, math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import harbor_build as H
import atlantis_build as A
import bldg
from bldg import stair, slab
g = A.g; FLOOR = A.FLOOR; GF = A.GF; Y0 = A.Y0
DOMES = {"M": dict(c=(-8, 199), R=23, HH=33), "W1": dict(c=(-53, 199), R=16, HH=26), "W2": dict(c=(-89, 199), R=14, HH=34), "E1": dict(c=(37, 199), R=16, HH=26), "E2": dict(c=(73, 199), R=14, HH=26)}
LINKS = [("W2", "W1"), ("W1", "M"), ("M", "E1"), ("E1", "E2")]
bldg.PALETTES["coralhouse"] = ("pink_terracotta", "light_blue_stained_glass", "magenta_terracotta")
def rr(d, x, z): return math.hypot(x - d["c"][0], z - d["c"][1])
def height_at(d, x, z): return int(d["HH"] * math.sqrt(max(0.0, 0.92 ** 2 - (rr(d, x, z) / d["R"]) ** 2)))
def lot_free_for(d):
    def lf(x1, z1, x2, z2, margin=1):
        for (x, z) in ((x1 + 1, z1 + 1), (x2 - 1, z1 + 1), (x1 + 1, z2 - 2), (x2 - 1, z2 - 2)):
            if rr(d, x, z) > d["R"] - 2.4: return False
        return A._orig(x1, z1, x2, z2, margin)
    return lf

def dome(cv, d):
    cx, cz = d["c"]; R, HH = d["R"], d["HH"]
    for x in range(cx - R - 2, cx + R + 3):
        for z in range(cz - R - 2, cz + R + 3):
            r = rr(d, x, z)
            if r > R + 1.5: continue
            ang = math.degrees(math.atan2(z - cz, x - cx)) % 360
            if r <= R * 0.99:
                cv.fill(x, g(24), z, x, g(FLOOR - 1), z, "stone")
                cv.set(x, g(FLOOR), z, "prismarine_bricks" if (int(r) // 3) % 2 else "dark_prismarine" if (x + z) % 9 == 0 else "smooth_quartz")
            for y in range(FLOOR, FLOOR + HH + 3):
                rho = math.sqrt((r / R) ** 2 + ((y - FLOOR) / HH) ** 2)
                if rho <= 0.92:
                    if y > FLOOR: cv.set(x, g(y), z, "air")
                elif rho <= 1.0:
                    cv.set(x, g(y), z, A.shell_block(ang, y, x, z))

def shell(cv, d):
    cx, cz = d["c"]; R, HH = d["R"], d["HH"]
    for x in range(cx - R - 2, cx + R + 3):
        for z in range(cz - R - 2, cz + R + 3):
            r = rr(d, x, z)
            if r > R + 1.5: continue
            ang = math.degrees(math.atan2(z - cz, x - cx)) % 360
            for y in range(FLOOR, FLOOR + HH + 3):
                rho = math.sqrt((r / R) ** 2 + ((y - FLOOR) / HH) ** 2)
                if 0.92 < rho <= 1.0:
                    cv.set(x, g(y), z, A.shell_block(ang, y, x, z))

def link(cv, a, b):
    """glass tunnel along z=199 between the shells of two domes: 5 wide, interior 3 x 4, lit floor; doorways cut through both shells"""
    da, db = DOMES[a], DOMES[b]; z = 199
    xl = da["c"][0] + da["R"] if da["c"][0] < db["c"][0] else db["c"][0] + db["R"]
    xr = db["c"][0] - db["R"] if da["c"][0] < db["c"][0] else da["c"][0] - da["R"]
    x1, x2 = xl - 2, xr + 2                                                      # reach into both shells
    for x in range(x1, x2 + 1):
        for dz in range(-2, 3):
            zz = z + dz
            for y in range(FLOOR, FLOOR + 6):
                wall = abs(dz) == 2 or y == FLOOR + 5
                if y == FLOOR: cv.set(x, g(y), zz, "sea_lantern" if (x % 4 == 0 and dz == 0) else "dark_prismarine")
                elif wall: cv.set(x, g(y), zz, "sea_lantern" if (x % 8 == 0 and abs(dz) == 2 and y == FLOOR + 3) else ("prismarine_bricks" if (x % 4 == 0 or y == FLOOR + 5 and dz == 0) else "glass"))
                else: cv.set(x, g(y), zz, "air")
    for xx in (x1 - 1, x2 + 1):                                                   # doorway frames
        for dz in (-2, 2):
            for y in range(FLOOR + 1, FLOOR + 5): cv.set(xx, g(y), z + dz, "prismarine_bricks")
    for xx in range(x1 - 1, x1 + 3):                                              # cut the doorways through the shells (air), 3 wide x 4 high
        for dz in (-1, 0, 1):
            for y in range(FLOOR + 1, FLOOR + 5): cv.set(xx, g(y), z + dz, "air")
    for xx in range(x2 - 2, x2 + 2):
        for dz in (-1, 0, 1):
            for y in range(FLOOR + 1, FLOOR + 5): cv.set(xx, g(y), z + dz, "air")

def lamp(cv, x, z, h=5): cv.fill(x, g(FLOOR + 1), z, x, g(FLOOR + h - 1), z, "iron_bars"); cv.set(x, g(FLOOR + h), z, "sea_lantern")

COLS = ["pink", "magenta", "orange", "yellow", "cyan", "light_blue", "red", "lime"]
def coral(cv, x, z, h, col):
    blk = col + "_terracotta"
    cv.fill(x, g(FLOOR + 1), z, x, g(FLOOR + h), z, blk)
    for k, (dx, dz) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
        top = FLOOR + h - 1 - (k % 2) * 2
        for t in range(1, 3): cv.set(x + dx * t, g(top), z + dz * t, blk)
        cv.fill(x + dx * 2, g(top + 1), z + dz * 2, x + dx * 2, g(top + 2), z + dz * 2, blk)
    cv.set(x, g(FLOOR + h + 1), z, "sea_lantern")

def place_lots(cv, d, rng, rlo, rhi, sizes, n, pals, fmax, crowns=("terrace", "stepped")):
    cx, cz = d["c"]; cands = []
    for (w, dd) in sizes:
        for x in range(cx - d["R"], cx + d["R"]):
            for z in range(cz - d["R"], cz + d["R"]): cands.append((x, z, w, dd))
    rng.shuffle(cands); placed = 0
    for x, z, w, dd in cands:
        if placed >= n: break
        rc = rr(d, x + w / 2, z + dd / 2)
        if rc < rlo or rc > rhi: continue
        if (x < cx + 3 and x + w > cx - 3) or (z < cz + 3 and z + dd > cz - 3): continue               # keep the E-W and N-S avenues clear
        mh = min(height_at(d, xx, zz) for (xx, zz) in ((x + w // 2, z), (x + w // 2, z + dd), (x, z + dd // 2), (x + w, z + dd // 2)))
        F = min(rng.randint(1, fmax), (mh - 8) // 4)
        if F < 1 or not H.lot_free(x - 1, z - 1, x + w + 1, z + dd + 2, 0): continue
        H.tower_lot(cv, [], [], 0, 0, x, z, w, dd, F, rng.choice(pals), rng.choice(crowns), rng); placed += 1
    return placed

def avenues(cv, d):
    cx, cz = d["c"]; R = d["R"]
    for x in range(cx - R + 1, cx + R):
        for z in range(cz - R + 1, cz + R):
            r = rr(d, x, z)
            if r > R - 2 or (x, z) in H.USED: continue
            if (abs(x - cx) <= 2 and r > 4) or (abs(z - cz) <= 2 and r > 4):
                cv.set(x, g(FLOOR), z, ("sea_lantern" if (x + z) % 4 == 0 else "light_blue_concrete") if (x == cx or z == cz) else "gray_concrete")

def theme_W1(cv, d, rng):                                                          # Coral Gardens
    cx, cz = d["c"]; n = 0
    for _ in range(40):
        x, z = cx + rng.randint(-13, 13), cz + rng.randint(-13, 13)
        r = rr(d, x, z)
        if 5 < r < 12.5 and abs(x - cx) > 4 and abs(z - cz) > 4 and H.lot_free(x - 2, z - 2, x + 2, z + 2, 0):
            coral(cv, x, z, rng.randint(4, 8), rng.choice(COLS)); H.mark(x - 3, z - 3, x + 3, z + 3); n += 1
            if n >= 10: break
    for (x, z) in ((cx + 6, cz + 6), (cx - 6, cz + 6), (cx + 6, cz - 6), (cx - 6, cz - 6)):
        if H.lot_free(x - 2, z - 2, x + 2, z + 2, 0):
            cv.fill(x - 2, g(FLOOR), z - 2, x + 2, g(FLOOR), z + 2, "moss_block"); cv.set(x, g(FLOOR + 1), z, "flowering_azalea"); cv.set(x + 1, g(FLOOR + 1), z + 1, "azalea")
    cv.fill(cx - 1, g(FLOOR), cz - 1, cx + 1, g(FLOOR + 1), cz + 1, "sea_lantern")
    return n + place_lots(cv, d, rng, 8, 14, ((7, 7), (8, 7)), 5, ["coralhouse", "pearl"], 2)

def theme_E1(cv, d, rng):                                                          # Pearl Market
    cx, cz = d["c"]
    for x in range(cx - 7, cx + 8):
        for z in range(cz - 7, cz + 8):
            if math.hypot(x - cx, z - cz) <= 7.5: cv.set(x, g(FLOOR), z, "smooth_quartz" if (x + z) % 3 else "polished_diorite")
    for dx in range(-3, 4):                                                       # the pearl: a white sphere on a plinth with a sea lantern heart
        for dz in range(-3, 4):
            for dy in range(0, 7):
                if math.sqrt(dx * dx + dz * dz + (dy - 3.5) ** 2) <= 3.3: cv.set(cx + dx, g(FLOOR + 1 + dy), cz + dz, "sea_lantern" if math.sqrt(dx * dx + dz * dz + (dy - 3.5) ** 2) < 1.5 else "white_concrete")
    cv.fill(cx - 2, g(FLOOR + 1), cz - 2, cx + 2, g(FLOOR + 1), cz + 2, "prismarine_bricks")
    for k in range(8):                                                             # stalls on a ring
        a = math.radians(k * 45 + 22); x, z = int(round(cx + 10 * math.cos(a))), int(round(cz + 10 * math.sin(a)))
        col = ["red", "white", "yellow", "blue", "orange", "lime", "pink", "cyan"][k]
        if rr(d, x, z) < d["R"] - 5 and abs(x - cx) > 2 and abs(z - cz) > 2:
            cv.fill(x - 1, g(FLOOR + 1), z - 1, x - 1, g(FLOOR + 3), z - 1, "oak_fence"); cv.fill(x + 1, g(FLOOR + 1), z + 1, x + 1, g(FLOOR + 3), z + 1, "oak_fence")
            cv.fill(x - 1, g(FLOOR + 4), z - 1, x + 1, g(FLOOR + 4), z + 1, f"{col}_wool"); cv.fill(x - 1, g(FLOOR + 1), z, x + 1, g(FLOOR + 1), z, "spruce_planks"); H.mark(x - 2, z - 2, x + 2, z + 2)
    return place_lots(cv, d, rng, 11, 14.5, ((7, 7), (8, 7)), 6, ["pearl", "prism"], 2)

def theme_W2(cv, d, rng):                                                          # Observatory
    cx, cz = d["c"]
    H.tower_lot(cv, [], [], 0, 0, cx - 4, cz - 4, 9, 9, 4, "pearl", "terrace", rng)
    for k in range(6):
        a = math.radians(k * 60); lamp(cv, int(round(cx + 9 * math.cos(a))), int(round(cz + 9 * math.sin(a))), 6)
    return 1 + place_lots(cv, d, rng, 9, 12, ((6, 6), (7, 6)), 3, ["prism", "coral"], 1)

def theme_E2(cv, d, rng):                                                          # Dive Dock: the moon pool
    cx, cz = d["c"]; px, pz = cx + 9, cz                                            # pool x 80..84... (px-2..px+2), z pz-2..pz+2
    # tunnel lining + water: pool column from y21 to the floor surface (y27), tunnel 3 x 3 (y21..23) east to the sea-bed shaft at x ~ cx+25
    xe = cx + 26
    for x in range(px - 3, xe + 3):
        for z in range(pz - 3, pz + 4):
            for y in range(FLOOR - 7, FLOOR - 2): cv.set(x, g(y), z, "prismarine_bricks")           # lining shell (y20..24) around the tunnel / pool bottom
    for x in range(px - 2, px + 3):
        for z in range(pz - 2, pz + 3):
            cv.fill(x, g(FLOOR - 6), z, x, g(FLOOR), z, "water")                                    # the pool: water from y21 up to the floor level (y27), flush with the floor
    for x in range(px + 3, xe + 1):
        for z in range(pz - 1, pz + 2): cv.fill(x, g(FLOOR - 6), z, x, g(FLOOR - 4), z, "water")    # the swim tunnel (y21..23)
    for x in range(xe - 1, xe + 2):                                                                  # the sea-bed shaft: water up to the sea floor (y27) - open to the sea
        for z in range(pz - 1, pz + 2):
            cv.fill(x, g(FLOOR - 6), z, x, g(FLOOR), z, "water")
    for x in range(xe - 3, xe + 4):                                                                  # collar of the shaft, marker lights and a beacon pillar
        for z in range(pz - 3, pz + 4):
            if abs(x - xe) >= 2 or abs(z - pz) >= 2:
                cv.fill(x, g(FLOOR - 2), z, x, g(FLOOR), z, "prismarine_bricks") if (abs(x - xe) <= 2 and abs(z - pz) <= 2) else None
    for (x, z) in ((xe - 2, pz - 2), (xe + 2, pz - 2), (xe - 2, pz + 2), (xe + 2, pz + 2)): cv.fill(x, g(FLOOR - 2), z, x, g(FLOOR), z, "prismarine_bricks"); cv.set(x, g(FLOOR + 1), z, "sea_lantern")
    cv.fill(xe + 4, g(FLOOR), pz, xe + 4, g(FLOOR + 22), pz, "dark_prismarine")
    for yy in range(FLOOR + 3, FLOOR + 22, 6): cv.set(xe + 4, g(yy), pz, "sea_lantern")
    cv.set(xe + 4, g(FLOOR + 23), pz, "sea_lantern")
    # ---- glow: the swim-in entrance must be easy to find from the open sea
    for (x, z) in ((xe - 4, pz - 4), (xe + 4, pz - 4), (xe - 4, pz + 4), (xe + 4, pz + 4)):         # four gate pillars up to a lit halo ring around the well mouth
        cv.fill(x, g(29), z, x, g(40), z, "dark_prismarine"); cv.set(x, g(41), z, "sea_lantern")
    for k in range(-4, 5):
        for (x, z) in ((xe + k, pz - 4), (xe + k, pz + 4), (xe - 4, pz + k), (xe + 4, pz + k)):
            if abs(x - xe) == 4 and abs(z - pz) == 4: continue
            cv.set(x, g(40), z, "sea_lantern" if k % 2 == 0 else "prismarine_bricks")
    for y in (29, 32, 35):                                                                            # lanterns set into the four walls of the well
        for (x, z) in ((xe - 2, pz), (xe + 2, pz), (xe, pz - 2), (xe, pz + 2)): cv.set(x, g(y), z, "sea_lantern")
    for yy in range(FLOOR + 6, FLOOR + 22, 3): cv.set(xe + 4, g(yy), pz, "sea_lantern")              # the beacon pillar: a lantern every 3rd block
    for x in range(px + 5, xe - 1, 3):                                                                # the tunnel: lanterns in the roof and floor lining
        cv.set(x, g(FLOOR - 3), pz, "sea_lantern"); cv.set(x, g(FLOOR - 7), pz, "sea_lantern")
    for (x, z) in ((px - 3, pz), (px, pz - 3), (px, pz + 3), (px + 3, pz - 2), (px + 3, pz + 2)): cv.set(x, g(FLOOR - 5), z, "sea_lantern")      # in the pool walls
    for (x, z) in ((px - 3, pz - 3), (px + 3, pz - 3), (px - 3, pz + 3), (px + 3, pz + 3), (px, pz - 3), (px, pz + 3), (px - 3, pz), (px + 3, pz)):
        if rr(d, x, z) < d["R"] - 2: cv.set(x, g(FLOOR), z, "sea_lantern")                            # the quay edge glows around the moon pool
    # dock hall + equipment
    H.tower_lot(cv, [], [], 0, 0, cx - 12, cz + 4, 8, 7, 1, "prism", "terrace", rng)
    for (x, z) in ((px - 4, pz - 4), (px - 4, pz + 4), (px + 4, pz - 4)):
        if rr(d, x, z) < d["R"] - 3: lamp(cv, x, z, 5)
    for x in (px - 3, px + 3):                                                                        # barrels on the quay
        cv.set(x, g(FLOOR + 1), pz - 4, "barrel")
    return 1, (px, pz, xe)

def light_lattice(cv):
    """invisible light blocks (level 13) on a 6-block lattice at three heights, only in cells that are plain air inside a dome - the water above blocks the sun, so the domes need their own light"""
    n = 0
    for d in DOMES.values():
        cx, cz = d["c"]
        for x in range(cx - d["R"] + 2, cx + d["R"] - 1):
            for z in range(cz - d["R"] + 2, cz + d["R"] - 1):
                if (x - cx) % 6 or (z - cz) % 6: continue
                for dy in (4, 10, 17):
                    y = FLOOR + dy
                    rho = math.sqrt((rr(d, x, z) / d["R"]) ** 2 + (dy / d["HH"]) ** 2)
                    if rho < 0.85 and cv.get(x, g(y), z) in ("air", "minecraft:air"): cv.set(x, g(y), z, 'light_block ["block_light_level"=13]'); n += 1
    return n

def build(seed=4):
    allowed = {(i, j) for i in range(-4, 5) for j in range(-1, 2)}
    cv = H.Canvas(allowed); rng = random.Random(seed); info = {}
    H.USED.clear()
    A.build(cv=cv, clear=False)                                                    # the main dome (+ lift, landing)
    H.G = GF
    for n in ("W2", "W1", "E1", "E2"):
        d = DOMES[n]; dome(cv, d); H.lot_free = lot_free_for(d)
        cx, cz = d["c"]
        avenues(cv, d)
        if n == "W1": info[n] = theme_W1(cv, d, rng)
        elif n == "E1": info[n] = theme_E1(cv, d, rng)
        elif n == "W2": info[n] = theme_W2(cv, d, rng)
        else: info[n] = theme_E2(cv, d, rng)
        for k in range(6): lamp(cv, int(round(cx + (d["R"] - 4) * math.cos(math.radians(k * 60 + 30)))), int(round(cz + (d["R"] - 4) * math.sin(math.radians(k * 60 + 30)))), 5) if n in ("W1", "E1", "E2", "W2") and H.lot_free(int(round(cx + (d["R"] - 4) * math.cos(math.radians(k * 60 + 30)))) - 1, int(round(cz + (d["R"] - 4) * math.sin(math.radians(k * 60 + 30)))) - 1, int(round(cx + (d["R"] - 4) * math.cos(math.radians(k * 60 + 30)))) + 1, int(round(cz + (d["R"] - 4) * math.sin(math.radians(k * 60 + 30)))) + 1, 0) else None
        shell(cv, d)
    for a, b in LINKS: link(cv, a, b)
    light_lattice(cv)
    H.G = 6
    return cv, info

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(os.path.join(out, "structures", "cw"), exist_ok=True)
    cv, info = build(); cmds = []
    for (i, j), s2, x0, z0 in H.finish(cv, info):
        name = f"atl_{i}_{j}".replace("-", "m")
        s2.save(os.path.join(out, "structures", "cw", name + ".mcstructure")); cmds.append(f"structure load cw:{name} {x0} {Y0} {z0}")
        print(f"{name}: height {s2.sy} palette {len(s2.palette)} support fixes {getattr(s2, 'support_fixes', None)}")
    open(os.path.join(out, "place_cmds.txt"), "w").write("\n".join(cmds) + "\n")
    json.dump({k: dict(c=v["c"], R=v["R"], HH=v["HH"]) for k, v in DOMES.items()}, open(os.path.join(out, "domes.json"), "w"))
    print(info)
    if len(sys.argv) > 2 and sys.argv[2] == "preview":
        sys.path.insert(0, os.path.join(HERE, "pylibs")); import harbor_preview as V
        for yy in (FLOOR, FLOOR + 1, FLOOR + 5):
            V.slice_h(cv, os.path.join(out, f"atl2_slice_{yy}.png"), g(yy), (-108, 172, 96, 226), S=4)
        V.slice_h(cv, os.path.join(out, "atl2_slice_pool.png"), g(24), (60, 185, 112, 215), S=8)
