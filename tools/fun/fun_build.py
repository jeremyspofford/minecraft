#!/usr/bin/env python3
"""Build the "Fun Blocks" add-on for both worlds: out/fun_blocks_BP + out/fun_blocks_RP (toilet, speaker, easy command block, heart link; runtime in fun.js).
usage: PYTHONPATH=tools/pylibs python3 tools/fun/fun_build.py      (bump VERSION when anything changes: clients cache packs by uuid + version)"""
import json, os, shutil, random
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = HERE + "/out"; BP = OUT + "/fun_blocks_BP"; RP = OUT + "/fun_blocks_RP"
VERSION = [1, 0, 1]; U = "9d41c7e2-5b6a-4c38-a1f4-70e2b9d5f0"
BLOCKS = {
    "toilet": ("Toilet", [["minecraft:quartz", "minecraft:quartz", "minecraft:quartz", "minecraft:water_bucket"]], "#f4f4f6"),
    "speaker": ("Speaker", [["minecraft:noteblock", "minecraft:redstone", "minecraft:iron_ingot"]], "#2b2b30"),
    "command_block": ("Easy Command Block", [["minecraft:redstone", "minecraft:redstone", "minecraft:gold_ingot", "minecraft:lever"]], "#c77a3f"),
    "heart_link": ("Heart Link", [["minecraft:red_dye", "minecraft:redstone", "minecraft:iron_ingot"]], "#d22b3a"),
}
WEAPONS = {                                                     # wall weapons: name -> (display name, recipe extra, barrel colour, trim colour)
    "tnt_cannon": ("TNT Cannon", "minecraft:tnt", (58, 60, 66), (206, 48, 38)), "arrow_launcher": ("Arrow Launcher", "minecraft:arrow", (128, 88, 48), (200, 200, 206)),
    "dragon_cannon": ("Dragon Fire Cannon", "minecraft:blaze_powder", (74, 34, 96), (214, 90, 236)), "snow_cannon": ("Snowball Cannon", "minecraft:snowball", (176, 214, 240), (250, 252, 255)),
    "wind_cannon": ("Wind Cannon", "minecraft:feather", (196, 120, 84), (126, 232, 214)),
}
for _k, _v in WEAPONS.items(): BLOCKS[_k] = (_v[0], [["minecraft:iron_ingot", "minecraft:iron_ingot", "minecraft:dispenser", _v[1]]], "#%02x%02x%02x" % _v[2])
shutil.rmtree(OUT, ignore_errors=True)
for d in (BP + "/blocks", BP + "/recipes", BP + "/scripts", BP + "/item_catalog", RP + "/textures/blocks", RP + "/texts", RP + "/models/blocks", BP + "/entities", RP + "/entity", RP + "/models/entity"): os.makedirs(d)
def dump(p, j): json.dump(j, open(p, "w"), indent=1)
dump(BP + "/manifest.json", {"format_version": 2, "header": {"name": "Fun Blocks", "description": "Flushing toilet, speaker, easy command block and shared hearts.", "uuid": U + "01", "version": VERSION, "min_engine_version": [1, 26, 0]},
    "modules": [{"type": "data", "uuid": U + "02", "version": VERSION}, {"type": "script", "language": "javascript", "uuid": U + "03", "version": VERSION, "entry": "scripts/fun.js"}],
    "dependencies": [{"module_name": "@minecraft/server", "version": "2.10.0"}, {"module_name": "@minecraft/server-ui", "version": "2.2.0"}, {"uuid": U + "11", "version": VERSION}]})
dump(RP + "/manifest.json", {"format_version": 2, "header": {"name": "Fun Blocks (resources)", "description": "Textures and models for Fun Blocks. Made locally.", "uuid": U + "11", "version": VERSION, "min_engine_version": [1, 26, 0]},
    "modules": [{"type": "resources", "uuid": U + "12", "version": VERSION}]})
shutil.copy(HERE + "/fun.js", BP + "/scripts/fun.js")
# ---------------------------------------------------------------- textures
random.seed(4)
def tex(name, base, jitter=4):
    im = Image.new("RGBA", (16, 16)); px = im.load()
    for x in range(16):
        for y in range(16): j = random.randint(-jitter, jitter); px[x, y] = tuple(max(0, min(255, c + j)) for c in base) + (255,)
    TEX[name] = im; return im, ImageDraw.Draw(im)
