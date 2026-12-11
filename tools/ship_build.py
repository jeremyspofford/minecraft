#!/usr/bin/env python3
"""MS Atlantis Star - a walkable cruise ship (88 long, 19 wide, 6 deck levels, two funnels) built in a local frame (x 0 stern .. 87 bow, z 0 port .. 18 starboard, ly 0 = keel; world y = 57 + ly,
sea level = ly 5, deck 1 floor block = ly 7 = world y64).  The ship moves by block shifting (see ship.js): this script writes
  ship_full_<o>   the whole ship for orientation o (0 bow +x, 1 bow +z, 2 bow -x, 3 bow -z), loaded around the ship's centre cell
  ship_clear_<o>  the same footprint as background (water below y63, air above) - used before a turn / re-render
  ship_d_<o>_<f>/<b>  1-block shift deltas along the bow axis (f = forward, b = backward): only the cells that change
  ship_meta.json  offsets of every structure relative to the centre cell, door positions, bbox
usage: ship_build.py <outdir>"""
import math, os, sys, json, re, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import scene as S
from mcstruct import Struct

L, W, CZ = 88, 19, 9
YW = 57                                    # world y of ly 0
SEA_LY = 5                                 # top water layer (world y62)
D = [7, 11, 15, 19, 23, 27]                # deck floor block levels D1..D6
CEN = (44, 9)                              # rotation / reference cell
DOORS = [(44, 0), (44, 18)]                # side doors (x, z) on deck 1 (3 wide: x 43..45)

class Grid:
    def __init__(self): self.c = {}
    def set(self, x, y, z, b): self.c[(x, y, z)] = b
    def fill(self, x1, y1, z1, x2, y2, z2, b):
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for y in range(min(y1, y2), max(y1, y2) + 1):
                for z in range(min(z1, z2), max(z1, z2) + 1): self.c[(x, y, z)] = b
    def get(self, x, y, z): return self.c.get((x, y, z), "void")

def stair(mat, asc, top=False):
    d = {"E": 0, "W": 1, "S": 2, "N": 3}[asc]
    return f'{mat}_stairs ["weirdo_direction"={d},"upside_down_bit"={"true" if top else "false"}]'
def slab(mat, top=False): return f'{mat}_slab ["minecraft:vertical_half"="{"top" if top else "bottom"}"]'

# ------------------------------------------------------------------------------------------------ hull outline
def hw(x, ly):
    if x < 18: h = 9 * math.sqrt(max(0.0, 1 - ((18 - x) / 20.0) ** 2))
    elif x <= 62: h = 9.0
    else: h = 9 * (1 - ((x - 62) / 25.5) ** 1.6)
    if ly < SEA_LY + 1: h -= max(0, SEA_LY - ly) * 0.55
    return max(h, 0.4)
def inside(x, z, ly=10): return 0 <= x < L and abs(z - CZ) <= round(hw(x, ly))
def edge(x, z, ly=10):
    if not inside(x, z, ly): return False
    return any(not inside(x + a, z + b, ly) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))

def lights(g, x, z, ly): g.set(x, ly, z, 'lantern ["hanging"=true]')

