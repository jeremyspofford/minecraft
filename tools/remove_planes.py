#!/usr/bin/env python3
"""Remove the block-built fake planes by clearing EXACTLY the voxels plane_model() placed (ported box list), not whole bounding boxes
(a bounding box would also eat part of the neighbouring hangar).  usage: remove_planes.py > commands.txt
local -> world:  x_w = x - 288,  z_w = z - 224."""
OX, OZ = -288, -224

def plane_boxes(x, y, z, length=17, span=23):
    nose, zc = x + length - 1, z
    wx0, wx1 = nose - 12, nose - 7
    b = [
        (x + 2, y + 1, zc - 1, nose - 2, y + 3, zc + 1),
        (nose - 1, y + 1, zc - 1, nose, y + 2, zc + 1),
        (nose, y + 1, zc, nose, y + 1, zc),
        (nose - 6, y + 3, zc - 1, nose - 3, y + 4, zc + 1),
        (nose - 6, y + 3, zc, nose - 3, y + 3, zc),
        (x + 5, y + 2, zc - 1, nose - 8, y + 2, zc - 1),
        (x + 5, y + 2, zc + 1, nose - 8, y + 2, zc + 1),
        (wx0, y + 1, zc - span // 2, wx1, y + 1, zc + span // 2),
        (x, y + 2, zc, x + 3, y + 3, zc),
        (x, y + 4, zc, x + 2, y + 7, zc),
        (x, y + 2, zc - 4, x + 3, y + 2, zc + 4),
        (nose + 1, y + 2, zc, nose + 1, y + 2, zc),
        (nose + 1, y + 1, zc, nose + 1, y + 3, zc),
        (nose + 1, y + 2, zc - 1, nose + 1, y + 2, zc + 1),
        (nose - 3, y, zc - 3, nose - 3, y, zc - 3),
        (nose - 3, y, zc + 3, nose - 3, y, zc + 3),
        (x + 2, y, zc, x + 2, y, zc),
        (nose - 3, y + 1, zc - 3, nose - 3, y + 1, zc - 3),
        (nose - 3, y + 1, zc + 3, nose - 3, y + 1, zc + 3),
    ]
    return b

SKY_Y, GROUND_Y = 181, 64
planes = (
    [(366, SKY_Y, 98), (402, SKY_Y, 98), (438, SKY_Y, 98), (358, SKY_Y, 83)] +          # sky airfield plate (z=83 one sits on the runway)
    [(136, GROUND_Y, 46), (172, GROUND_Y, 46), (208, GROUND_Y, 46), (136, GROUND_Y, 62),  # ground apron
     (122, GROUND_Y, 17), (154, GROUND_Y, 17)]                                              # two on the runway
)
for (x, y, z) in planes:
    for (x1, y1, z1, x2, y2, z2) in plane_boxes(x, y, z):
        print(f"fill {x1 + OX} {y1} {z1 + OZ} {x2 + OX} {y2} {z2 + OZ} air")
