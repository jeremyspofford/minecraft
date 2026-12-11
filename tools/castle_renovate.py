#!/usr/bin/env python3
"""Castle keep renovation -> console commands (one per line).  usage: castle_renovate.py > commands.txt

World coordinates (verified by scan):  keep walls x158..168, z-202..-192, floor row y181, interior y182..203, roof layer y204.
Door on the SOUTH face (z=-192), x162..164.  Castle gate in the outer wall at z=-184, x162..164.
Floors (feet y):  F0=182 lobby | F1=187 offices | F2=192 cubicles | F3=197 watch tower.   Slab rows: 186, 191, 196.
Stairs (all 2 wide, stair ASCENDS toward the named side):
  A  F0->F1  x159-160  z-194..-198  north     B  F1->F2  x161-162  z-199..-195  south     C  F2->F3  x159-160  z-194..-198  north
"""
cmds = []

def fill(x1, y1, z1, x2, y2, z2, b, replace=None):
    cmds.append(f"fill {x1} {y1} {z1} {x2} {y2} {z2} {b}" + (f" replace {replace}" if replace else ""))

def put(x, y, z, b):
    cmds.append(f"setblock {x} {y} {z} {b}")

DIR = {"E": 0, "W": 1, "S": 2, "N": 3}   # stair ascends toward this side

def stair(mat, asc, top=False):
    return f'{mat}_stairs ["weirdo_direction"={DIR[asc]},"upside_down_bit"={"true" if top else "false"}]'

def slab(mat, top=False):
    return f'{mat}_slab ["minecraft:vertical_half"="{"top" if top else "bottom"}"]'

LANTERN = 'lantern ["hanging"=true]'
X0, X1, Z0, Z1 = 159, 167, -201, -193           # interior
WX0, WX1, WZ0, WZ1 = 158, 168, -202, -192       # outer wall box
FEET = [182, 187, 192, 197]
SLAB = [181, 186, 191, 196]

# ---------------------------------------------------------------- 0. clear the old ladder + invisible light blocks
fill(163, 182, -201, 163, 203, -201, "air", replace="ladder")
fill(163, 183, -197, 163, 200, -197, "air", replace="light_block")

# ---------------------------------------------------------------- 1. entrances: no more pits, real steps in
fill(162, 181, -192, 164, 181, -192, "quartz_block")                    # keep doorway floor (was carved out)
fill(162, 181, -184, 164, 181, -184, "quartz_bricks")                   # castle gate floor (was carved out)
fill(162, 181, -183, 164, 181, -183, stair("quartz", "N"))              # steps up from the grass into the gate
# a little forecourt: flank the steps with low planters so it reads as an entrance
for x in (161, 165):
    put(x, 181, -183, slab("quartz"))

# ---------------------------------------------------------------- 2. windows: restore the old off-centre ones, cut new symmetric ones
for yy in (184, 189, 194, 199):
    for z in (-202, -192):
        fill(161, yy, z, 162, yy + 1, z, "quartz_block", replace="glass")

def win_x(face_z, y1, y2, door=False):
    """windows on a N/S face: offsets 1-2 | 4-6 | 8-9 (wall x158..168)"""
    fill(159, y1, face_z, 160, y2, face_z, "glass")
    fill(166, y1, face_z, 167, y2, face_z, "glass")
    if not door:
        fill(162, y1, face_z, 164, y2, face_z, "glass")

def win_z(face_x, y1, y2):
    """windows on an E/W face: offsets 1-2 | 4-6 | 8-9 (wall z-202..-192)"""
    fill(face_x, y1, -201, face_x, y2, -200, "glass")
    fill(face_x, y1, -194, face_x, y2, -193, "glass")
    fill(face_x, y1, -198, face_x, y2, -196, "glass")

for i, f in enumerate(FEET[:3]):
    y1, y2 = f + 1, f + 3
    win_x(-202, y1, y2)                       # north
    win_x(-192, y1, y2, door=(i == 0))        # south (door in the centre on the ground floor)
    win_z(158, y1, y2)                        # west
    win_z(168, y1, y2)                        # east

# F3 watch tower: panoramic glass ring y198..202, pillars at the corners and centre of each face
for face_z in (-202, -192):
    fill(159, 198, face_z, 167, 202, face_z, "glass")
    fill(163, 198, face_z, 163, 202, face_z, "quartz_pillar")
for face_x in (158, 168):
    fill(face_x, 198, -201, face_x, 202, -193, "glass")
    fill(face_x, 198, -197, face_x, 202, -197, "quartz_pillar")

# ---------------------------------------------------------------- 3. floors (slabs) with stairwell holes
for s in SLAB[1:]:
    fill(X0, s, Z0, X1, s, Z1, "smooth_quartz")
fill(159, 186, -198, 160, 186, -194, "air")       # hole above flight A
fill(161, 191, -199, 162, 191, -196, "air")       # hole above flight B (top step z-195 sits in the row)
fill(159, 196, -198, 160, 196, -194, "air")       # hole above flight C

