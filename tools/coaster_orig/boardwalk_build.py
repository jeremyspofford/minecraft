#!/usr/bin/env python3
"""Pier 63 boardwalk (west cove of the bay, between Harbor City and the Atlantis causeway): shore promenade with kiosks, the main pier lined with booths, a big fair deck (Ferris wheel, carousel,
swing ride, drop tower, bumper-car hall, arcade), the cruise berth quay on the south edge and the 'Leviathan' roller coaster (track blocks + supports; the cars are entities, see coaster.js).
usage: boardwalk_build.py <outdir>  -> structures/cw/pier_<i>_<j>.mcstructure, place_cmds.txt, coaster_data.js (add-on data), pier_info.json"""
import math, os, random, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import scene as S, bldg, coaster_path as CP
from bldg import stair, slab

DECK = 65                                   # deck / promenade block level (stand on y66)
PX1, PX2 = -100, -26                         # fair deck x range
DZ1, DZ2 = 134, 165                          # fair deck z range
PIER = (-68, -52, 120, 138)                  # main pier x1, x2, z1, z2
COLORS = ["red", "yellow", "light_blue", "lime", "orange", "pink", "cyan", "purple", "white", "magenta"]
SEAFLOOR = {}

def floor_y(x, z):
    f = S.seafloor(x, z)
    return f if f is not None else 40

def pile(sc, x, z, top, mat="stripped_spruce_log"):
    f = max(24, min(floor_y(x, z), top) - 2)
    sc.fill(x, f, z, x, top, z, mat)

def deck(sc, x1, z1, x2, z2, rng, y=DECK, piles=True):
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            sc.set(x, y, z, "spruce_planks" if (x // 2 + z // 3) % 2 else "dark_oak_planks")
            sc.fill(x, y + 1, z, x, y + 12, z, "air")
    if piles:
        for x in range(x1, x2 + 1, 6):
            for z in range(z1, z2 + 1, 6): pile(sc, x, z, y - 1)
        for x in range(x1, x2 + 1, 6): sc.fill(x, y - 1, z1, x, y - 1, z2, "stripped_spruce_log") if False else None
        for z in range(z1, z2 + 1, 6): sc.fill(x1, y - 1, z, x2, y - 1, z, "stripped_spruce_log")

def rail(sc, x1, z1, x2, z2, y=DECK, sides="NSEW", lamp=7):
    for x in range(x1, x2 + 1):
        for z, s_ in ((z1, "N"), (z2, "S")):
            if s_ in sides: sc.set(x, y + 1, z, "spruce_fence")
    for z in range(z1, z2 + 1):
        for x, s_ in ((x1, "W"), (x2, "E")):
            if s_ in sides: sc.set(x, y + 1, z, "spruce_fence")
    for x in range(x1, x2 + 1, lamp):
        for z, s_ in ((z1, "N"), (z2, "S")):
            if s_ in sides: sc.fill(x, y + 1, z, x, y + 3, z, "spruce_fence"); sc.set(x, y + 4, z, 'lantern ["hanging"=false]')
    for z in range(z1, z2 + 1, lamp):
        for x, s_ in ((x1, "W"), (x2, "E")):
            if s_ in sides: sc.fill(x, y + 1, z, x, y + 3, z, "spruce_fence"); sc.set(x, y + 4, z, 'lantern ["hanging"=false]')

# ------------------------------------------------------------------------------------------------------------ booths
def booth(sc, x0, z0, w, d, facing, col, kind, y=DECK):
    """w wide (along the street), d deep, front at local lz = d-1.  facing S: front +z; N: front -z; W: front -x; E: front +x"""
    def W(lx, lz):
        if facing == "S": return x0 + lx, z0 + lz
        if facing == "N": return x0 + w - 1 - lx, z0 + d - 1 - lz
        if facing == "W": return x0 + d - 1 - lz, z0 + lx
        return x0 + lz, z0 + w - 1 - lx
    def box(lx1, lz1, lx2, lz2, y1, y2, b):
        for lx in range(lx1, lx2 + 1):
            for lz in range(lz1, lz2 + 1):
                x, z = W(lx, lz); sc.fill(x, y1, z, x, y2, z, b)
    box(0, 0, w - 1, d - 1, y + 1, y + 5, "air")
    box(0, 0, w - 1, d - 1, y, y, "oak_planks")
    box(0, 0, w - 1, 0, y + 1, y + 3, f"{col}_terracotta")                                # back wall
    box(0, 0, 0, d - 1, y + 1, y + 2, f"{col}_terracotta"); box(w - 1, 0, w - 1, d - 1, y + 1, y + 2, f"{col}_terracotta")
    box(1, d - 1, w - 2, d - 1, y + 1, y + 1, "spruce_planks")                           # counter
    box(1, d - 1, w - 2, d - 1, y + 2, y + 2, slab("spruce"))
    for lx in range(-1, w + 1):                                                          # striped awning, one block over the front
        for lz in range(0, d + 1):
            x, z = W(lx, lz); sc.set(x, y + 4, z, "white_wool" if lx % 2 else f"{col}_wool")
    for lx in (0, w - 1):
        x, z = W(lx, d); sc.fill(x, y + 1, z, x, y + 3, z, "spruce_fence")
    x, z = W(w // 2, d - 2); sc.set(x, y + 3, z, 'lantern ["hanging"=true]')
    for lx in range(1, w - 1):
        x, z = W(lx, 1)
        sc.set(x, y + 1, z, {"food": "barrel", "game": "hay_block", "shop": "bookshelf", "treat": "cake"}.get(kind, "barrel"))
        if kind == "food" and lx == 2: sc.set(x, y + 2, z, "smoker")
        if kind == "game": x2_, z2_ = W(lx, 0); sc.set(x2_, y + 3, z2_, "target")
    for lx in range(0, w):
        x, z = W(lx, d - 1); sc.set(x, y + 3, z, "white_wool" if lx % 2 else f"{col}_wool")

# ------------------------------------------------------------------------------------------------------------ rides
def line3(a, b):
    n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1]), abs(b[2] - a[2]))) * 2 + 1
    return [(round(a[0] + (b[0] - a[0]) * k / n), round(a[1] + (b[1] - a[1]) * k / n), round(a[2] + (b[2] - a[2]) * k / n)) for k in range(n + 1)]

