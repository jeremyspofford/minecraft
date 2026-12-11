#!/usr/bin/env python3
"""Write an add-on data module from a roads .bin (7 bytes/column).   usage: gen_road_js.py <roads.bin> <out.js> <EXPORT_NAME>"""
import base64, sys
raw = open(sys.argv[1], "rb").read()
open(sys.argv[2], "w").write("// generated: 7 bytes per column: int16 x, int16 z, uint8 y, uint8 type, uint8 flag(low 6 bits = 1+rail_direction, 0x40 = tunnel portal)\nexport const " + sys.argv[3] + ' = "' + base64.b64encode(raw).decode() + '";\n')
print(sys.argv[2], len(raw) // 7, "columns")
