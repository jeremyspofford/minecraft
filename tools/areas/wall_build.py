#!/usr/bin/env python3
"""The Great Wall on the ridge west of Castle Stormhold, with five watchtowers, and the Jade Garden at its foot: pagoda with a dragon, tea house, koi pond, moon gates, lane to the castle road.
usage: PYTHONPATH=tools/pylibs python3 tools/areas/wall_build.py [preview]   -> out/wall_BP, out/wall_place_cmds.txt, wall_layout.json"""
from kit import *
OUT = HERE + "/out/wall_BP"; shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
g = Ground(HERE + "/data/hmap_wall.txt"); S = Scene(-515, -466, -228, -246, 40, 150); T = Site(S, g, 11); rng = T.rng
MIX = ["stone_bricks"] * 9 + ["cracked_stone_bricks", "mossy_stone_bricks", "andesite", "tuff_bricks"]; LOW = ["cobblestone", "stone_bricks", "mossy_cobblestone", "andesite", "stone_bricks", "polished_andesite"]
def brick(lowpart=False): return rng.choice(LOW if lowpart else MIX)
# ---------------------------------------------------------------- the line of the wall: straight through every tower, curves between
TW = [("Ruin Tower", -452, -499), ("North Tower", -404, -502), ("Eagle Tower", -358, -486), ("Summit Tower", -312, -459), ("Dragon Gate", -270, -435)]           # name, z, x
R = 8; pts = []
for n, z, x in TW: pts += [(x, z - R), (x, z), (x, z + R)]
pts = pts[1:]                                                              # the wall starts at the middle of the Ruin Tower
L = curve(pts, 14); L = line(L, .5); cum = [0]
for a, b in zip(L, L[1:]): cum.append(cum[-1] + math.dist(a, b))
def need(i): x, z = L[i]; return max(g.nat(round(x) + a, round(z) + b) for a in (-3, 0, 3) for b in (-3, 0, 3)) + 5
top = [need(i) for i in range(len(L))]; SL = .42; flat = [[i for i, (x, z) in enumerate(L) if abs(z - tz) <= 8.5] for _, tz, _ in TW]
for _ in range(6):                                                          # never lower than needed, never steeper than SL, level through the towers
    for i in range(1, len(top)): top[i] = max(top[i], top[i - 1] - SL * (cum[i] - cum[i - 1]))
    for i in range(len(top) - 2, -1, -1): top[i] = max(top[i], top[i + 1] - SL * (cum[i + 1] - cum[i]))
    for f in flat: m = math.ceil(max(top[i] for i in f)); [top.__setitem__(i, m) for i in f]
D = {}
for i, (x, z) in enumerate(L):
    for a in range(-10, 11):
        for b in range(-10, 11):
            c = (round(x) + a, round(z) + b); d = math.hypot(c[0] - x, c[1] - z)
            if d <= 9.5 and (c not in D or d < D[c][0]): D[c] = (d, i)