TEX = {}
tex("porcelain", (242, 243, 246), 3); tex("chrome", (176, 182, 192), 6); tex("seat", (222, 224, 230), 2)
_, d = tex("water", (62, 130, 226), 8); [d.arc((k, k, 15 - k, 15 - k), 30 + 50 * k, 200 + 50 * k, (170, 212, 255, 255)) for k in (1, 3, 5)]
_, d = tex("speaker_side", (44, 44, 50)); d.rectangle((0, 0, 15, 15), outline=(26, 26, 30, 255))
for n, cone in (("speaker_front", (96, 98, 108)), ("speaker_on", (70, 220, 255))):
    _, d = tex(n, (44, 44, 50)); d.rectangle((0, 0, 15, 15), outline=(26, 26, 30, 255))
    d.ellipse((5, 1, 10, 6), fill=(22, 22, 26, 255), outline=cone + (255,)); d.ellipse((3, 7, 12, 15), fill=(22, 22, 26, 255), outline=cone + (255,)); d.ellipse((6, 10, 9, 12), fill=cone + (255,))
for n, (a, b) in {"command_side": ((199, 122, 63), (120, 66, 28)), "command_on": ((104, 196, 96), (40, 110, 40))}.items():
    _, d = tex(n, a, 6); d.rectangle((0, 0, 15, 15), outline=b + (255,)); d.rectangle((3, 3, 12, 12), fill=(58, 46, 42, 255), outline=b + (255,))
    for x, y, c in ((5, 5, (255, 92, 92)), (9, 5, (255, 216, 84)), (5, 9, (96, 216, 120)), (9, 9, (96, 170, 255))): d.rectangle((x, y, x + 1, y + 1), fill=c + (255,))
HEART = ["..XX.XX..", ".XXXXXXX.", ".XXXXXXX.", "..XXXXX..", "...XXX...", "....X...."]
for n, bg, c in (("heart_off", (84, 84, 92), (150, 150, 158)), ("heart_on", (250, 220, 226), (222, 30, 52))):
    _, d = tex(n, bg, 4); d.rectangle((0, 0, 15, 15), outline=tuple(int(v * .6) for v in bg) + (255,))
    for y, r in enumerate(HEART):
        for x, ch in enumerate(r):
            if ch == "X": d.rectangle((3 + x, 4 + int(y * 1.3), 3 + x, 5 + int(y * 1.3)), fill=c + (255,))
tex("wood", (112, 78, 44), 10); tex("fireball", (206, 84, 236), 40)
for k, (_, _, a, b) in WEAPONS.items(): tex(k, a, 6); tex(k + "_trim", b, 6)
for n, im in TEX.items(): im.save(RP + f"/textures/blocks/fun_{n}.png")
dump(RP + "/textures/terrain_texture.json", {"resource_pack_name": "fun", "texture_name": "atlas.terrain", "padding": 8, "num_mip_levels": 4, "texture_data": {f"fun_{n}": {"textures": f"textures/blocks/fun_{n}"} for n in TEX}})
dump(RP + "/blocks.json", {"format_version": "1.21.40", "fun:toilet": {"sound": "stone"}, "fun:speaker": {"sound": "wood"}, "fun:command_block": {"sound": "metal"}, "fun:heart_link": {"sound": "wood"}, **{"fun:" + k: {"sound": "metal"} for k in WEAPONS}})
open(RP + "/texts/en_US.lang", "w").write("".join(f"tile.fun:{k}.name={v[0]}\n" for k, v in BLOCKS.items())); dump(RP + "/texts/languages.json", ["en_US"])
# ---------------------------------------------------------------- toilet model (front = -z)
def cube(o, s, mat): return {"origin": o, "size": s, "uv": {f: {"uv": [0, 0], "uv_size": [16, 16], "material_instance": mat} for f in ("north", "south", "east", "west", "up", "down")}}
P, C, W, T = "porcelain", "chrome", "water", "seat"
body = [cube([-4, 0, -3], [8, 4, 8], P), cube([-5, 4, -6], [10, 2, 11], P),                                   # foot, bowl floor
        cube([-5, 6, -6], [2, 4, 11], P), cube([3, 6, -6], [2, 4, 11], P), cube([-3, 6, -6], [6, 4, 2], P), cube([-3, 6, 2], [6, 4, 3], P),   # bowl walls
        cube([-5.5, 10, -6.5], [2.5, 1, 11], T), cube([3, 10, -6.5], [2.5, 1, 11], T), cube([-3, 10, -6.5], [6, 1, 2.5], T), cube([-3, 10, 2], [6, 1, 2.5], T),                # seat ring
        cube([-6, 8, 4.5], [12, 7, 3.5], P), cube([-6.5, 15, 4], [13, 1, 4], P), cube([-5, 12, 4], [3, 1, 0.5], C)]                          # tank, lid, handle