# ------------------------------------------------------------------------------------------------ the ship
def build():
    g = Grid(); rng = random.Random(3)
    # ---- hull: solid below the tank top (ly 0..6), plating colours
    for x in range(L):
        for ly in range(0, 7):
            h = round(hw(x, ly))
            for z in range(CZ - h, CZ + h + 1):
                col = "red_concrete" if ly <= 3 else ("black_concrete" if ly <= 5 else "white_concrete")
                g.set(x, ly, z, col)
    # ---- decks D1..D3 (enclosed hull decks, ly 7..18): floors, ceilings, outer walls with window bands
    for k in range(3):
        f = D[k]
        for x in range(L):
            for z in range(CZ - round(hw(x, f + 2)), CZ + round(hw(x, f + 2)) + 1):
                e = edge(x, z, f + 2)
                g.set(x, f, z, "smooth_quartz" if not e else "white_concrete")
                for ly in range(f + 1, f + 4):
                    if e:
                        win = ly in (f + 2, f + 3) and (x % 4 != 0) and 3 < x < L - 6
                        g.set(x, ly, z, ("light_blue_stained_glass" if win else "white_concrete"))
                    else: g.set(x, ly, z, "air")
        for x in range(L):
            for z in range(CZ - round(hw(x, f + 4)), CZ + round(hw(x, f + 4)) + 1):
                g.set(x, f + 4, z, "white_concrete" if k < 2 else g.get(x, f + 4, z))      # next floor / ceiling (deck 4 floor is written below)
    # deck 4 floor (open promenade/pool deck) = ly 19
    for x in range(L):
        for z in range(CZ - round(hw(x, 20)), CZ + round(hw(x, 20)) + 1):
            e = edge(x, z, 20)
            g.set(x, D[3], z, "smooth_quartz" if not e else "white_concrete")
            g.set(x, D[3] + 1, z, "air"); g.set(x, D[3] + 2, z, "air"); g.set(x, D[3] + 3, z, "air")
            if e:
                g.set(x, D[3] + 1, z, "white_concrete"); g.set(x, D[3] + 2, z, "iron_bars" if x % 2 else "air")           # bulwark + railing
    # ---- side doors on deck 1 (x 43..45, both sides)
    for (dx, dz) in DOORS:
        zz = dz
        for x in (43, 44, 45):
            for ly in (D[0] + 1, D[0] + 2, D[0] + 3): g.set(x, ly, zz, "air")
            g.set(x, D[0] + 4, zz, "gold_block")
        g.set(42, D[0] + 1, zz, "sea_lantern"); g.set(46, D[0] + 1, zz, "sea_lantern")
    # ---- interior partitions / rooms --------------------------------------------------------------------------------
    f1, f2, f3 = D[0], D[1], D[2]
    # D1: lobby atrium x 36..52, restaurant aft x 19..35, theatre fore x 53..65, towers at x 12..18 and 66..72
    for x in range(36, 53):                                                                    # atrium void in decks 2 and 3 (x 38..50, z 4..14), balcony around it
        pass
    for x in range(38, 51):
        for z in range(4, 15):
            for f in (f2, f3): g.set(x, f, z, "air")
    for x in range(37, 52):
        for z in (3, 15):
            for f in (f2, f3): g.set(x, f + 1, z, "iron_bars"); g.set(x, f + 2, z, "air") if False else None
    for z in range(3, 16):
        for x in (37, 51):
            for f in (f2, f3): g.set(x, f + 1, z, "iron_bars")
    # skylight over the atrium (glass in the deck-4 floor)
    for x in range(40, 49):
        for z in range(5, 14): g.set(x, D[3], z, "glass")
    # atrium furnishings (deck 1 floor): fountain, benches, planters, chandelier
    for x in range(42, 47):
        for z in range(7, 12):
            r = max(abs(x - 44), abs(z - 9))
            if r == 2: g.set(x, f1 + 1, z, "quartz_slab"); g.set(x, f1, z, "smooth_quartz")
            elif r < 2: g.set(x, f1, z, "light_blue_concrete"); g.set(x, f1 + 1, z, "water")
    g.fill(44, f1 + 1, 9, 44, f1 + 3, 9, "gold_block"); g.set(44, f1 + 4, 9, "water") if False else None
    for x in (40, 48):
        for z in (5, 13): g.fill(x, f1 + 1, z, x, f1 + 2, z, "birch_planks"); g.set(x, f1 + 3, z, 'jungle_leaves ["persistent_bit"=true]'); g.fill(x - 1, f1 + 3, z - 1, x + 1, f1 + 3, z + 1, 'jungle_leaves ["persistent_bit"=true]')
    for x in (41, 47):
        for z in (7, 11): g.set(x, f1 + 1, z, stair("quartz", "E" if x < 44 else "W"))
    for (x, z) in ((41, 6), (47, 6), (41, 12), (47, 12), (44, 5), (44, 13)): g.fill(x, f3 + 4, z, x, f3 + 4, z, "air"); lights(g, x, z, f3 + 3)
    for x in range(40, 49, 4):
        for z in (6, 12): g.set(x, f3 + 3, z, 'lantern ["hanging"=true]')
    # D1 aft: restaurant x 19..35 (tables), bar counter; D1 fore: theatre x 53..65 (rows of seats, stage)
    for x in range(21, 34, 4):
        for z in (4, 8, 12, 14) if False else (4, 8, 12):
            g.set(x, f1 + 1, z, "dark_oak_fence"); g.set(x, f1 + 2, z, "dark_oak_pressure_plate"); g.set(x + 1, f1 + 1, z, stair("dark_oak", "W")); g.set(x - 1, f1 + 1, z, stair("dark_oak", "E"))
    for x in range(20, 35, 4): lights(g, x, 6, f1 + 3); lights(g, x, 12, f1 + 3)
    g.fill(33, f1 + 1, 3, 33, f1 + 1, 15, "spruce_planks"); g.fill(34, f1 + 1, 3, 34, f1 + 2, 15, "bookshelf")       # buffet / back bar
    for x in range(54, 62):                                                                                         # theatre seats (red wool rows) and the stage
        if x % 2 == 0:
            for z in range(4, 15): g.set(x, f1 + 1, z, stair("red_nether_brick" if False else "brick", "E"))
    g.fill(62, f1 + 1, 3, 65, f1 + 1, 15, "dark_oak_planks"); g.fill(65, f1 + 1, 3, 65, f1 + 3, 15, "red_wool")
    for z in (5, 9, 13): lights(g, 58, z, f1 + 3)
    for z in range(3, 16): g.set(53, f1 + 1, z, "red_wool") if z in (3, 15) else None
    # walls between the zones with doorways (z 8..10) on every deck: aft block / atrium / fore block
    for f in (f1, f2, f3):
        for (xw, gap) in ((36, (7, 11)), (52, (7, 11))):
            for z in range(1, 18):
                if inside(xw, z, f + 2) and f != f2 and f != f3: pass
    # cabins on D2 and D3: aft block x 19..35, fore block x 53..65; corridor z 8..10; cabins z 1..7 / 11..17 (4 long each, windows outside)
    for f in (f2, f3):
        for (xa, xb) in ((19, 35), (53, 65)):
            for x in range(xa, xb + 1):
                for z in (7, 11): g.fill(x, f + 1, z, x, f + 3, z, "white_concrete")                                 # corridor walls
                for z in (8, 9, 10): g.set(x, f, z, "red_carpet" if False else "smooth_quartz")
            for x in range(xa, xb + 1, 4):                                                                              # cabin partitions
                for z in list(range(1, 7)) + list(range(12, 18)):
                    if inside(x, z, f + 2) and not edge(x, z, f + 2): g.fill(x, f + 1, z, x, f + 3, z, "birch_planks")
            for x in range(xa, xb - 2, 4):
                for (zs, zd, zdoor) in ((1, 1, 7), (17, -1, 11)):
                    xc = x + 2
                    g.fill(xc, f + 1, zdoor, xc, f + 2, zdoor, "air")                                                     # doorway into the cabin
                    g.set(xc, f + 3, zdoor, "spruce_planks")
                    zb = 2 if zd > 0 else 16
                    g.fill(x + 1, f + 1, zb, x + 3, f + 1, zb, "white_wool") if (x + 1) < 100 else None                   # bed head
                    g.set(x + 1, f + 1, zb + zd, "white_wool"); g.set(x + 1, f + 1, zb + 2 * zd, "red_wool") if False else None
                    g.set(x + 2, f + 1, zb + 3 * zd, "red_wool") if False else None
                    lights(g, x + 2, zb + 2 * zd, f + 3)
            for x in range(xa + 2, xb, 6): lights(g, x, 9, f + 3)
    # doors on D2/D3 corridors out of the atrium ends are the open ends of the corridors (x=35/36 and 52/53)
    # ---- stair towers --------------------------------------------------------------------------------------
    def tower(a, b, top_k):
        """flights from D1 up to D(top_k+1): lane 1 (z b..b+1) ascends +x, lane 2 (z b+3..b+4) ascends -x; walls around, doorways at the landings"""
        for x in range(a - 2, a + 7):
            for z in range(b - 1, b + 6):
                if not inside(x, z, 12): continue
                wall = x in (a - 2, a + 6) or z in (b - 1, b + 5)
                for k in range(top_k + 1):
                    f = D[k]
                    if wall: g.fill(x, f + 1, z, x, f + 3, z, "white_concrete")
                    else:
                        for ly in (f + 1, f + 2, f + 3): g.set(x, ly, z, "air")
                        g.set(x, f, z, "smooth_quartz")
        for k in range(top_k):
            f = D[k]; lane = k % 2
            zs = (b, b + 1) if lane == 0 else (b + 3, b + 4)
            for i in range(4):
                x = a + i if lane == 0 else a + 3 - i
                for z in zs:
                    for ly in range(f + 1 + i, f + 1 + i + 4): g.set(x, ly, z, "air")
                    g.set(x, f + 1 + i, z, stair("quartz", "E" if lane == 0 else "W"))
            fn = D[k + 1]
            for x in range(a, a + 4):                                                                                 # opening in the next floor over the flight (keep the top stair)
                for z in zs:
                    if x != (a + 3 if lane == 0 else a):
                        for ly in range(fn, fn + 3): g.set(x, ly, z, "air")
            xt = a + 4 if lane == 0 else a - 1
            for z in zs: g.set(xt, fn, z, "smooth_quartz")
            # doorways in the tower walls at the next level's landing side
            xw = a + 6 if lane == 0 else a - 2
            for z in range(b + 1, b + 4):
                for ly in (fn + 1, fn + 2): g.set(xw, ly, z, "air")
            lights(g, a + 2, b + 2, fn + 3)
        for z in range(b + 1, b + 4):                                                                                  # deck 1 doorways
            for ly in (D[0] + 1, D[0] + 2): g.set(a + 6, ly, z, "air"); g.set(a - 2, ly, z, "air")
        for z in (b + 2,):                                                                                             # connect lanes on every landing (floor gap row b+2 is floor)
            pass
    # ---- deck 4 (open): pool, loungers, bar, lifeboats, aft buffet house, forward lounge, deck chairs
    f4 = D[3]
    for x in range(52, 63):
        for z in range(5, 14):
            if x in (52, 62) or z in (5, 13): g.set(x, f4 + 1, z, "smooth_quartz")                                       # pool rim
            else: g.set(x, f4 + 1, z, "water"); g.set(x, f4, z, "light_blue_concrete")
    for z in (3, 15):
        for x in range(54, 71, 2): g.set(x, f4 + 1, z, stair("birch", "E"))
    for x in range(26, 34, 2):
        for z in (4, 14): g.set(x, f4 + 1, z, "white_wool"); g.set(x + 1, f4 + 1, z, "light_blue_wool")
    for (x, z) in ((40, 9), (46, 9)):                                                                                    # bar + hot tubs
        g.fill(x - 1, f4 + 1, z - 1, x + 1, f4 + 1, z + 1, "light_blue_concrete"); g.fill(x - 1, f4 + 2, z - 1, x + 1, f4 + 2, z + 1, "water") if False else None
        g.fill(x, f4 + 1, z, x, f4 + 1, z, "water")
    for x in range(8, 31):                                                                                                # lifeboats (orange) on both sides
        pass
    for z in (1, 17):
        for x0 in (22, 30, 58, 66):
            if inside(x0, z, 20):
                g.fill(x0, f4 + 1, z, x0 + 5, f4 + 1, z, "orange_concrete"); g.fill(x0 + 1, f4 + 2, z, x0 + 4, f4 + 2, z, "white_concrete")
    # aft buffet house x 8..21 on deck 4 (enclosed, 4 high) and forward lounge x 70..79
    for (xa, xb, ins) in ((8, 20, 3), (70, 78, 3)):
        for x in range(xa, xb + 1):
            for z in range(CZ - round(hw(x, 22)) + 1, CZ + round(hw(x, 22))):
                e = x in (xa, xb) or z in (CZ - round(hw(x, 22)) + 1, CZ + round(hw(x, 22)) - 1)
                for ly in (f4 + 1, f4 + 2, f4 + 3): g.set(x, ly, z, ("light_blue_stained_glass" if (ly == f4 + 2 and (x + z) % 2 == 0) else "white_concrete") if e else "air")
                g.set(x, f4 + 4, z, "white_concrete")
    for x in (9, 13, 17): lights(g, x, 8, f4 + 3); lights(g, x, 10, f4 + 3)
    for x in (71, 75): lights(g, x, 8, f4 + 3)
    # doorways to the open deck from the houses (west of the aft house is the tower: handled by the tower; aft house east door; fore lounge west door)
    for z in (8, 9, 10):
        for ly in (f4 + 1, f4 + 2): g.set(20, ly, z, "air"); g.set(78, ly, z, "air")
    # ---- deck 5 / 6: bridge house (x 60..72), aft housing with the funnels, bridge roof, mast
    f5, f6 = D[4], D[5]
    for x in range(60, 73):
        for z in range(CZ - 5, CZ + 6):
            e = x in (60, 72) or z in (CZ - 5, CZ + 5)
            g.set(x, f5, z, "white_concrete")
            for ly in (f5 + 1, f5 + 2, f5 + 3): g.set(x, ly, z, ("light_blue_stained_glass" if (ly in (f5 + 1, f5 + 2) and x >= 70) or (ly == f5 + 2 and (x + z) % 2) else "white_concrete") if e else "air")
            g.set(x, f5 + 4, z, "white_concrete")
    for z in (CZ - 1, CZ, CZ + 1):                                                                                      # bridge console and chairs
        g.set(71, f5 + 1, z, "black_concrete"); g.set(71, f5 + 2, z, "sea_lantern" if z == CZ else "redstone_lamp")
    g.set(66, f5 + 1, CZ, stair("dark_oak", "E")); g.set(66, f5 + 1, CZ + 2, stair("dark_oak", "E"))
    lights(g, 64, CZ, f5 + 3); lights(g, 68, CZ, f5 + 3)
    for x in range(66, 70):
        for z in (CZ - 5, CZ + 5): g.fill(x, f5 + 1, z, x, f5 + 2, z, "air")                                           # bridge wing doors
    for (xa, xb) in ((8, 26),):                                                                                         # aft housing: observation lounge
        for x in range(xa, xb + 1):
            for z in range(CZ - 5, CZ + 6):
                e = x in (xa, xb) or z in (CZ - 5, CZ + 5)
                g.set(x, f5, z, "white_concrete")
                for ly in (f5 + 1, f5 + 2, f5 + 3): g.set(x, ly, z, ("light_blue_stained_glass" if ly == f5 + 2 else "white_concrete") if e else "air")
                g.set(x, f5 + 4, z, "white_concrete")
    for z in (CZ - 1, CZ, CZ + 1):
        for ly in (f5 + 1, f5 + 2): g.set(xb if False else 26, ly, z, "air")
    for x in (10, 14, 18, 22): lights(g, x, CZ - 2, f5 + 3); lights(g, x, CZ + 2, f5 + 3)
    for x in range(10, 25, 4):
        for z in (CZ - 3, CZ + 3): g.set(x, f5 + 1, z, stair("birch", "S" if z < CZ else "N"))
    # tower tops: deck 5 reached by the fore tower; aft tower serves deck 4 and the aft housing via the stairs above (extend aft tower to D5)
    # funnels (two, x 14..19 and x 21..26?) -> rising from the aft housing roof (ly 31) to ly 42
    for (xa, xb) in ((12, 17), (19, 24)):
        for ly in range(f5 + 5, 43):
            for x in range(xa, xb + 1):
                for z in range(CZ - 3, CZ + 4):
                    e = x in (xa, xb) or z in (CZ - 3, CZ + 3)
                    if not (abs(x - (xa + xb) / 2) > 2.0 and abs(z - CZ) > 2.5) and e:
                        g.set(x, ly, z, "light_blue_concrete" if ly < 39 else ("white_concrete" if ly == 39 else "black_concrete"))
            if ly >= 40:
                for x in range(xa + 1, xb):
                    for z in range(CZ - 2, CZ + 3): g.set(x, ly, z, "black_concrete")
    # mast + radar on the bridge house roof
    g.fill(66, f5 + 5, CZ, 66, f5 + 14, CZ, "iron_bars"); g.fill(64, f5 + 12, CZ, 68, f5 + 12, CZ, "iron_bars"); g.set(66, f5 + 15, CZ, "sea_lantern")
    # navigation lights: red port, green starboard
    g.set(66, f5 + 5, CZ - 5, "redstone_lamp"); g.set(66, f5 + 5, CZ + 5, "lime_concrete")
    # name board on the bow (white letters are not possible without signs: a blue band with gold studs)
    for x in range(30, 60, 3):
        for z in (0, 18): g.set(x, D[0] + 3, z, "blue_concrete") if inside(x, z, 10) else None
    # main roof surfaces over D1..D3 end bows (deck 4 floor already), mooring bits
    for z in (CZ - 1, CZ + 1): g.set(84, D[3] + 1, z, "iron_bars") if inside(84, z, 20) else None
    tower(12, 7, 4); tower(66, 7, 4)                                                                                   # aft + fore tower: D1..D5 (built last: they overwrite what they cross)
    # hanging lanterns need support at the moment they are placed (a shifting ship places cells in index order) -> use flush sea lanterns in the ceiling instead
    for (x, y, z), b in list(g.c.items()):
        if b.startswith("lantern") and "hanging\"=true" in b:
            g.c[(x, y, z)] = "air"; g.c[(x, y + 1, z)] = "sea_lantern"
        elif b.startswith("lantern"): g.c[(x, y, z)] = "sea_lantern"
    return g