# ---------------------------------------------------------------- 4. the three flights + solid mass under each step
for i in range(5):                                   # A: north-ascending, z-194 -> -198, y182 -> 186
    y, z = 182 + i, -194 - i
    fill(159, y, z, 160, y, z, stair("quartz", "N"))
    if i:
        fill(159, 182, z, 160, y - 1, z, "smooth_quartz")
for i in range(5):                                   # B: south-ascending, z-199 -> -195, y187 -> 191
    y, z = 187 + i, -199 + i
    fill(161, y, z, 162, y, z, stair("quartz", "S"))
    if i:
        fill(161, 187, z, 162, y - 1, z, "smooth_quartz")
for i in range(5):                                   # C: north-ascending, z-194 -> -198, y192 -> 196
    y, z = 192 + i, -194 - i
    fill(159, y, z, 160, y, z, stair("quartz", "N"))
    if i:
        fill(159, 192, z, 160, y - 1, z, "smooth_quartz")

# railings round the open stairwell edges (iron bars)
for (x1, y, z1, x2, z2) in (
    (161, 187, -194, 161, -194), (159, 187, -193, 160, -193),                 # F1 around hole A
    (163, 192, -199, 163, -196), (161, 192, -200, 162, -200), (160, 192, -199, 160, -199),   # F2 around hole B
    (161, 197, -198, 161, -194), (159, 197, -193, 160, -193),                 # F3 around hole C
):
    fill(x1, y, z1, x2, y, z2, "iron_bars")

# ---------------------------------------------------------------- 5. FURNISH
# ---- F0 lobby (feet 182)
fill(162, 182, -200, 164, 182, -193, "red_carpet")                 # runner from the door
fill(163, 182, -199, 166, 182, -199, "spruce_planks")              # reception desk
put(163, 183, -199, "lantern"); put(166, 183, -199, "lantern")
fill(163, 182, -201, 166, 183, -201, "bookshelf")
for z in (-197, -195, -193):
    put(167, 182, z, stair("spruce", "E"))                         # benches against the east wall
put(167, 182, -196, "azalea"); put(167, 182, -194, "azalea"); put(161, 182, -201, "azalea")
for (x, z) in ((163, -194), (163, -197), (166, -197), (166, -194), (164, -200)):
    put(x, 185, z, LANTERN)

# ---- F1 offices (feet 187)
fill(163, 187, -201, 167, 187, -193, "light_gray_carpet")
fill(163, 187, -197, 167, 189, -197, "white_stained_glass")        # glass partition between the two offices
fill(165, 187, -197, 165, 188, -197, "air")                        # doorway
fill(164, 187, -201, 166, 187, -201, "spruce_planks")              # manager's desk
put(165, 188, -201, "black_concrete")                              # monitor
put(165, 187, -200, stair("dark_oak", "S"))                        # chair (back to the south, facing the desk)
fill(167, 187, -201, 167, 188, -199, "bookshelf")
fill(164, 187, -195, 166, 187, -194, "spruce_planks")              # meeting table
for x in (164, 165, 166):
    put(x, 187, -196, stair("spruce", "N")); put(x, 187, -193, stair("spruce", "S"))
put(163, 187, -194, stair("spruce", "W")); put(167, 187, -194, stair("spruce", "E"))
for (x, z) in ((164, -199), (166, -199), (164, -195), (166, -195)):
    put(x, 190, z, LANTERN)

# ---- F2 cubicles (feet 192)
fill(163, 192, -201, 167, 192, -193, "gray_carpet")
for z in (-199, -196):                                              # cubicle partitions (2 high)
    fill(163, 192, z, 164, 193, z, "light_gray_wool")
    fill(166, 192, z, 167, 193, z, "light_gray_wool")
for (z1, z2) in ((-201, -200), (-198, -197), (-195, -194)):       # desks + monitors + chairs per cubicle (z-193 stays open: walkway from the stair landing to the aisle)
    fill(163, 192, z1, 163, 192, z2, "spruce_planks")
    put(163, 193, z1, "black_concrete")
    put(164, 192, z1, stair("birch", "E"))
    fill(167, 192, z1, 167, 192, z2, "spruce_planks")
    put(167, 193, z1, "black_concrete")
    put(166, 192, z1, stair("birch", "W"))
for z in (-200, -197, -194):
    put(165, 195, z, LANTERN)

# ---- F3 watch tower (feet 197)
fill(161, 196, -199, 166, 196, -195, "dark_oak_planks")            # inlaid floor
put(163, 197, -197, "cartography_table")                           # chart table
for z in (-199, -195):
    put(164, 197, z, "lectern"); put(162, 197, z, "lectern")       # lookout stands
for (x, z) in ((166, -200), (166, -194), (159, -201)):
    put(x, 197, z, "azalea")
for y in (203, 202, 201):
    put(163, y, -197, "chain")
put(163, 200, -197, LANTERN)                                       # chandelier hangs from the chain
for (x, z) in ((161, -200), (165, -200), (161, -194), (165, -194)):
    put(x, 203, z, LANTERN)

print("\n".join(cmds))