bones = [{"name": "body", "pivot": [0, 0, 0], "cubes": body}] + [{"name": n, "pivot": [0, 0, 0], "cubes": [cube([-3, 6, -4], [6, h, 6], W)]} for n, h in (("w3", 3), ("w2", 2), ("w1", 0.6))]
dump(RP + "/models/blocks/fun_toilet.geo.json", {"format_version": "1.21.0", "minecraft:geometry": [{"description": {"identifier": "geometry.fun_toilet", "texture_width": 16, "texture_height": 16, "visible_bounds_width": 2, "visible_bounds_height": 2, "visible_bounds_offset": [0, 0.5, 0]}, "bones": bones}]})
# ---------------------------------------------------------------- weapon model (front = -z): carriage with wheels, barrel raised a little
M, R, WD = "metal", "trim", "wood"
def tilt(c): c["pivot"] = [0, 8, 2]; c["rotation"] = [12, 0, 0]; return c
gun = [cube([-6, 2, -5], [2, 4, 11], WD), cube([4, 2, -5], [2, 4, 11], WD), cube([-4, 3, -3], [8, 2, 8], WD)] + [cube([x, 0, z], [1.5, 5, 5], WD) for x in (-7.5, 6) for z in (-6, 2)] \
    + [tilt(cube([-3, 5, -8], [6, 6, 15], M)), tilt(cube([-3.6, 4.4, -8], [7.2, 7.2, 2], R)), tilt(cube([-3.6, 4.4, 0], [7.2, 7.2, 2], R)), tilt(cube([-1.5, 6.5, 7], [3, 3, 1], R))]
dump(RP + "/models/blocks/fun_cannon.geo.json", {"format_version": "1.21.0", "minecraft:geometry": [{"description": {"identifier": "geometry.fun_cannon", "texture_width": 16, "texture_height": 16, "visible_bounds_width": 2, "visible_bounds_height": 2, "visible_bounds_offset": [0, 0.5, 0]}, "bones": [{"name": "body", "pivot": [0, 0, 0], "cubes": gun}]}]})
# ---------------------------------------------------------------- dragon fireball (the vanilla one cannot be created by scripts)
dump(BP + "/entities/fireball.json", {"format_version": "1.21.0", "minecraft:entity": {"description": {"identifier": "fun:fireball", "is_spawnable": False, "is_summonable": True}, "components": {
    "minecraft:type_family": {"family": ["fun_fireball", "inanimate"]}, "minecraft:collision_box": {"width": 0.4, "height": 0.4}, "minecraft:physics": {}, "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": False},
    "minecraft:projectile": {"on_hit": {"remove_on_hit": {}}, "power": 1.6, "gravity": 0.02, "inertia": 1, "liquid_inertia": 0.8, "anchor": 1, "offset": [0, 0, 0], "uncertainty_base": 0, "uncertainty_multiplier": 0, "catch_fire": False},
    "minecraft:despawn": {"despawn_from_distance": {}}}}})
dump(RP + "/models/entity/fun_fireball.geo.json", {"format_version": "1.12.0", "minecraft:geometry": [{"description": {"identifier": "geometry.fun_fireball", "texture_width": 16, "texture_height": 16, "visible_bounds_width": 2, "visible_bounds_height": 2, "visible_bounds_offset": [0, 0.5, 0]},
    "bones": [{"name": "body", "pivot": [0, 4, 0], "cubes": [{"origin": [-4, 0, -4], "size": [8, 8, 8], "uv": {f: {"uv": [0, 0], "uv_size": [16, 16]} for f in ("north", "south", "east", "west", "up", "down")}}]}]}]})
dump(RP + "/entity/fun_fireball.entity.json", {"format_version": "1.10.0", "minecraft:client_entity": {"description": {"identifier": "fun:fireball", "materials": {"default": "entity"}, "textures": {"default": "textures/blocks/fun_fireball"}, "geometry": {"default": "geometry.fun_fireball"}, "render_controllers": ["controller.render.default"]}}})
# ---------------------------------------------------------------- blocks
ROT = [("north", 0), ("west", 90), ("south", 180), ("east", 270)]
def mi(t, m="opaque"): return {"texture": "fun_" + t, "render_method": m}
def block(name, comps, states=None, perms=(), facing=True):
    d = {"identifier": "fun:" + name, "menu_category": {"category": "items"}}
    if facing: d["traits"] = {"minecraft:placement_direction": {"enabled_states": ["minecraft:cardinal_direction"], "y_rotation_offset": 180}}
    if states: d["states"] = states
    pr = [{"condition": f"q.block_state('minecraft:cardinal_direction') == '{n}'", "components": {"minecraft:transformation": {"rotation": [0, r, 0]}}} for n, r in ROT] if facing else []
    c = {"minecraft:destructible_by_mining": {"seconds_to_destroy": 0.8}, "minecraft:destructible_by_explosion": {"explosion_resistance": 6}, "minecraft:map_color": BLOCKS[name][2], f"fun:{name}": {}, **comps}
    dump(BP + f"/blocks/{name}.json", {"format_version": "1.26.0", "minecraft:block": {"description": d, "components": c, "permutations": pr + list(perms)}})