print("wall length", round(cum[-1]), "height of the walk", min(top), max(top), "wall height over ground max", max(round(t - need(i) + 5) for i, t in enumerate(top)))
FL = [round(top[f[0]]) for f in flat]                                       # floor block level in each tower
for (x, z), (d, i) in D.items():
    if z < TW[0][1] - 2: continue
    n = g.nat(x, z); h2 = round(top[i] * 2); h = h2 // 2
    if d > 4.6: S.fill(x, n + 1, z, x, max(n, g.rawtop(x, z)) + 16, z, "air") if d < 8 else None; continue
    for y in range(n - 3, h + 1):
        if d <= 3.6 or y < h - 3: S.set(x, y, z, brick(y < n + 3) if d > 2.2 or y < h else rng.choice(["polished_andesite", "stone_bricks", "stone_bricks", "smooth_stone"]))
    S.fill(x, h + 1, z, x, max(h, g.rawtop(x, z)) + 16, z, "air") if d <= 3.6 else S.fill(x, max(h - 3, n + 1), z, x, max(h, g.rawtop(x, z)) + 16, z, "air")
    T.h[(x, z)] = h
    if d <= 2.7:
        if h2 % 2: S.set(x, h + 1, z, slab("stone_brick"))
    elif d <= 3.6:
        S.fill(x, h + 1, z, x, h + 2, z, brick()); west = (L[min(i + 2, len(L) - 1)][1] - L[max(i - 2, 0)][1]) * (x - L[i][0]) - (L[min(i + 2, len(L) - 1)][0] - L[max(i - 2, 0)][0]) * (z - L[i][1]) < 0
        tooth = int(cum[i] // 2) % 2 == 0
        if west and tooth: S.fill(x, h + 3, z, x, h + 3, z, "stone_bricks"); S.set(x, h + 4, z, slab("stone_brick"))
        elif not west: S.set(x, h + 3, z, slab("stone_brick"))
for i in range(40, len(L) - 30, 26):                                         # lanterns on the inner parapet
    x, z = L[i]; dx, dz = L[i + 2][0] - L[i - 2][0], L[i + 2][1] - L[i - 2][1]; n = math.hypot(dx, dz); px, pz = round(x - dz / n * -3.2), round(z + dx / n * -3.2); c = D.get((px, pz))
    if c and 2.7 < c[0] <= 3.6 and min(abs(pz - t[1]) for t in TW) > 8: h = round(top[c[1]] * 2) // 2; S.set(px, h + 3, pz, "stone_bricks"); S.set(px, h + 4, pz, LANT)
# ---------------------------------------------------------------- watchtowers
def tower(name, tz, tx, f, style):
    H = 7                                                                    # half size
    for x in range(tx - H, tx + H + 1):
        for z in range(tz - H, tz + H + 1):
            n = g.nat(x, z); edge = max(abs(x - tx), abs(z - tz)) == H; S.fill(x, n + 1, z, x, max(f + 1, g.rawtop(x, z)) + 24, z, "air")
            for y in range(n - 3, f): S.set(x, y, z, brick(y < n + 4))
            S.set(x, f, z, "polished_andesite" if (x + z) % 2 else "stone_bricks"); T.h[(x, z)] = f
            if edge:
                for y in range(f + 1, f + 7): S.set(x, y, z, brick())
            S.set(x, f + 7, z, "spruce_planks" if not edge else "polished_andesite")
            if edge: S.fill(x, f + 8, z, x, f + 8, z, brick()); S.set(x, f + 9, z, "stone_bricks" if (x + z) % 4 < 2 else "air")
    for s in (-1, 1):                                                        # arches for the wall walk, windows to the valleys
        if not (name == "Ruin Tower" and s < 0) and not (name == "Dragon Gate" and s > 0):
            S.fill(tx - 1, f + 1, tz + s * H, tx + 1, f + 3, tz + s * H, "air"); S.set(tx, f + 4, tz + s * H, "air")
            for k in (-1, 1): S.set(tx + k, f + 4, tz + s * H, stair("stone_brick", "W" if k < 0 else "E", True))
        for k in (-4, 0, 4):
            if name == "Dragon Gate" and s > 0 and k == 0: continue
            S.fill(tx + s * H, f + 2, tz + k, tx + s * H, f + 3, tz + k, "iron_bars"); S.set(tx + s * H, f + 4, tz + k, "chiseled_stone_bricks")
    for x, z in ((-4, -4), (4, -4), (-4, 4), (4, 4)): S.fill(tx + x, f + 1, tz + z, tx + x, f + 6, tz + z, "stripped_mangrove_log"); S.set(tx + x, f + 4, tz + z - (1 if z > 0 else -1), LANTH) if False else None
    for x, z in ((0, -3), (0, 3)): S.set(tx + x, f + 6, tz + z, LANTH)
    lx, lz = tx + H - 1, tz - H + 1; S.fill(lx, f + 1, lz, lx, f + 7, lz, 'ladder ["facing_direction"=4]')                      # up to the roof deck (the ladder hangs on the east wall)
    S.set(tx - H + 1, f + 1, tz + 5, "barrel"); S.set(tx - H + 1, f + 1, tz + 4, "barrel"); S.set(tx - H + 1, f + 1, tz - 5, "crafting_table"); S.fill(tx - H + 1, f + 1, tz - 1, tx - H + 1, f + 1, tz + 1, "hay_block")
    if style == "pavilion":
        for x, z in ((-4, -4), (4, -4), (-4, 4), (4, 4)): S.fill(tx + x, f + 8, tz + z, tx + x, f + 11, tz + z, "stripped_mangrove_log")
        S.fill(tx - 4, f + 12, tz - 4, tx + 4, f + 12, tz + 4, "dark_oak_planks"); S.fill(tx - 3, f + 12, tz - 3, tx + 3, f + 12, tz + 3, "air"); t = roof(S, tx, tz, 6, 6, f + 13, "deepslate_tile", "gold_block", "deepslate_tiles")
        S.set(tx, f + 11, tz, LANTH); S.fill(tx, f + 12, tz, tx, t - 1, tz, "iron_chain")
    elif style == "beacon":                                                  # signal fire
        S.fill(tx - 1, f + 8, tz - 1, tx + 1, f + 8, tz + 1, "stone_bricks"); S.set(tx, f + 9, tz, "campfire"); S.set(tx, f + 8, tz, "hay_block")
        for x, z in ((-1, -1), (1, 1), (-1, 1), (1, -1)): S.set(tx + x, f + 9, tz + z, "stone_brick_wall")
    elif style == "ruin":                                                    # the old end of the wall has lost its north-west corner
        for x in range(tx - H, tx + H + 1):
            for z in range(tz - H, tz + H + 1):
                k = (x - tx + H) + (z - tz + H)
                if k < 11: y0 = f + 1 + max(0, k - 4) + rng.randint(0, 1); [S.set(x, y, z, "air") for y in range(y0, f + 12)]
                elif rng.random() < .12 and max(abs(x - tx), abs(z - tz)) == H: S.fill(x, f + 8, z, x, f + 9, z, "air")
for (n, z, x), f, s in zip(TW, FL, ("ruin", "beacon", "pavilion", "beacon", "pavilion")): tower(n, z, x, f, s)
# the way down: the Dragon Gate has a lower hall with a door to the valley and a staircase up to the wall walk
gx, gz, gf = TW[4][2], TW[4][1], FL[4]; LF = gf - 10
S.fill(gx - 6, LF + 1, gz - 6, gx + 6, gf - 1, gz + 6, "air")
for x in range(gx - 6, gx + 7):
    for z in range(gz - 6, gz + 7): S.set(x, LF, z, "polished_andesite" if (x + z) % 2 else "stone_bricks"); S.set(x, gf - 1, z, "stone_bricks")
for k in range(1, 11):
    x = gx - 4 + k
    for z in (gz + 5, gz + 6):
        S.fill(x, LF + 1, z, x, LF + k - 1, z, "stone_bricks") if k > 1 else None; S.set(x, LF + k, z, stair("stone_brick", "E") if k < 10 else "polished_andesite"); S.fill(x, LF + k + 1, z, x, gf + 4, z, "air")
    if 5 <= k <= 9: S.set(x, gf + 1, gz + 4, "stone_brick_wall")
S.fill(gx, gf, gz + 5, gx, gf + 4, gz + 6, "air"); S.fill(gx + 4, gf + 1, gz + 4, gx + 4, gf + 6, gz + 4, "stripped_mangrove_log")
for x, z in ((-4, -4), (4, -4), (-4, 2), (4, 2)): S.fill(gx + x, LF + 1, gz + z, gx + x, gf - 2, gz + z, "stripped_mangrove_log")
for x, z in ((0, -3), (0, 1)): S.set(gx + x, gf - 2, gz + z, LANTH)
S.fill(gx + 7, LF + 1, gz - 1, gx + 7, LF + 3, gz + 1, "air"); S.set(gx + 7, LF + 4, gz, "air")
for s in (-1, 1): S.set(gx + 7, LF + 4, gz + s, stair("stone_brick", "N" if s < 0 else "S", True)); S.fill(gx + 8, LF + 1, gz + 2 * s, gx + 8, LF + 4, gz + 2 * s, "red_concrete")
S.fill(gx + 8, LF - 3, gz - 2, gx + 8, LF, gz + 2, "stone_bricks"); S.fill(gx + 8, LF + 1, gz - 1, gx + 8, LF + 3, gz + 1, "air"); [T.h.__setitem__((gx + 8, gz + k), LF) for k in (-1, 0, 1)]
S.fill(gx + 8, LF + 5, gz - 3, gx + 8, LF + 5, gz + 3, "red_concrete"); S.fill(gx + 8, LF + 6, gz - 3, gx + 9, LF + 6, gz + 3, slab("deepslate_tile")); S.fill(gx + 7, gf + 2, gz, gx + 7, gf + 3, gz, "iron_bars")
CX, CZ, G = -378, -312, 71; HX, HZ = 26, 24                                  # Jade Garden: centre, ground level, half size
def lamp(x, y, z): S.set(x, y - 1, z, "stone_bricks"); S.set(x, y, z, "stone_brick_wall"); S.set(x, y + 1, z, "chiseled_stone_bricks"); S.set(x, y + 2, z, LANT)
SURF = (["stone_bricks", "polished_andesite", "cobblestone", "stone_bricks", "gravel"], "stone_brick")
inT = lambda x, z: any(abs(x - t[2]) <= 8 and abs(z - t[1]) <= 8 for t in TW) or (D.get((x, z), (99,))[0] <= 4.6)
LN, LH = T.lane(curve([(gx + 8, gz), (gx + 18, gz + 1), (-404, -266), (-388, -268), (-379, -277), (CX, CZ + HZ + 2)]), 2, SURF, lamp=lamp, y0=LF + .45, y1=G, skip=inT)
# ---------------------------------------------------------------- Jade Garden
def box(x, z): return max(abs(x - CX) - HX - 1, abs(z - CZ) - HZ - 1)
wall_lane = dict(T.h)
T.pad(box, (CX - HX - 8, CZ - HZ - 8, CX + HX + 8, CZ + HZ + 8), G, 6, "grass_block", skip=lambda x, z: box(x, z) > 0 and ((x, z) in wall_lane or g.water(x, z)))
for x in range(-401, -385):                                                  # a small natural lava pool touched the garden's north wall: closed, with grass on top
    for z in range(-348, CZ - HZ): T.column(x, z, 70, "grass_block", clear=3)
def gate_moon(x, z, along):                                                  # round opening in the garden wall
    for a in range(-3, 4):
        for y in range(0, 7):
            r = math.hypot(a, y - 2.6); X, Z = (x + a, z) if along == "x" else (x, z + a)
            if r < 2.9: S.set(X, G + 1 + y, Z, "air")
            elif r < 4.2: S.set(X, G + 1 + y, Z, "polished_andesite")
for a in range(-HX, HX + 1):
    for z in (CZ - HZ, CZ + HZ): S.fill(CX + a, G, z, CX + a, G + 1, z, "stone_bricks"); S.fill(CX + a, G + 2, z, CX + a, G + 4, z, "white_concrete"); S.set(CX + a, G + 5, z, "deepslate_tiles")
for b in range(-HZ, HZ + 1):
    for x in (CX - HX, CX + HX): S.fill(x, G, CZ + b, x, G + 1, CZ + b, "stone_bricks"); S.fill(x, G + 2, CZ + b, x, G + 4, CZ + b, "white_concrete"); S.set(x, G + 5, CZ + b, "deepslate_tiles")
for a in range(-HX, HX + 1):
    for s in (-1, 1): S.set(CX + a, G + 6, CZ + s * HZ, slab("deepslate_tile"))
for b in range(-HZ, HZ + 1):
    for s in (-1, 1): S.set(CX + s * HX, G + 6, CZ + b, slab("deepslate_tile"))
gate_moon(CX + HX, CZ + 14, "z")
# main gate (paifang) in the south wall
S.fill(CX - 4, G + 1, CZ + HZ, CX + 4, G + 6, CZ + HZ, "air")
for x, h in ((-5, 8), (-2, 10), (2, 10), (5, 8)): S.fill(CX + x, G + 1, CZ + HZ, CX + x, G + h, CZ + HZ, "red_concrete"); S.fill(CX + x, G + 1, CZ + HZ - 1, CX + x, G + 1, CZ + HZ + 1, "polished_andesite")
S.fill(CX - 5, G + 6, CZ + HZ, CX + 5, G + 6, CZ + HZ, "red_concrete"); S.fill(CX - 1, G + 7, CZ + HZ, CX + 1, G + 8, CZ + HZ, "gold_block"); S.fill(CX - 4, G + 7, CZ + HZ, CX - 3, G + 7, CZ + HZ, "lapis_block"); S.fill(CX + 3, G + 7, CZ + HZ, CX + 4, G + 7, CZ + HZ, "lapis_block")
S.fill(CX - 2, G + 9, CZ + HZ, CX + 2, G + 9, CZ + HZ, "red_concrete"); roof(S, CX, CZ + HZ, 4, 2, G + 11, "dark_prismarine", "gold_block"); roof(S, CX - 5, CZ + HZ, 2, 2, G + 9, "dark_prismarine", "gold_block", lift=1); roof(S, CX + 5, CZ + HZ, 2, 2, G + 9, "dark_prismarine", "gold_block", lift=1)
for x in (-3, 3): S.set(CX + x, G + 5, CZ + HZ, LANTH)
S.fill(CX - 4, G, CZ + HZ - 1, CX + 4, G, CZ + HZ + 1, "polished_andesite")
# paving: axis to the pagoda, cross path to pond and tea house, east gate
def pave(x1, z1, x2, z2):
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for z in range(min(z1, z2), max(z1, z2) + 1): S.set(x, G, z, "polished_andesite" if (x + z) % 3 else "smooth_stone")
pave(CX - 2, CZ + HZ - 1, CX + 2, CZ + 4); pave(CX - 8, CZ + 8, CX + HX, CZ + 11); pave(CX + HX - 3, CZ + 11, CX + HX, CZ + 15); pave(CX + 8, CZ - 4, CX + 10, CZ + 8)
# ---- pagoda: seven floors, each a little smaller; ladder in the corner of every floor
PX, PZ = CX, CZ - 9; y = G; S.fill(PX - 11, G, PZ - 11, PX + 11, G, PZ + 11, "stone_bricks"); S.fill(PX - 10, G + 1, PZ - 10, PX + 10, G + 1, PZ + 10, "polished_andesite")
for a in range(-2, 3): S.set(PX + a, G + 1, PZ + 11, stair("stone_brick", "N")); S.set(PX + a, G, PZ + 12, "polished_andesite"); S.set(PX + a, G, PZ + 13, "polished_andesite")
y = G + 1; halves = [8, 8, 7, 7, 6, 5, 5]; goals = {}
for k, h in enumerate(halves):
    S.fill(PX - h, y + 1, PZ - h, PX + h, y + 5, PZ + h, "air")
    for a in range(-h, h + 1):
        for s in (-1, 1):
            for X, Z in ((PX + a, PZ + s * h), (PX + s * h, PZ + a)):
                post = abs(a) == h or abs(a) == max(2, h - 4); S.fill(X, y + 1, Z, X, y + 4, Z, "stripped_mangrove_log" if post else "white_concrete"); S.set(X, y + 5, Z, "red_concrete" if a % 2 else "gold_block")
                if not post and abs(a) < max(2, h - 4): S.fill(X, y + 2, Z, X, y + 4, Z, "mangrove_fence" if k else "mangrove_planks")
    S.fill(PX - h + 1, y, PZ - h + 1, PX + h - 1, y, PZ + h - 1, "spruce_planks" if k else "polished_andesite")
    S.fill(PX - 1, y + 1, PZ + h, PX + 1, y + 3, PZ + h, "air") if k == 0 else None
    S.set(PX, y + 5, PZ, LANTH if False else "air")
    top_open = k < len(halves) - 1
    if top_open:                                                             # roof skirt and the next floor
        n = halves[k + 1]; roof(S, PX, PZ, h + 3, h + 3, y + 5, "deepslate_tile", "gold_block", "deepslate_tiles", stop=n + 1); S.fill(PX - n, y + 6, PZ - n, PX + n, y + 6, PZ + n, "spruce_planks"); S.set(PX, y + 5, PZ, LANTH); S.fill(PX - n, y + 5, PZ - n, PX - n, y + 5, PZ - n, "red_concrete")
    goals[f"pagoda floor {k + 1}"] = (PX + 1, y + 1, PZ + 1); y += 6
tip = roof(S, PX, PZ, 8, 8, y - 1, "deepslate_tile", "gold_block", "deepslate_tiles"); S.fill(PX, tip, PZ, PX, tip + 4, PZ, "gold_block"); S.set(PX, tip + 5, PZ, 'lightning_rod'); S.fill(PX - 1, tip + 1, PZ, PX + 1, tip + 1, PZ, "gold_block"); S.fill(PX, tip + 1, PZ - 1, PX, tip + 1, PZ + 1, "gold_block")
y = G + 1
for k in range(len(halves) - 1):                                              # ladders: alternating corners, on a solid post
    h = min(halves[k], halves[k + 1]) - 1; s = 1 if k % 2 else -1; X = PX + s * (h - 1); S.fill(X + s, y + 1, PZ - h, X + s, y + 5, PZ - h, "stripped_mangrove_log"); S.fill(X, y + 1, PZ - h, X, y + 6, PZ - h, 'ladder ["facing_direction"=%d]' % (4 if s > 0 else 5)); S.set(X + s, y + 6, PZ - h, "spruce_planks"); y += 6
S.set(PX - 3, G + 2, PZ - 3, "gold_block"); S.set(PX - 3, G + 3, PZ - 3, LANT); S.set(PX + 3, G + 2, PZ - 3, "gold_block"); S.set(PX + 3, G + 3, PZ - 3, LANT)
# ---- the dragon winds round the pagoda, head at the top looking south
def ball(x, y, z, r, b):
    q = math.ceil(r)
    for a in range(-q, q + 1):
        for c in range(-q, q + 1):
            for e in range(-q, q + 1):
                if a * a + c * c + e * e <= r * r + .3: S.set(round(x) + a, round(y) + c, round(z) + e, b)
N = 620; Y0, Y1 = G + 3, G + 40
for pas in (0, 1):
    for i in range(N + 1):
        t = i / N; a = math.radians(-70 + t * 1060); rad = 14.6 - 3.2 * t; x, z = PX + math.sin(a) * rad, PZ + math.cos(a) * rad; yy = Y0 + (Y1 - Y0) * t + math.sin(t * 26) * .8; r = .8 + 1.35 * min(1, t * 4)
        if pas == 0: ball(x, yy, z, r, "green_concrete" if i % 14 > 4 else "lime_concrete"); S.set(round(x), round(yy - r), round(z), "yellow_concrete")
        elif i % 9 == 0 and t > .06: S.set(round(x), round(yy + r) + 1, round(z), "gold_block")
hx, hz, hy = round(x), round(z), round(yy)                                    # head: snout to the south
for dz in range(-2, 8):
    w = 2 if dz < 3 else 1; S.fill(hx - w, hy, hz + dz, hx + w, hy + (3 if dz < 3 else 1 if dz < 6 else 2), hz + dz, "green_concrete"); S.fill(hx - w, hy - 2, hz + dz, hx + w, hy - 2, hz + dz, "lime_concrete") if dz < 7 else None
S.fill(hx - 2, hy - 1, hz - 2, hx + 2, hy - 1, hz + 1, "green_concrete"); S.fill(hx - 1, hy - 1, hz + 2, hx + 1, hy - 1, hz + 5, "red_concrete"); S.set(hx - 1, hy - 1, hz + 6, "bone_block"); S.set(hx + 1, hy - 1, hz + 6, "bone_block")
for s in (-1, 1):
    S.set(hx + 2 * s, hy + 2, hz + 2, "sea_lantern"); S.set(hx + s, hy + 4, hz + 2, "gold_block"); [S.set(hx + 2 * s, hy + 4 + k, hz - k, "gold_block") for k in range(4)]; S.set(hx + 3 * s, hy + 4, hz, "gold_block"); [S.set(hx + (2 + k) * s, hy + 1 - k // 2, hz + 6 + k // 2, "yellow_concrete") for k in range(4)]
    S.fill(hx + 3 * s, hy - 1, hz - 2, hx + 3 * s, hy + 2, hz - 2, "gold_block")
# ---- koi pond with the red bridge
wx, wz = CX - 16, CZ + 10
for x in range(wx - 8, wx + 8):
    for z in range(wz - 11, wz + 11):
        r = math.hypot((x - wx) / 7.6, (z - wz) / 10.4) + .07 * math.sin(x * 1.3 + z * .7)
        if r < 1: S.fill(x, G - 4, z, x, G - 3, z, "stone"); S.set(x, G - 2, z, "sand" if r < .8 else "gravel"); S.fill(x, G - 1, z, x, G, z, "water"); S.set(x, G + 1, z, "waterlily" if rng.random() < .07 else "air")
        elif r < 1.18: S.set(x, G, z, rng.choice(["mossy_cobblestone", "stone", "andesite", "moss_block"]))
for k in range(-9, 10):                                                       # arched bridge from east to west, half steps
    h2 = round(6 * math.cos(k / 9 * math.pi / 2)); h = h2 // 2
    for w in (-1, 0, 1):
        for q in range(0, h + 1): S.set(wx + k, G + q, wz + w, "red_concrete") if q >= h - 1 and (abs(k) < 8 or q > 0) else None
        S.set(wx + k, G + h, wz + w, "mangrove_planks"); S.set(wx + k, G + h + 1, wz + w, slab("mangrove") if h2 % 2 else "air")
    for w in (-2, 2): S.set(wx + k, G + h, wz + w, "red_concrete"); S.set(wx + k, G + h + 1, wz + w, "mangrove_fence"); S.set(wx + k, G + h + 2, wz + w, "mangrove_fence" if k % 4 else LANT) if k % 4 == 0 else None
pave(CX - 8, CZ + 9, wx + 10, CZ + 11)
# ---- tea house in the east
tx, tz = CX + 16, CZ - 2
S.fill(tx - 7, G, tz - 6, tx + 7, G, tz + 6, "stone_bricks"); S.fill(tx - 6, G + 1, tz - 5, tx + 6, G + 1, tz + 5, "spruce_planks"); S.fill(tx - 5, G + 1, tz - 4, tx + 5, G + 1, tz + 4, "bamboo_planks")
for x in range(-6, 7):
    for z in range(-5, 6):
        if abs(x) == 6 or abs(z) == 5:
            post = (abs(x) == 6 and abs(z) in (5, 2)) or (abs(z) == 5 and abs(x) in (6, 2)); S.fill(tx + x, G + 2, tz + z, tx + x, G + 5, tz + z, "dark_oak_log" if post else "white_concrete"); S.set(tx + x, G + 6, tz + z, "dark_oak_planks")
            if not post and (abs(x) in (3, 4, 5) or abs(z) in (3, 4, 0)): S.fill(tx + x, G + 3, tz + z, tx + x, G + 4, tz + z, "white_stained_glass_pane" if False else "birch_fence")
S.fill(tx - 1, G + 2, tz + 5, tx + 1, G + 4, tz + 5, "air"); [S.set(tx + a, G + 1, tz + 6, stair("spruce", "N")) for a in (-1, 0, 1)]; pave(tx - 1, tz + 7, tx + 1, CZ + 8)
roof(S, tx, tz, 9, 8, G + 7, "dark_prismarine", "gold_block"); S.fill(tx - 5, G + 6, tz - 4, tx + 5, G + 6, tz + 4, "spruce_planks")
for x in (-3, 3):
    S.fill(tx + x - 1, G + 2, tz - 1, tx + x + 1, G + 2, tz, slab("dark_oak")); [S.set(tx + x + a, G + 2, tz + b, "red_carpet") for a in (-1, 0, 1) for b in (-2, 1)]; S.set(tx + x, G + 5, tz, LANTH)
S.fill(tx - 4, G + 2, tz - 4, tx + 4, G + 2, tz - 4, "bookshelf"); S.set(tx, G + 2, tz - 4, "gold_block"); S.set(tx, G + 3, tz - 4, "flowering_azalea"); S.set(tx - 5, G + 2, tz + 3, "cauldron")
# ---- stone garden, cherry trees, bamboo, lamps
for x in range(CX + 8, CX + 21):
    for z in range(CZ + 14, CZ + 22): S.set(x, G, z, "white_concrete_powder" if (z - CZ) % 2 else "sand")
for x, z, h in ((11, 16, 2), (15, 19, 3), (18, 16, 1)):
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            if abs(a) + abs(b) < 2: S.fill(CX + x + a, G + 1, CZ + z + b, CX + x + a, G + (h if a == b == 0 else max(1, h - 1)), CZ + z + b, rng.choice(["andesite", "mossy_cobblestone", "stone"]))
def cherry(x, z, h=6):
    S.fill(x, G + 1, z, x, G + h, z, "cherry_log"); lean = rng.choice((-1, 1)); S.set(x + lean, G + h - 1, z, "cherry_log")
    for a in range(-4, 5):
        for b in range(-4, 5):
            for c in range(-1, 4):
                r = math.sqrt(a * a + b * b + (c * 1.7) ** 2)
                if r < 4.1 and rng.random() < .93 and air(S.get(x + a, G + h + c, z + b)): S.set(x + a, G + h + c, z + b, 'cherry_leaves ["persistent_bit"=true]')
            if math.hypot(a, b) < 4 and rng.random() < .4 and S.get(x + a, G, z + b).endswith("grass_block") and air(S.get(x + a, G + 1, z + b)): S.set(x + a, G + 1, z + b, "pink_petals")
for x, z in ((-7, 19), (7, 19), (-21, -18), (-18, -7), (21, -19), (21, 4), (-22, 21)): cherry(CX + x, CZ + z, 5 + rng.randint(0, 2))
for x in range(CX + 14, CX + 25):
    for z in range(CZ - 23, CZ - 12):
        if air(S.get(x, G + 1, z)) and rng.random() < .22: S.set(x, G, z, "podzol"); S.fill(x, G + 1, z, x, G + rng.randint(5, 9), z, 'bamboo ["bamboo_leaf_size"="small_leaves","bamboo_stalk_thickness"="thick"]')
for x, z in ((-4, 14), (4, 14), (-4, 6), (4, 6), (-9, 7), (13, 12), (22, 12), (7, -2)): lamp(CX + x, G + 1, CZ + z)
for s in (-1, 1):                                                             # stone lions at the gate
    X, Z = CX + 7 * s, CZ + HZ + 2; S.set(X, G, Z, "stone_bricks"); S.set(X, G + 1, Z, "chiseled_stone_bricks"); S.set(X, G + 2, Z, "polished_andesite"); S.set(X, G + 3, Z, 'carved_pumpkin ["minecraft:cardinal_direction"="south"]') if False else S.set(X, G + 3, Z, "chiseled_quartz_block"); S.set(X, G + 2, Z - 1, stair("andesite", "S"))
# ---- lane from the garden to the castle road
inG = lambda x, z: box(x, z) <= 0 or any(abs(x - CX) <= 4 and CZ + HZ < z < CZ + HZ + 3 for _ in (0,))
T.lane(curve([(CX + 1, CZ + HZ + 3), (CX + 14, CZ + HZ + 7), (-340, -283), (-318, -282), (-296, -284), (-272, -287), (-243, -287)]), 1, SURF, lamp=lamp, y0=G, skip=inG, side=4, every=16)
cmds = S.save(OUT, "gwall"); os.replace(OUT + "/place_cmds.txt", HERE + "/out/wall_place_cmds.txt"); pack(OUT, "Great Wall pieces", "e07d5a36-1c4b-4b92-9d3e-64a8f0c7b1")
for (n, z, x), f in zip(TW, FL): goals[n] = (x, f + 1, z + 1)
goals.update({"garden gate": (CX, G + 1, CZ + HZ + 2), "tea house": (tx, G + 2, tz + 2), "bridge": (wx, G + 4, wz), "east moon gate": (CX + HX, G + 1, CZ + 14), "castle road": (-246, T.gy(-246, -287) + (2 if "slab" in S.get(-246, T.gy(-246, -287) + 1, -287) else 1), -287)})
json.dump({"goals": goals, "floors": FL, "garden": [CX, G, CZ, HX, HZ], "protect": [[CX - 30, 55, CZ - 28, CX + 30, 150, CZ + 28]] + [[-512, 60, -462, -425, 150, -258]]}, open(HERE + "/wall_layout.json", "w"))
lad = {n: p for n, p in goals.items() if "floor" in n and not n.endswith(" 1")}; seen = walkcheck(S, T, (CX, G + 1, CZ + HZ + 4), {n: p for n, p in goals.items() if n not in lad})
topmap(S, HERE + "/out/wall_top.json")
if len(sys.argv) > 1:
    import castle_preview as cp
    cp.COL.update({"green_concrete": (60, 130, 50), "lime": (120, 200, 60), "red_concrete": (190, 40, 36), "mangrove": (150, 46, 40), "dark_prismarine": (50, 110, 96), "white_concrete": (236, 236, 232), "cherry_leaves": (240, 170, 200), "bamboo": (120, 160, 50), "polished_andesite": (150, 150, 152), "pink": (240, 170, 200)})
    for nm, cx, cz, gg, r, s in (("garden", CX, CZ, G, 36, 7), ("ridge", -468, -330, 88, 70, 4)):
        os.makedirs(HERE + f"/out/pv_{nm}", exist_ok=True); cp.render(S, cx, cz, gg, HERE + f"/out/pv_{nm}", R=r, s=s)
if os.environ.get("DBG"):
    for i, (x, z) in enumerate(LN):
        x, z = round(x), round(z); r = [q for q in seen if q[0] == x and q[2] == z]; print(i, x, z, round(LH[i], 2), T.h.get((x, z)), [S.get(x, y, z).split(":")[-1].split(" ")[0] for y in range(T.h.get((x, z), 60), T.h.get((x, z), 60) + 4)], r)
    for z in range(gz - 2, gz + 8): print(z, [(x - gx, [S.get(x, y, z).split(":")[-1].split(" ")[0][:14] for y in range(LF, LF + 4)]) for x in (gx + 8, gx + 7, gx + 6)])
    for k in range(0, 12): print("step", k, [S.get(gx - 4 + k, LF + k + d, gz + 5).split(":")[-1].split(" ")[0][:16] for d in range(-1, 4)], [q for q in seen if q[0] == gx - 4 + k and q[2] == gz + 5])
    print("east half", sorted(q for q in seen if abs(q[0] - gx - 8) < 3 and abs(q[2] - gz) < 4)); print("inside", sorted(q for q in seen if abs(q[0] - gx) < 6 and abs(q[2] - gz) < 6)[:6]); print("doorcol", [(x - gx, S.get(x, LF, gz), S.get(x, LF + 1, gz), T.h.get((x, gz)), S.get(x, LF + 2, gz)) for x in range(gx + 5, gx + 12)])
