#!/usr/bin/env python3
"""Entrance signs for every location.  usage: signs_data.py <out.txt>   one line per sign:  name|x|y|z|dir|mat|line1|line2|line3|line4
x,z = where to look for a free spot (the job searches around it), y = 'auto' (topmost ground) or the standing level; dir = way the sign FACES (N/E/S/W); mat = wood."""
import json, math, struct, sys
import world_plan as W
HERE = __import__("os").path.dirname(__import__("os").path.abspath(__file__))
raw = open(HERE + "/terrain_e.bin", "rb").read()
def E(x, z): return 0 if (x < -288 or x > 271 or z < -224 or z > 223) else (raw[(x + 288) * 448 + (z + 224)] + 128) % 256 - 128
def gy(x, z): return 64 + max(E(x, z), 0)                        # player level on natural ground
rr = open(HERE + "/roads3.bin", "rb").read(); ROAD = {}
for i in range(0, len(rr), 7):
    x, z, y, t, f = struct.unpack("<hhBBB", rr[i:i + 7]); ROAD[(x, z)] = (y, t, f)
prof = json.load(open(HERE + "/profiles3.json"))
ROUTE_OF = {}                                                       # cell -> route name (roads and rails)
for name, v in prof.items():
    for c in v["path"]: ROUTE_OF[tuple(c)] = name
P = json.load(open(HERE + "/lab-extra-packs/cw_set/placed.json"))
KIND = {"city": "City", "town": "Town", "village": "Village", "hamlet": "Hamlet", "underground": "Underground City", "undersea": "Undersea City"}
SHORT = {"West line": "West Line", "Harbor line": "Harbor Line", "South line": "South Line", "East line": "East Line", "Fair line": "Fair Line", "North line": "North Line", "Sky line": "Sky Line",
         "Ring Road": "Ring Road", "Harbor Road": "Harbor Road", "Westfield Rd": "Westfield Rd", "North Road": "North Road", "Sky Road": "Sky Road", "East Road": "East Road"}
def dirname(dx, dz): return ("E" if dx > 0 else "W") if abs(dx) >= abs(dz) else ("S" if dz > 0 else "N")
def nearest_route(x, z, roads_only=True, rmax=70):
    best = None
    for c, n in ROUTE_OF.items():
        if roads_only and "line" in n: continue
        d = math.hypot(c[0] - x, c[1] - z)
        if d <= rmax and (best is None or d < best[0]): best = (d, c, n)
    return best
def line(s): return s[:15]
signs = []
def add(name, x, y, z, d, mat, l1, l2, l3, l4): signs.append("|".join(map(str, [name, x, y, z, d, mat, line(l1), line(l2), line(l3), line(l4)])))
STATION = {"Northgate": "Sky Line", "Skyport": "Sky Line", "Westfield": "Harbor Line", "Fairground": "Fair Line"}
for name, cx, cz, kind, r in W.SETTLEMENTS:
    y = gy(cx, cz); coords = f"{cx}, {y}, {cz}"
    label = name.upper() if len(name) <= 15 else name
    if name in STATION:                                              # in front of the station house, beside the door, facing the visitors
        b = [b for b in P[name]["placed"] if b[0] == "station"][0]
        x1, z1, x2, z2, dx, dz = b[1], b[2], b[3], b[4], b[5], b[6]
        mx, mz = (x1 + x2) / 2, (z1 + z2) / 2; out = dirname(dx - mx, dz - mz)
        ox, oz = {"E": (1, 0), "W": (-1, 0), "S": (0, 1), "N": (0, -1)}[out]
        px, pz = -oz, ox
        add(name, dx + 3 * ox + 3 * px, "auto", dz + 3 * oz + 3 * pz, out, "spruce", label, KIND[kind], coords, "Rail: " + STATION[name].replace(" Line", ""))
    elif name == "Metro Central": add(name, -25, "auto", -10, "E", "spruce", "METRO CENTRAL", "City", f"{cx}, 64, {cz}", "Rail: 4 lines")
    elif name == "Harbor City": add(name, -128, "auto", 110, "S", "spruce", "HARBOR CITY", "Port city", f"{cx}, 64, {cz}", "Rail: Harbor")
    elif name == "Deepholm": add(name, 132, 65, 37, "S", "spruce", "DEEPHOLM", "Deep city", "140, 65, 40", "Rail: East")
    elif name == "Atlantis": pass                                    # two signs below
    else:                                                            # village / hamlet: beside the road that serves it
        best = nearest_route(cx, cz, True, 90)
        if best and best[0] <= r + 25:
            d, c, rn = best; vx, vz = cx - c[0], cz - c[1]; n = math.hypot(vx, vz) or 1
            sx, sz = c[0] + vx / n * 8, c[1] + vz / n * 8                  # 8 blocks from the road centre, toward the settlement
            add(name, round(sx), "auto", round(sz), dirname(c[0] - sx, c[1] - sz), "oak", label, KIND[kind], coords, "Road: " + SHORT.get(rn, rn).replace(" Road", ""))
        else: add(name, cx, "auto", cz + 3, "S", "oak", label, KIND[kind], coords, "Village lanes")
add("Atlantis Landing", -12, 65, 139, "E", "spruce", "ATLANTIS", "Landing station", "-8, 65, 171", "Rail: South")
add("Atlantis Lift", -12, 65, 166, "N", "spruce", "ATLANTIS", "Lift -8,28,199", "Warped = call", "Crimson = go")
add("Atlantis Dome", -12, 28, 184, "E", "spruce", "ATLANTIS", "Undersea city", "-8, 28, 199", "Welcome!")
open(sys.argv[1], "w").write("\n".join(signs) + "\n"); print(len(signs), "signs ->", sys.argv[1])
for s in signs: print("  ", s)
