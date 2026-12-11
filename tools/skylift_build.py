#!/usr/bin/env python3
"""Sky Lift: replace the old bubble-column tube with a real glass-shaft elevator.  usage: skylift_build.py > commands.txt
Shaft outer x114..118 z-163..-159 (fits exactly in the gap between the island (z-164 rim) and the airfield plate (z-158)).
Cabin interior x115..117 z-162..-160.  Stops: ground (cabin floor row y64) and sky (floor row y180 = plate surface).
The runtime (door toggling, cabin movement, riders) is in the add-on script (claude:lift).  Initial state: cabin at the ground."""
c = []
def fill(x1, y1, z1, x2, y2, z2, b): c.append(f"fill {x1} {y1} {z1} {x2} {y2} {z2} {b}")
def put(x, y, z, b): c.append(f"setblock {x} {y} {z} {b}")

GROUND, SKY, TOP = 64, 180, 185
X0, X1, Z0, Z1 = 114, 118, -163, -159            # outer shaft
DOOR = "light_blue_stained_glass"

# 0. keep the shaft area loaded for good (and FIRST, so every fill below lands in loaded chunks)
c.append("tickingarea add 112 0 -176 127 200 -145 skylift true")
c.append("#sleep 10")
# 1. demolish the old tube (glass + water + bubble column + wooden door) and its soul-sand base
fill(115, 65, -161, 117, 183, -159, "air")
put(116, 64, -160, "quartz_block")

# 2. shaft pit floor (visible when the cabin is away) + interior clear
fill(115, 63, -162, 117, 63, -160, "smooth_quartz")
# 3. walls: glass faces, quartz corner pillars, horizontal quartz bands every 16 blocks, top cap
for (a, b, c1, d) in ((X0, Z0, X1, Z0), (X0, Z1, X1, Z1), (X0, Z0, X0, Z1), (X1, Z0, X1, Z1)):
    fill(a, GROUND + 1, b, c1, TOP, d, "glass")
for (x, z) in ((X0, Z0), (X1, Z0), (X0, Z1), (X1, Z1)):
    fill(x, GROUND + 1, z, x, TOP, z, "quartz_pillar")
for y in range(72, TOP, 16):
    for (a, b, c1, d) in ((X0, Z0, X1, Z0), (X0, Z1, X1, Z1), (X0, Z0, X0, Z1), (X1, Z0, X1, Z1)):
        fill(a, y, b, c1, y, d, "smooth_quartz")
fill(115, GROUND + 1, -162, 117, TOP, -160, "air")                 # interior must be empty for the cabin to travel
fill(X0, TOP + 1, Z0, X1, TOP + 1, Z1, "smooth_quartz")
put(116, TOP + 1, -161, "sea_lantern")

# 4. doorways.  Ground stop (south wall) starts OPEN because the cabin starts there; both sky doorways start CLOSED (tinted glass).
fill(115, GROUND + 1, -159, 117, GROUND + 3, -159, "air")
fill(115, SKY + 1, -159, 117, SKY + 3, -159, DOOR)
fill(115, SKY + 1, -163, 117, SKY + 3, -163, DOOR)
fill(115, SKY + 1, -158, 117, SKY + 1, -158, "air")                # plate railing in front of the south doorway
fill(115, SKY + 1, -164, 117, SKY + 1, -164, "air")                # island railing in front of the north doorway

# 5. the cabin, parked at the ground (floor row y64):  floor, roof with a light, control pillar with the GO button
fill(115, GROUND, -162, 117, GROUND, -160, "smooth_quartz")
fill(115, GROUND + 4, -162, 117, GROUND + 4, -160, "smooth_quartz")
put(116, GROUND + 4, -161, "sea_lantern")
fill(117, GROUND + 1, -162, 117, GROUND + 3, -162, "quartz_pillar")
put(116, GROUND + 2, -162, 'crimson_button ["facing_direction"=4,"button_pressed_bit"=false]')

# 6. call buttons on the outside of the corner pillar next to each doorway
put(118, GROUND + 2, -158, 'warped_button ["facing_direction"=3,"button_pressed_bit"=false]')     # ground, south face
put(118, SKY + 2, -158, 'warped_button ["facing_direction"=3,"button_pressed_bit"=false]')        # sky, airfield side
put(118, SKY + 2, -164, 'warped_button ["facing_direction"=2,"button_pressed_bit"=false]')        # sky, island side

# 7. steps from the grass up to the ground platform (stair ASCENDS north)
fill(115, GROUND, -156, 117, GROUND, -156, 'quartz_stairs ["weirdo_direction"=3,"upside_down_bit"=false]')

print("\n".join(c))