# ------------------------------------------------------------------------------------------------ orientation + structures
FACE = {"E": "S", "S": "W", "W": "N", "N": "E"}
def rot_state(b, o):
    for _ in range(o):
        m = re.search(r'weirdo_direction"=(\d)', b)
        if m:
            d = {0: 2, 2: 1, 1: 3, 3: 0}[int(m.group(1))]; b = b.replace(m.group(0), f'weirdo_direction"={d}')          # E->S->W->N
        m = re.search(r'facing_direction"=(\d)', b)
        if m and "button" not in b and "lever" not in b:
            d = {2: 5, 5: 3, 3: 4, 4: 2}[int(m.group(1))]; b = b.replace(m.group(0), f'facing_direction"={d}')
    return b

def world_off(x, z, o):                     # local cell -> offset from the centre cell, world axes
    dx, dz = x - CEN[0], z - CEN[1]
    return [(dx, dz), (-dz, dx), (-dx, -dz), (dz, -dx)][o]

def bg(wy): return "water" if wy <= 62 else "air"
def ship_cells(g, o):
    out = {}
    for (x, y, z), b in g.c.items():
        ox, oz = world_off(x, z, o)
        if b == "air" and y + YW > 62 and False: continue
        out[(ox, y, oz)] = rot_state(b, o)
    return out
