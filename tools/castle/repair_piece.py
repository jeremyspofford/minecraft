#!/usr/bin/env python3
"""Make a small structure that puts back only the MISSING blocks (now air) of a building, taken from its original piece.
usage: repair_piece.py <out.mcstructure> <x1> <y1> <z1> <x2> <y2> <z2> <live|lab> <piece.mcstructure,x,y,z> [...]      (uses lost.py's reader; leaves and plants are left alone)"""
import os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, H + "/..")
from lost import load_full, scan
from mcstruct import Struct
out, x1, y1, z1, x2, y2, z2, where = sys.argv[1], *map(int, sys.argv[2:8]), sys.argv[8]
g = scan(x1, y1, z1, x2, y2, z2, where); s = Struct(x2 - x1 + 1, y2 - y1 + 1, z2 - z1 + 1); s.fill_all("void"); n = 0
for p in sys.argv[9:]:
    f, ox, oy, oz = p.split(","); (sx, sy, sz), get = load_full(f); ox, oy, oz = int(ox), int(oy), int(oz)
    for (x, y, z), now in g.items():
        a, b, c = x - ox, y - oy, z - oz
        if now == "air" and 0 <= a < sx and 0 <= b < sy and 0 <= c < sz:
            w = get(a, b, c)
            if w and w[0] != "minecraft:air" and not re.search(r"leaves|grass$|fern|flower|poppy|dandelion|bluet|daisy|tulip", w[0]): s.cells[s.idx(x - x1, y - y1, z - z1)] = s._id(w); n += 1
s.save(out); print(f"{n} missing blocks -> {out}; place: structure load cw:{os.path.basename(out)[:-12]} {x1} {y1} {z1}")