def line2(a, b):
    n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1]))) * 2 + 1
    return [(round(a[0] + (b[0] - a[0]) * k / n), round(a[1] + (b[1] - a[1]) * k / n)) for k in range(n + 1)]

def ferris(sc, cx, cz, cy, r, rng):
    """wheel in the plane x = cx..cx+1 (axis along x), rim radius r, 16 cabins, A-frame legs, lit rim"""
    for k in range(120):
        a = 2 * math.pi * k / 120; y = round(cy + r * math.sin(a)); z = round(cz + r * math.cos(a))
        for x in (cx, cx + 1):
            sc.set(x, y, z, "white_concrete" if k % 3 else "light_gray_concrete")
            if k % 5 == 0: sc.set(x, y, z, "sea_lantern")
    for k in range(16):
        a = 2 * math.pi * k / 16; ey, ez = cy + (r - 1) * math.sin(a), cz + (r - 1) * math.cos(a)
        for (y, z) in line2((cy, cz), (round(ey), round(ez)))[:: 1]:
            sc.set(cx, y, z, "iron_bars"); sc.set(cx + 1, y, z, "iron_bars")
        ry, rz = round(cy + r * math.sin(a)), round(cz + r * math.cos(a)); col = COLORS[k % len(COLORS)]
        for dx in range(-1, 3):                                                          # cabin: 4 long (x), 3 wide (z), 3 high, hanging from the rim
            for dz in (-1, 0, 1):
                for dy in (-3, -2, -1):
                    edge = dx in (-1, 2) or dz in (-1, 1) or dy == -3
                    sc.set(cx + dx, ry + dy, rz + dz, f"{col}_stained_glass" if (edge and dy != -3) else (f"{col}_concrete" if dy == -3 else "air"))
        sc.set(cx, ry - 1, rz, 'lantern ["hanging"=false]')
    sc.fill(cx - 1, cy - 1, cz - 1, cx + 2, cy + 1, cz + 1, "iron_block")                  # hub
    for sz in (-1, 1):
        for (x) in (cx - 1, cx + 2):
            for (y, z) in line2((cy, cz + sz), (DECK + 1, cz + sz * (r // 2 + 4))): sc.set(x, y, z, "iron_bars"); sc.set(x, y, z + sz, "iron_bars") if False else None
        sc.fill(cx - 2, DECK + 1, cz + sz * (r // 2 + 4), cx + 3, DECK + 1, cz + sz * (r // 2 + 4), "iron_block")
    sc.fill(cx - 3, DECK + 1, cz - 3, cx + 4, DECK + 1, cz + 3, "polished_andesite")

def carousel(sc, cx, cz, rng, y=DECK):
    R = 7
    for x in range(cx - R, cx + R + 1):
        for z in range(cz - R, cz + R + 1):
            r = math.hypot(x - cx, z - cz)
            if r <= R: sc.set(x, y + 1, z, "smooth_quartz" if r > 6 else ("red_concrete" if (int(r) + (x + z) % 2) % 2 else "white_concrete"))
    sc.fill(cx, y + 2, cz, cx, y + 10, cz, "gold_block")
    for k in range(8):
        a = 2 * math.pi * k / 8; hx, hz = round(cx + 5 * math.cos(a)), round(cz + 5 * math.sin(a)); col = COLORS[k % len(COLORS)]
        sc.fill(hx, y + 2, hz, hx, y + 8, hz, "gold_block")
        sc.set(hx, y + 3, hz, "white_wool"); sc.set(hx, y + 4, hz, "white_wool"); sc.set(hx + 1, y + 4, hz, "white_wool"); sc.set(hx + 1, y + 5, hz, "white_wool")                 # the horse
        sc.set(hx, y + 3, hz + 1, "white_wool"); sc.set(hx, y + 5, hz, f"{col}_wool")
    for dy in range(0, 4):                                                               # striped conical roof
        rr = 7 - dy * 2
        for x in range(cx - rr, cx + rr + 1):
            for z in range(cz - rr, cz + rr + 1):
                if math.hypot(x - cx, z - cz) <= rr + 0.5 and (dy == 3 or math.hypot(x - cx, z - cz) > rr - 1.6):
                    sc.set(x, y + 9 + dy, z, "white_wool" if (x + z) % 2 else f"{COLORS[(x * 3 + z) % 5]}_wool")
    sc.set(cx, y + 13, cz, "gold_block"); sc.set(cx, y + 14, cz, 'lantern ["hanging"=false]')
    for k in range(16):
        a = 2 * math.pi * k / 16; sc.set(round(cx + 7 * math.cos(a)), y + 8, round(cz + 7 * math.sin(a)), 'lantern ["hanging"=true]')

def swing(sc, cx, cz, rng, y=DECK):
    sc.fill(cx - 1, y + 1, cz - 1, cx + 1, y + 22, cz + 1, "white_concrete")
    for k in range(16):
        a = 2 * math.pi * k / 16; col = COLORS[k % len(COLORS)]
        ex, ez = round(cx + 7 * math.cos(a)), round(cz + 7 * math.sin(a))
        sc.set(ex, y + 21, ez, f"{col}_concrete")
        for dy in range(10, 21): sc.set(ex, y + dy, ez, 'chain ["pillar_axis"="y"]')
        sc.set(ex, y + 9, ez, f"{col}_wool"); sc.set(ex, y + 10, ez, stair("spruce", "N") if False else "oak_slab")
        for (dx, dz) in ((1, 0), (-1, 0), (0, 1), (0, -1)): pass
    for dy in (21, 22):
        for x in range(cx - 7, cx + 8):
            for z in range(cz - 7, cz + 8):
                r = math.hypot(x - cx, z - cz)
                if r <= 7.5 and (dy == 22 or r >= 6.4) and (dy == 21 or True): sc.set(x, y + dy, z, "white_wool" if (x + z) % 2 else "red_wool")
    sc.set(cx, y + 23, cz, "gold_block"); sc.fill(cx, y + 24, cz, cx, y + 25, cz, "iron_bars"); sc.set(cx, y + 26, cz, 'lantern ["hanging"=false]')
    sc.fill(cx - 3, y + 1, cz - 3, cx + 3, y + 1, cz + 3, "polished_andesite")

def drop_tower(sc, cx, cz, rng, y=DECK):
    sc.fill(cx - 1, y + 1, cz - 1, cx + 1, y + 36, cz + 1, "gray_concrete")
    for (dx, dz) in ((-2, -2), (2, -2), (-2, 2), (2, 2)): sc.fill(cx + dx, y + 1, cz + dz, cx + dx, y + 36, cz + dz, "light_gray_concrete")
    for yy in range(4, 36, 4):
        for dx in (-2, 2): sc.fill(cx + dx, y + yy, cz - 2, cx + dx, y + yy, cz + 2, "yellow_concrete")
        for dz in (-2, 2): sc.fill(cx - 2, y + yy, cz + dz, cx + 2, y + yy, cz + dz, "yellow_concrete")
    for x in range(cx - 3, cx + 4):                                                      # the gondola ring (parked at the top part way)
        for z in range(cz - 3, cz + 4):
            if max(abs(x - cx), abs(z - cz)) == 3: sc.set(x, y + 20, z, "red_concrete"); sc.set(x, y + 21, z, "iron_bars")
            elif max(abs(x - cx), abs(z - cz)) == 2: sc.set(x, y + 20, z, stair("dark_oak", "N") if False else "dark_oak_slab")
    sc.fill(cx - 3, y + 37, cz - 3, cx + 3, y + 37, cz + 3, "red_concrete"); sc.set(cx, y + 38, cz, "sea_lantern")
    for yy in (8, 16, 24, 32): sc.set(cx - 2, y + yy, cz - 2, "sea_lantern"); sc.set(cx + 2, y + yy, cz + 2, "sea_lantern")
    sc.fill(cx - 4, y + 1, cz - 4, cx + 4, y + 1, cz + 4, "polished_andesite")

def hall(sc, x1, z1, x2, z2, kind, col, y=DECK):
    """enclosed fair hall (bumper cars / arcade): walls, roof, lit neon band, door on the north side (towards the main pier) and south; furnished"""
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            edge = x in (x1, x2) or z in (z1, z2)
            sc.fill(x, y + 1, z, x, y + 6, z, f"{col}_concrete" if edge else "air"); sc.set(x, y + 7, z, "dark_oak_planks"); sc.set(x, y, z, "smooth_stone" if not edge else "stone_bricks")
    for x in range(x1 + 1, x2, 3): sc.fill(x, y + 3, z1, x, y + 4, z1, "sea_lantern"); sc.fill(x, y + 3, z2, x, y + 4, z2, "sea_lantern")
    for x in range(x1 + 2, x2 - 1, 4): sc.set(x, y + 6, (z1 + z2) // 2, 'lantern ["hanging"=true]')
    dx = (x1 + x2) // 2
    for z in (z1, z2): sc.fill(dx - 1, y + 1, z, dx + 1, y + 3, z, "air")
    if kind == "bumper":
        for x in range(x1 + 2, x2 - 1, 3):
            for z in range(z1 + 2, z2 - 1, 3): sc.set(x, y + 1, z, f"{COLORS[(x + z) % 8]}_concrete"); sc.set(x, y + 2, z, "iron_bars")
    else:
        for x in range(x1 + 2, x2 - 1, 3):
            for z in (z1 + 1, z2 - 1): sc.fill(x, y + 1, z, x, y + 2, z, "black_concrete"); sc.set(x, y + 2, z, "sea_lantern")
        for x in range(x1 + 3, x2 - 2, 4): sc.fill(x, y + 1, (z1 + z2) // 2, x, y + 2, (z1 + z2) // 2, "black_concrete"); sc.set(x, y + 3, (z1 + z2) // 2, "redstone_lamp")

# ------------------------------------------------------------------------------------------------------------ coaster
def coaster(sc, data, keep_out, rng):
    pts = data["pts"]; n = len(pts); placed = {}; conflicts = []
    def put(x, y, z, b):
        k = (x, y, z)
        if k in placed: return
        placed[k] = b
    for i in range(0, n):
        x, y, z = pts[i]; a, b = pts[(i - 3) % n], pts[(i + 3) % n]
        tx, tz = b[0] - a[0], b[2] - a[2]; l = math.hypot(tx, tz) or 1; nx, nz = -tz / l, tx / l
        yb = y - 1.0                                                                                                     # rail block top = car origin
        for side in (-1, 1): put(round(x + side * 1.2 * nx), round(yb), round(z + side * 1.2 * nz), "white_concrete")      # rails
        put(round(x), round(yb - 1), round(z), "red_concrete")                                                           # spine beam
        if i % 4 == 0:
            put(round(x + 1.2 * nx), round(yb - 0.0), round(z + 1.2 * nz), "white_concrete")
            put(round(x - 1.2 * nx), round(yb - 0.0), round(z - 1.2 * nz), "white_concrete")
            put(round(x), round(yb), round(z), "iron_block")                                                             # cross tie
        if i % 12 == 0 and i not in range(0, 0): put(round(x + 1.2 * nx), round(yb + 1), round(z + 1.2 * nz), "sea_lantern")
    hits = {}
    for (x, y, z), b in placed.items():
        o = sc.get(x, y, z)
        if o not in ('void', 'minecraft:air', 'minecraft:water'): hits.setdefault(o.replace('minecraft:', ''), []).append((x, y, z))
        sc.set(x, y, z, b)
    print('  track overlaps existing blocks:', {k: (len(v), v[0]) for k, v in hits.items()})
    # supports: every 10 samples a red column from just under the spine down to the sea floor / deck
    sup = set()
    for i in range(0, n, 10):
        x, y, z = pts[i]; xi, zi, yi = round(x), round(z), round(y - 2.6)
        if (xi, zi) in sup: continue
        sup.add((xi, zi))
        base = DECK if (PX1 - 2 <= xi <= PX2 + 2 and DZ1 - 1 <= zi <= DZ2 + 1) or (PIER[0] <= xi <= PIER[1] and PIER[2] <= zi <= PIER[3]) else max(24, floor_y(xi, zi))
        for yy in range(base, yi):
            if sc.get(xi, yy, zi) in ("void", "minecraft:air", "minecraft:water"): sc.set(xi, yy, zi, "red_concrete" if yy % 6 else "white_concrete")
        for sx in (-1, 1):                                                                                                   # a second leg + cross brace every 20
            if i % 20 == 0 and yi - base > 8:
                for yy in range(base, yi - 1, 1):
                    if (yy - base) % 8 == 0: sc.fill(xi - 1, yy, zi, xi + 1, yy, zi, "iron_bars") if (xi, zi) else None
    # clearance check: no track voxel may land in a keep-out box
    for (x, y, z) in placed:
        for (bx1, by1, bz1, bx2, by2, bz2, name) in keep_out:
            if bx1 <= x <= bx2 and by1 <= y <= by2 and bz1 <= z <= bz2: conflicts.append((name, x, y, z))
    return len(placed), conflicts

def station(sc, rng):
    """boarding station over the main pier: raised platform y=70 (block 69) along the track, stairs up from the pier, roof, queue rails"""
    x1, x2, z1, z2 = -72, -46, 124, 133
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            sc.set(x, 69, z, "smooth_stone" if (x + z) % 2 else "polished_andesite")                                    # platform deck y69 (stand 70)
    for x in range(x1, x2 + 1):
        for z in (z1, z2): sc.fill(x, 70, z, x, 71, z, "spruce_fence") if (x % 2) else None
    for x in (x1 + 1, x1 + 8, x1 + 17, x2 - 1):
        for z in (z1, z2): sc.fill(x, 66, z, x, 73, z, "white_concrete")
    for x in range(x1, x2 + 1):                                                                                         # roof
        for z in range(z1 - 1, z2 + 2): sc.set(x, 74, z, "red_wool" if ((x - x1) // 2) % 2 else "white_wool")
    for x in range(x1 + 3, x2, 6): sc.set(x, 73, 128, 'lantern ["hanging"=true]')
    # the track runs at y 70 (rails y69.5); the platform is the strip z 124..126 (north of the track) and 130..133; keep the track corridor z 127..129 free of blocks except the rails (placed later)
    for x in range(x1, x2 + 1):
        for z in (127, 128, 129): sc.set(x, 69, z, "air")
    # stairs from the pier (south side, x -61..-59) up to the platform: 4 steps climbing north from y66 at z137 to y69 at z134, platform edge at z133
    for i in range(4):
        for x in (-61, -60, -59):
            sc.set(x, DECK + 1 + i, 137 - i, stair("spruce", "N")); sc.fill(x, DECK + 1, 137 - i, x, DECK + i, 137 - i, "spruce_planks") if i else None
    for z in range(134, 139):
        for x in (-62, -58): sc.fill(x, DECK + 1, z, x, DECK + 2, z, "spruce_fence") if z >= 138 else None
    for x in (-62, -58):
        for i in range(4): sc.set(x, DECK + 2 + i, 137 - i, "spruce_fence")
    return (x1, x2, z1, z2)

# ------------------------------------------------------------------------------------------------------------ build
def build(out, seed=5):
    rng = random.Random(seed)
    sc = S.Scene(-112, 98, -16, 172, 20, 125)
    # --- shore promenade (land): flatten to DECK, clear above
    import harbor_build as HB
    for x in range(PX1, PX2 + 1):
        for z in range(104, 121):
            e = HB.E(x, z); surf = 63 + max(e, 0)
            if e <= -2: continue
            sc.fill(x, min(surf, DECK) - 4, z, x, DECK - 1, z, "dirt"); sc.fill(x, DECK + 1, z, x, DECK + 14, z, "air")
            sc.set(x, DECK, z, "spruce_planks" if (x // 3 + z // 2) % 2 else "dark_oak_planks")
    # --- decks
    deck(sc, PIER[0], PIER[2], PIER[1], PIER[3], rng)
    deck(sc, PX1, DZ1, PX2, DZ2, rng)
    rail(sc, PX1, DZ1, PX2, DZ2, sides="NWE" if False else "WE", lamp=8)
    rail(sc, PX1, DZ2, PX2, DZ2, sides="S", lamp=8)
    rail(sc, PIER[0], PIER[2] + 1, PIER[1], PIER[3], sides="WE", lamp=6)
    for x in range(PX1, PX2 + 1):                                                                                   # the north edge of the deck stays open except for rails
        if not (PIER[0] <= x <= PIER[1]): sc.set(x, DECK + 1, DZ1, "spruce_fence")
    # --- promenade furniture: lamp posts, benches, kiosks along the north edge
    for x in range(PX1 + 2, PX2, 8):
        sc.fill(x, DECK + 1, 116, x, DECK + 4, 116, "spruce_fence"); sc.set(x, DECK + 5, 116, 'lantern ["hanging"=false]'); sc.set(x + 3, DECK + 1, 117, stair("spruce", "S"))
    kx = PX1 + 2; ki = 0
    while kx + 6 < PX2:
        if not (PIER[0] - 3 <= kx <= PIER[1] + 1): booth(sc, kx, 105, 6, 4, "S", COLORS[ki % 8], ("food", "game", "shop", "treat")[ki % 4]); ki += 1
        kx += 8
    # --- main pier booths (both sides, facing the middle) : booths 5 wide, 4 deep
    bi = 0
    for z in (121, 135):
        booth(sc, PIER[0] + 1, z, 5, 4, "E", COLORS[bi % 10], ("food", "game", "shop", "treat")[bi % 4]); bi += 1
        booth(sc, PIER[1] - 4, z, 5, 4, "W", COLORS[(bi + 4) % 10], ("treat", "shop", "game", "food")[bi % 4]); bi += 1
    # --- the fair deck: rides
    ferris(sc, -88, 146, DECK + 13, 10, rng)
    carousel(sc, -72, 151, rng)
    swing(sc, -55, 152, rng)
    drop_tower(sc, -42, 153, rng)
    hall(sc, -36, 140, -27, 150, "bumper", "yellow")
    hall(sc, -99, 140, -91, 147, "arcade", "purple") if False else None
    # booth rows along the deck's north edge, east and west of the pier
    for i, x in enumerate(range(PX1 + 1, PIER[0] - 6, 7)): booth(sc, x, DZ1 + 1, 6, 4, "S", COLORS[i % 10], ("food", "game", "shop", "treat")[i % 4])
    for i, x in enumerate(range(PIER[1] + 3, PX2 - 12, 7)): booth(sc, x, DZ1 + 1, 6, 4, "S", COLORS[(i + 3) % 10], ("shop", "food", "treat", "game")[i % 4])
    # --- cruise berth quay on the south edge: stone wall + promenade strip, bollards
    for x in range(PX1, PX2 + 1):
        sc.set(x, DECK, DZ2, "stone_bricks"); sc.fill(x, 30, DZ2 + 1, x, DECK, DZ2 + 1, "stone_bricks") if False else None
        if x % 10 == 4: sc.fill(x, DECK + 1, DZ2, x, DECK + 1, DZ2, "cobblestone_wall")
    # --- coaster
    data = CP.build()
    keep = [(-114, 56, 167, -18, 105, 190, "ship berth")]
    cnt, conflicts = coaster(sc, data, keep, rng)
    print("coaster voxels:", cnt, "| keep-out conflicts:", len(conflicts), conflicts[:5])
    st = station(sc, rng)
    # coaster data for the add-on
    js = dict(pts=[[round(p[0], 2), round(p[1], 2), round(p[2], 2)] for p in data["pts"]], v=[round(x, 2) for x in data["v"]], t=[round(x, 2) for x in data["t"]],
              pitch=[round(i[0], 1) for i in data["info"]], yaw=[round(i[1], 1) for i in data["info"]], station=[-72, -46, 124, 133])
    open(os.path.join(out, "coaster_data.js"), "w").write("export const COASTER = " + json.dumps(js, separators=(",", ":")) + ";\n")
    cmds = sc.save(out, "pier")
    print("pieces:", len(cmds), "| ride time %.1f s" % data["t"][-1])
    return sc

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); build(out)