def eff(cells, k, wy): return cells.get(k) or bg(wy)

def write_struct(path, cells, default_void=True):
    xs = [k[0] for k in cells]; ys = [k[1] for k in cells]; zs = [k[2] for k in cells]
    x0, y0, z0 = min(xs), min(ys), min(zs); st = Struct(max(xs) - x0 + 1, max(ys) - y0 + 1, max(zs) - z0 + 1); st.fill_all("void")
    for (x, y, z), b in cells.items(): st.set(x - x0, y - y0, z - z0, b)
    open(path, "wb").write(st.to_bytes())                       # no support validation: a delta/part sees only some of the neighbours, validate_supports would drop hanging lanterns etc.
    return (x0, y0, z0), (st.sx, st.sy, st.sz)

def split_write(outdir, name, cells, meta, maxx=60):
    """structure load pieces are at most 64 wide: split along the longer horizontal axis"""
    xs = [k[0] for k in cells]; zs = [k[2] for k in cells]; xspan = max(xs) - min(xs) + 1; zspan = max(zs) - min(zs) + 1
    axis = 0 if xspan >= zspan else 2; lo = min(xs) if axis == 0 else min(zs); span = xspan if axis == 0 else zspan
    n = (span + maxx - 1) // maxx; parts = []
    for p in range(n):
        a, b = lo + p * maxx, lo + (p + 1) * maxx - 1
        sub = {k: v for k, v in cells.items() if a <= k[axis] <= b}
        if not sub: continue
        nm = f"{name}" if n == 1 else f"{name}{'abc'[p]}"
        off, size = write_struct(os.path.join(outdir, "structures", "cw", nm + ".mcstructure"), sub)
        parts.append(dict(name=nm, off=list(off), size=list(size)))
    meta[name] = parts