F = "q.block_state('fun:flush')"
block("toilet", {"minecraft:geometry": {"identifier": "geometry.fun_toilet", "bone_visibility": {"w3": F + " == 0 || " + F + " == 1", "w2": F + " == 2 || " + F + " == 5", "w1": F + " == 3 || " + F + " == 4"}},
      "minecraft:material_instances": {"*": mi("porcelain"), "porcelain": mi("porcelain"), "chrome": mi("chrome"), "water": mi("water"), "seat": mi("seat")},
      "minecraft:collision_box": {"origin": [-6, 0, -7], "size": [12, 10, 15]}, "minecraft:selection_box": {"origin": [-7, 0, -7], "size": [14, 16, 15]}, "minecraft:light_dampening": 0, "minecraft:redstone_consumer": {"min_power": 1}}, {"fun:flush": [0, 1, 2, 3, 4, 5]})
full = {"minecraft:geometry": "minecraft:geometry.full_block"}
block("speaker", {**full, "minecraft:material_instances": {"*": mi("speaker_side"), "north": mi("speaker_front")}, "minecraft:redstone_consumer": {"min_power": 1}}, {"fun:on": [False, True]},
      [{"condition": "q.block_state('fun:on')", "components": {"minecraft:material_instances": {"*": mi("speaker_side"), "north": mi("speaker_on")}, "minecraft:light_emission": 6}}])
block("command_block", {**full, "minecraft:material_instances": {"*": mi("command_side")}, "minecraft:redstone_consumer": {"min_power": 1}}, {"fun:on": [False, True]},
      [{"condition": "q.block_state('fun:on')", "components": {"minecraft:material_instances": {"*": mi("command_on")}, "minecraft:light_emission": 8}}], facing=False)
block("heart_link", {**full, "minecraft:tick": {"interval_range": [40, 40], "looping": True}, "minecraft:material_instances": {"*": mi("heart_off")}}, {"fun:on": [False, True]},
      [{"condition": "q.block_state('fun:on')", "components": {"minecraft:material_instances": {"*": mi("heart_on")}, "minecraft:light_emission": 10}}], facing=False)
for k in WEAPONS:
    block(k, {"minecraft:geometry": {"identifier": "geometry.fun_cannon"}, "minecraft:material_instances": {"*": mi(k), "metal": mi(k), "trim": mi(k + "_trim"), "wood": mi("wood")}, "minecraft:destructible_by_explosion": False,
              "minecraft:collision_box": {"origin": [-7, 0, -8], "size": [14, 11, 16]}, "minecraft:selection_box": {"origin": [-8, 0, -8], "size": [16, 13, 16]}, "minecraft:light_dampening": 0, "minecraft:redstone_consumer": {"min_power": 1}})
for k, (nm, rec, _) in BLOCKS.items():
    ing = {}; [ing.__setitem__(i, ing.get(i, 0) + 1) for i in rec[0]]
    dump(BP + f"/recipes/{k}.json", {"format_version": "1.21.0", "minecraft:recipe_shapeless": {"description": {"identifier": f"fun:{k}_recipe"}, "tags": ["crafting_table"], "ingredients": [{"item": i, "count": n} for i, n in ing.items()], "unlock": [{"item": rec[0][0]}], "result": {"item": f"fun:{k}"}}})
dump(BP + "/item_catalog/crafting_item_catalog.json", {"format_version": "1.21.60", "minecraft:crafting_items_catalog": {"categories": [{"category_name": "items", "groups": [{"group_identifier": {"icon": "fun:toilet", "name": "fun:fun_blocks"}, "items": ["fun:" + k for k in BLOCKS]}]}]}})
open(RP + "/texts/en_US.lang", "a").write("fun:fun_blocks=Fun Blocks\n")
sheet = Image.new("RGBA", (16 * len(TEX), 16)); [sheet.paste(im, (16 * i, 0)) for i, im in enumerate(TEX.values())]; sheet.resize((sheet.width * 8, 128), 0).save(HERE + "/textures_preview.png")
print("built", VERSION, list(BLOCKS))
