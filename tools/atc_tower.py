#!/usr/bin/env python3
"""Turn the castle into an airport control tower.  usage: atc_tower.py > commands.txt
Centre (163,-197).  Plaza y180.  Shaft outer 9x9 (x159..167, z-201..-193), interior 7x7 (x160..166, z-200..-194), 10 flights of 5 up to the
cab level.  Cab: stepped flare, glass walls (x156..170, z-204..-190), overhanging roof, radar dome, striped mast.
Stairs: 2-wide switchback core, stair ASCENDS toward the named side (E0 W1 S2 N3)."""
import math
DIR = {"E": 0, "W": 1, "S": 2, "N": 3}
def stair(mat, asc): return f'{mat}_stairs ["weirdo_direction"={DIR[asc]},"upside_down_bit"=false]'
LAMP = 'lantern ["hanging"=true]'
c = []
def fill(x1, y1, z1, x2, y2, z2, b, replace=None):
    c.append(f"fill {min(x1,x2)} {min(y1,y2)} {min(z1,z2)} {max(x1,x2)} {max(y1,y2)} {max(z1,z2)} {b}" + (f" replace {replace}" if replace else ""))
def put(x, y, z, b): c.append(f"setblock {x} {y} {z} {b}")

SX0, SX1, SZ0, SZ1 = 159, 167, -201, -193           # shaft outer
IX0, IX1, IZ0, IZ1 = 160, 166, -200, -194           # shaft interior
CX, CZ = 163, -197
F = [181 + 5 * k for k in range(11)]                # feet levels f0..f10 ; f10 = cab floor
N = len(F) - 1                                      # 10 flights
CABY = F[N] - 1                                     # cab floor slab row = 230

# ---------------------------------------------------------------- 1. demolish the castle (wall ring, 4 corner towers, keep, flags) and pave a plaza
c.append("# ---- demolish castle ----")
fill(146, 181, -214, 180, 200, -180, "air")
fill(146, 201, -214, 180, 222, -180, "air")
c.append("# ---- plaza ----")
fill(147, 180, -213, 179, 180, -181, "light_gray_concrete")
fill(147, 180, -213, 179, 180, -213, "white_concrete"); fill(147, 180, -181, 179, 180, -181, "white_concrete")
fill(147, 180, -213, 147, 180, -181, "white_concrete"); fill(179, 180, -213, 179, 180, -181, "white_concrete")
fill(160, 180, -192, 166, 180, -182, "yellow_concrete")                         # approach strip to the door
fill(162, 180, -192, 164, 180, -182, "light_gray_concrete")
for (x, z) in ((149, -211), (177, -211), (149, -183), (177, -183)):              # plaza lamps
    fill(x, 181, z, x, 184, z, "iron_bars"); put(x, 185, z, "sea_lantern")

# ---------------------------------------------------------------- 2. shaft
c.append("# ---- shaft ----")
fill(SX0, 181, SZ0, SX1, CABY - 1, SZ1, "white_concrete")
fill(IX0, 181, IZ0, IX1, CABY - 1, IZ1, "air")
for y in (190, 200, 210, 220):                                                  # grey floor-line bands
    fill(SX0, y, SZ0, SX1, y, SZ0, "light_gray_concrete"); fill(SX0, y, SZ1, SX1, y, SZ1, "light_gray_concrete")
    fill(SX0, y, SZ0, SX0, y, SZ1, "light_gray_concrete"); fill(SX1, y, SZ0, SX1, y, SZ1, "light_gray_concrete")
for k in range(N):                                                              # slit windows, 3 wide x 2 high, one set per floor
    y1, y2 = F[k] + 1, F[k] + 2
    if k > 0: fill(162, y1, SZ1, 164, y2, SZ1, "light_blue_stained_glass")      # south (ground floor has the door)
    fill(162, y1, SZ0, 164, y2, SZ0, "light_blue_stained_glass")                # north
    fill(SX0, y1, -198, SX0, y2, -196, "light_blue_stained_glass"); fill(SX1, y1, -198, SX1, y2, -196, "light_blue_stained_glass")