def main(outdir):
    os.makedirs(os.path.join(outdir, "structures", "cw"), exist_ok=True)
    g = build(); print("ship cells:", len(g.c))
    meta = dict(L=L, W=W, centre=list(CEN), yw=YW, doors=DOORS)
    for o in range(4):
        cells = ship_cells(g, o)
        split_write(outdir, f"ship_full_{o}", {k: v for k, v in cells.items()}, meta)
        split_write(outdir, f"ship_clear_{o}", {k: bg(k[1] + YW) for k in cells}, meta)
        for nm, (dx, dz) in {"E": (1, 0), "W": (-1, 0), "S": (0, 1), "N": (0, -1)}.items():              # 1-block shifts in the four world directions
            delta = {}
            keys = set(cells) | {(x + dx, y, z + dz) for (x, y, z) in cells}
            for (x, y, z) in keys:
                new = eff(cells, (x - dx, y, z - dz), y + YW); old = eff(cells, (x, y, z), y + YW)
                if new != old: delta[(x, y, z)] = new
            split_write(outdir, f"ship_d_{o}_{nm}", delta, meta)
            if o == 0: print(f"  o=0 {nm}: delta cells {len(delta)} (ship {len(cells)})")
    json.dump(meta, open(os.path.join(outdir, "ship_meta.json"), "w"))
    return g

if __name__ == "__main__":
    out = sys.argv[1]
    g = main(out)
    # offline walk check in the local frame: from just inside the port door on deck 1
    wk = S.Walk(g.get)
    seen = wk.reach((44, D[0] + 1, 1), limit=300000)
    def reached(x, ly, z): return (x, ly, z) in seen
    probes = {"lobby": (44, D[0] + 1, 12), "restaurant": (31, D[0] + 1, 10), "theatre": (57, D[0] + 1, 12), "aft cabin corridor D2": (24, D[1] + 1, 9), "aft cabin corridor D3": (24, D[2] + 1, 9),
              "fore cabin corridor D2": (58, D[1] + 1, 9), "fore cabin D3": (58, D[2] + 1, 9), "deck 4 pool deck": (50, D[3] + 1, 3), "pool side": (57, D[3] + 1, 4), "aft house": (12, D[3] + 1, 9) if False else (14, D[3] + 1, 9),
              "bridge": (64, D[4] + 1, 9), "aft lounge D5": (22, D[4] + 1, 9), "fore deck near bow": (80, D[3] + 1, 9)}
    print("reachable cells:", len(seen))
    for k, p in probes.items(): print(f"  {k:26s} {p} {'ok' if reached(*p) else 'UNREACHED'}")
