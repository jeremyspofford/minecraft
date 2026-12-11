#!/usr/bin/env python3
"""Metro Central plan.  Centre C=(-8,0).  Grid pitch 30: blocks 24x24 centred on (30i,30j) (local u,v), streets 6 wide centred on odd multiples of 15.
Zones by distance from the centre: station block -> core towers -> inner high-rise -> mid-rise -> outer low rise + old quarter; parks and a pond.
usage: city_plan.py build  -> city_plan.json + city_plan.png     Needs numpy+PIL (PYTHONPATH=<pylibs>)."""
import json, math, struct, sys
CX, CZ, PITCH, BLOCK = -8, 0, 30, 24

def world(u, v): return CX + u, CZ + v

# rail cells near the city (so lots keep clear of the existing rail corridors)
raw = open("roads.bin", "rb").read(); rail = []
for i in range(0, len(raw), 7):
    x, z, y, t, f = struct.unpack("<hhBBB", raw[i:i + 7])
    if f > 0 and abs(x - CX) < 110 and abs(z - CZ) < 110: rail.append((x, z))

blocks = []
for i in range(-2, 3):
    for j in range(-2, 3):
        d = math.hypot(PITCH * i, PITCH * j)
        if d > 70: continue
        blocks.append(dict(i=i, j=j, u=PITCH * i, v=PITCH * j, d=d))
for b in blocks:
    d, i, j = b["d"], b["i"], b["j"]
    if (i, j) == (0, 0): z = "station"
    elif i == 0 or j == 0: z = "railway"                  # the rail spokes run along the axes: these blocks are railway land (rails + lawns + trees)
    elif d <= 45: z = "core"
    elif d <= 45: z = "highrise"
    elif d <= 62: z = "midrise"
    else: z = "lowrise"
    b["zone"] = z
# specials
SPECIAL = {(-1, -1): "park", (2, -1): "plaza_market", (-2, 1): "old_quarter", (1, 2): "park_small", (-1, 1): "civic", (2, 1): "highrise", (1, -2): "highrise", (-2, -1): "midrise"}
for b in blocks:
    b["zone"] = SPECIAL.get((b["i"], b["j"]), b["zone"])
    wx, wz = world(b["u"], b["v"]); b["wx"], b["wz"] = wx, wz
    b["rail_cells"] = sum(1 for (rx, rz) in rail if abs(rx - wx) <= 12 + 4 and abs(rz - wz) <= 12 + 4)
    if b["rail_cells"] > 3 and b["zone"] not in ("station",): b["rail"] = True
    else: b["rail"] = False
json.dump(blocks, open("city_plan.json", "w"), indent=1)
from collections import Counter
print("blocks:", len(blocks), dict(Counter(b["zone"] for b in blocks)), "| touching rails:", sum(b["rail"] for b in blocks))

if len(sys.argv) > 1 and sys.argv[1] == "build":
    from PIL import Image, ImageDraw
    S = 6; R = 100
    im = Image.new("RGB", (2 * R * S, 2 * R * S), (150, 195, 110)); d = ImageDraw.Draw(im)
    col = dict(station=(200, 40, 40), railway=(120, 120, 120), core=(70, 70, 90), highrise=(100, 100, 130), midrise=(170, 150, 130), lowrise=(220, 190, 150), park=(60, 150, 60),
               park_small=(90, 170, 90), plaza_market=(230, 200, 90), old_quarter=(150, 100, 70), civic=(190, 190, 200))
    T = lambda u, v: ((u + R) * S, (v + R) * S)
    for b in blocks:
        d.rectangle([T(b["u"] - 12, b["v"] - 12), T(b["u"] + 12, b["v"] + 12)], fill=col[b["zone"]], outline=(40, 40, 40))
        if b["rail"]: d.rectangle([T(b["u"] - 12, b["v"] - 12), T(b["u"] + 12, b["v"] + 12)], outline=(255, 0, 0), width=2)
        d.text(T(b["u"] - 10, b["v"] - 6), b["zone"], fill=(255, 255, 255))
    for (rx, rz) in rail: d.rectangle([T(rx - CX - 0.5, rz - CZ - 0.5), T(rx - CX + 0.5, rz - CZ + 0.5)], fill=(255, 0, 0))
    d.ellipse([T(-30 - 7, -30 - 5), T(-30 + 7, -30 + 5)], fill=(50, 110, 200))
    d.ellipse([T(-62, -62), T(62, 62)], outline=(255, 255, 255)); d.ellipse([T(-78, -78), T(78, 78)], outline=(255, 255, 0))
    im.save("city_plan.png"); print("preview written")