fill(162, 181, SZ1, 164, 183, SZ1, "air")                                       # door (flush with the plaza)
fill(161, 184, SZ1 + 1, 165, 184, SZ1 + 2, 'quartz_slab ["minecraft:vertical_half"="bottom"]')   # little awning
fill(161, 185, SZ1, 165, 185, SZ1, "light_gray_concrete")

# ---------------------------------------------------------------- 2b. cab platform (BEFORE the stairs, so the stairs/hole sit on top of it): stepped flare + the overhanging floor slab
c.append("# ---- cab platform ----")
fill(157, 228, -203, 169, 228, -191, "white_concrete")                          # stepped flare under the cab
fill(IX0, 228, IZ0, IX1, 228, IZ1, "air")                                       # shaft stays hollow
fill(156, 229, -204, 170, 229, -190, "white_concrete")
fill(IX0, 229, IZ0, IX1, 229, IZ1, "air")
fill(156, CABY, -204, 170, CABY, -190, "light_gray_concrete")                  # cab floor slab (overhangs the shaft by 3)

# ---------------------------------------------------------------- 3. floors + stair core (generalised from tower_reno)
c.append("# ---- floors + stairs ----")
for k in range(1, N):
    fill(IX0, F[k] - 1, IZ0, IX1, F[k] - 1, IZ1, "smooth_quartz")
fill(IX0, CABY, IZ0, IX1, CABY, IZ1, "smooth_quartz")
fill(IX0, 180, IZ0, IX1, 180, IZ1, "smooth_quartz")
P, Q = (160, 161), (162, 163)
R = [F[k + 1] - F[k] for k in range(N)]
first = IZ1; flights = []
for k in range(N):
    n, fk = R[k], F[k]
    if k % 2 == 0: cols, asc, rows = P, "N", [first - i for i in range(n)]; nxt = rows[-1] - 1
    else:          cols, asc, rows = Q, "S", [first + i for i in range(n)]; nxt = rows[-1] + 1
    flights.append(dict(k=k, n=n, fk=fk, cols=cols, asc=asc, rows=rows, access=nxt)); first = nxt
assert min(min(f["rows"]) for f in flights) >= IZ0 and max(max(f["rows"]) for f in flights) <= IZ1
for fl in flights:
    s = fl["fk"] + fl["n"] - 1
    fill(fl["cols"][0], s, min(fl["rows"]), fl["cols"][1], s, max(fl["rows"]), "air")
for fl in flights:
    for i, row in enumerate(fl["rows"]):
        y = fl["fk"] + i
        fill(fl["cols"][0], y, row, fl["cols"][1], y, row, stair("quartz", fl["asc"]))
        if i: fill(fl["cols"][0], fl["fk"], row, fl["cols"][1], y - 1, row, "smooth_quartz")
solid = {}
for fl in flights:
    for row in fl["rows"]:
        for cx in fl["cols"]: solid.setdefault(fl["fk"], set()).add((cx, row))
for fl in flights:
    lvl = F[fl["k"] + 1]
    hole = {(cx, r) for cx in fl["cols"] for r in fl["rows"]}
    access = {(cx, fl["access"]) for cx in fl["cols"]}
    for (hx, hz) in sorted(hole):
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (hx + dx, hz + dz)
            if n in hole or n in access or n in solid.get(lvl, set()): continue
            if not (IX0 <= n[0] <= IX1 and IZ0 <= n[1] <= IZ1): continue
            put(n[0], lvl, n[1], "iron_bars")

# ---------------------------------------------------------------- 4. rooms (east block x164..166 is free on every floor)
c.append("# ---- rooms ----")
for k in range(N):
    f = F[k]
    if k == 0:                                                                  # lobby
        fill(162, f, -200, 164, f, -194, "red_carpet")
        fill(164, f, -199, 166, f, -199, "spruce_planks"); put(164, f + 1, -199, "lantern"); put(166, f + 1, -199, "lantern")
        fill(164, f, -200, 166, f + 1, -200, "bookshelf")
        for z in (-197, -195): put(166, f, z, stair("spruce", "E"))
        put(166, f, -196, "azalea"); put(166, f, -194, "azalea")
    else:                                                                       # control / equipment / briefing rooms: a console bank + chairs
        fill(164, f, IZ0, 166, f, IZ1, "gray_carpet")
        for z in (-199, -197, -195):
            put(166, f, z, "black_concrete"); put(166, f + 1, z, "lime_stained_glass")
            put(165, f, z, stair("birch", "W"))
        put(164, f, -194, "azalea")
    ceil = F[k + 1] - 2
    for z in (-199, -196):
        put(165, ceil, z, LAMP)

