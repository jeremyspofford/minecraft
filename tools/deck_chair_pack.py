#!/usr/bin/env python3
"""Deck chair of the cruise ship (entity cw:deck_chair, moved by ship.js): writes its model into tools/cw_trains_RP, its behaviour entity into tools/claude-chat-bridge-pack and sets the resource pack version.
usage: python3 deck_chair_pack.py    (uses the colour swatches of textures/entity/cw_train_car.png)"""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__)); RP = HERE + "/cw_trains_RP"; BP = HERE + "/claude-chat-bridge-pack"
src = open(HERE + "/trains_pack.py").read(); ORDER = re.findall(r'"(\w+)": \(', src[src.index("SW = {"):src.index("ORDER =")])
VER = json.loads(re.search(r"RPVER = (\[.*?\])", src).group(1)); cubes = []
def box(x, y, z, w, h, d, c, rot=None):
    i = ORDER.index(c); u, v = (i % 8) * 8 + 3, (i // 8) * 8 + 3; q = {"origin": [x, y, z], "size": [w, h, d], "uv": {f: {"uv": [u, v], "uv_size": [2, 2]} for f in ("north", "south", "east", "west", "up", "down")}}
    if rot: q["pivot"], q["rotation"] = rot
    cubes.append(q)
for x in (-9, 7): box(x, 4, -14, 2, 2, 26, "white"); [box(x, 0, z, 2, 5, 2, "white") for z in (-12, 8)]; box(x, 11, -3, 2, 1, 12, "white"); box(x, 5, -3, 2, 6, 2, "white")
for k in range(5): box(-7, 5, -14 + 4 * k, 14, 1, 4, "blue" if k % 2 == 0 else "white")
for k in range(4): box(-7, 5 + 4 * k, 7, 14, 4, 1, "white" if k % 2 == 0 else "blue", ([0, 5, 7], [-22, 0, 0]))
geo = {"format_version": "1.12.0", "minecraft:geometry": [{"description": {"identifier": "geometry.cw_deck_chair", "texture_width": 64, "texture_height": 64, "visible_bounds_width": 3, "visible_bounds_height": 3, "visible_bounds_offset": [0, 1, 0]}, "bones": [{"name": "body", "pivot": [0, 0, 0], "cubes": cubes}]}]}
ent = json.load(open(RP + "/entity/cw_lift_cab.entity.json")); d = ent["minecraft:client_entity"]["description"]; d["identifier"] = "cw:deck_chair"; d["geometry"]["default"] = "geometry.cw_deck_chair"
bp = json.load(open(BP + "/entities/cw_lift_cab.json")); e = bp["minecraft:entity"]; e["description"]["identifier"] = "cw:deck_chair"; c = e["components"]
c["minecraft:type_family"] = {"family": ["cw_chair", "inanimate"]}; c["minecraft:collision_box"] = {"width": 1.0, "height": 1.0}
c["minecraft:rideable"].update(seat_count=1, seats=[{"position": [0, 0.15, 0]}])
man = json.load(open(RP + "/manifest.json")); man["header"]["version"] = VER
for p, j in ((RP + "/models/entity/cw_deck_chair.geo.json", geo), (RP + "/entity/cw_deck_chair.entity.json", ent), (BP + "/entities/cw_deck_chair.json", bp), (RP + "/manifest.json", man)): json.dump(j, open(p, "w"), indent=1)
print("deck chair:", len(cubes), "cubes, resource pack", VER)