# ---------------------------------------------------------------- 5. the cab: stepped flare, glass walls, overhanging roof
c.append("# ---- cab ----")
last = flights[-1]
fill(156, 231, -204, 170, 235, -190, "light_blue_stained_glass")
fill(157, 231, -203, 169, 235, -191, "air")
for x in (156, 160, 163, 166, 170):                                              # mullions
    fill(x, 231, -204, x, 235, -204, "black_concrete"); fill(x, 231, -190, x, 235, -190, "black_concrete")
for z in (-204, -200, -197, -194, -190):
    fill(156, 231, z, 156, 235, z, "black_concrete"); fill(170, 231, z, 170, 235, z, "black_concrete")
fill(155, 236, -205, 171, 236, -189, "light_gray_concrete")                     # roof with overhang
fill(155, 237, -205, 171, 237, -205, "white_concrete"); fill(155, 237, -189, 171, 237, -189, "white_concrete")
fill(155, 237, -205, 155, 237, -189, "white_concrete"); fill(171, 237, -205, 171, 237, -189, "white_concrete")
for (x, z) in ((158, -202), (168, -202), (158, -192), (168, -192), (163, -202), (163, -192), (158, -197), (168, -197)):
    put(x, 235, z, "sea_lantern")
# console ring (green screens) along the inside of the glass, leaving the stairwell opening clear
for x in range(158, 169):
    for z in (-202, -192):
        put(x, 231, z, "black_concrete"); put(x, 232, z, "lime_stained_glass")
for z in range(-201, -192):
    for x in (158, 168):
        put(x, 231, z, "black_concrete"); put(x, 232, z, "lime_stained_glass")
for (x, z) in ((161, -200), (165, -200), (161, -194), (165, -194), (166, -197)):
    put(x, 231, z, stair("dark_oak", "S" if z < -197 else "N"))
put(160, 231, -197, "cartography_table"); put(166, 231, -199, "lectern"); put(166, 231, -195, "lectern")
# railings round the stairwell opening on the cab floor
for fl in (last,):
    lvl = F[N]
    hole = {(cx, r) for cx in fl["cols"] for r in fl["rows"]}
    access = {(cx, fl["access"]) for cx in fl["cols"]}
    for (hx, hz) in sorted(hole):
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (hx + dx, hz + dz)
            if n in hole or n in access: continue
            if not (IX0 - 3 <= n[0] <= IX1 + 3 and IZ0 - 3 <= n[1] <= IZ1 + 3): continue
            put(n[0], lvl, n[1], "iron_bars")

# ---------------------------------------------------------------- 6. roof: radar dome, striped mast, beacon
c.append("# ---- roof ----")
fill(165, 238, -201, 168, 238, -198, "black_concrete")                           # radar platform
rcx, rcy, rcz, rr = 166, 241, -200, 3                                            # dome base layer lands on the platform top (y239)
for dy in range(0, rr + 1):
    for dx in range(-rr, rr + 1):
        for dz in range(-rr, rr + 1):
            d = math.sqrt(dx * dx + dy * dy + dz * dz)
            if rr - 1 < d <= rr: put(rcx + dx, rcy + dy - 2, rcz + dz, "white_concrete")
for k, y in enumerate(range(238, 256)):                                          # mast: red / white bands of 3
    put(CX, y, CZ, "red_concrete" if (k // 3) % 2 == 0 else "white_concrete")
put(CX, 256, CZ, "sea_lantern")
for (x, z) in ((155, -205), (171, -205), (155, -189), (171, -189)):
    put(x, 238, z, "sea_lantern")
print("\n".join(c))
