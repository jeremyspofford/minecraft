#!/usr/bin/env python3
"""Write the train add-on files: resource pack tools/cw_trains_RP (client entity, geometry, texture, render controller), the behaviour entity inside tools/claude-chat-bridge-pack/entities,
and the runtime data module scripts/trains_data.js.   usage: PYTHONPATH=pylibs python3 trains_pack.py <trains.json from trains_data.py>
Car model: 10 blocks long, 3 wide, 3.2 high, symmetric (cab ends on both sides), local origin = centre of the car on the rail top, model front = -z."""
import json, os, sys
from PIL import Image
RPVER = [1, 0, 6]                                        # bump when the look changes: clients cache packs by uuid+version
HERE = os.path.dirname(os.path.abspath(__file__)); RP = HERE + "/cw_trains_RP"
SW = {"white": (236, 236, 238), "blue": (30, 78, 168), "dark": (52, 52, 58), "glass": (38, 58, 88), "light": (172, 172, 178), "yellow": (255, 232, 120), "red": (205, 30, 30), "black": (22, 22, 24), "sky": (110, 165, 228), "silver": (205, 208, 214), "gold": (225, 180, 40)}
ORDER = list(SW)
def uv(color):
    i = ORDER.index(color); x, y = (i % 8) * 8 + 3, (i // 8) * 8 + 3
    return {f: {"uv": [x, y], "uv_size": [2, 2]} for f in ("north", "south", "east", "west", "up", "down")}
cubes = []
def box(x, y, z, w, h, d, color): cubes.append({"origin": [x, y, z], "size": [w, h, d], "uv": uv(color)})
L = 160; H = L // 2                                       # 10 blocks = 160 px
box(-20, 2, -H, 40, 6, L, "dark")                          # chassis
for zc in (-52, 52):                                       # bogies
    box(-19, 0, zc - 14, 38, 6, 28, "black"); box(-26, 2, zc - 12, 4, 4, 24, "dark"); box(22, 2, zc - 12, 4, 4, 24, "dark")
# OPEN body, round 2 (the user, 2026-11-19: "make the walls of the train lower, maybe no walls at all other than the corners"; round 1 was "make the walls shorter, still hard to see, maybe no walls besides the column parts"):
# floor, a 5 px kerb with a livery stripe along the floor edge (about 1/3 block, below the bench top), FOUR corner posts only (no pillars between the seat bays, no back rests, no end beams), roof, low cab ends
box(-22, 8, -H + 2, 44, 2, L - 4, "light")                 # floor
for sx in (-1, 1):
    x0 = 22 if sx > 0 else -24
    box(x0, 8, -H, 2, 4, L, "blue"); box(x0, 12, -H, 2, 1, L, "sky")                     # kerb (5 px tall incl. the stripe)
    for zc in (-H + 2, H - 2): box(x0, 13, zc - 2, 2, 29, 4, "white")                   # corner posts up to the roof, nothing in between
    box(8 if sx > 0 else -20, 10, -H + 8, 12, 4, L - 16, "blue")                        # bench
box(-24, 42, -H, 48, 3, L, "silver")                       # roof
box(-16, 45, -H + 8, 32, 3, L - 16, "light")               # roof crown
box(-6, 40, -H + 10, 12, 2, L - 20, "yellow")              # ceiling light strip
for sz in (-1, 1):                                         # cab ends: 5 px kerb panel with the lights, open above (no header beam); low gangway apron
    z0 = -H - 0.1 if sz < 0 else H - 1.9
    zf = z0 - 0.3 if sz < 0 else z0 + 1.9
    box(-24, 8, z0, 48, 5, 2, "silver")
    box(-20, 8.5, zf, 8, 4, 0.4, "yellow"); box(12, 8.5, zf, 8, 4, 0.4, "yellow"); box(-4, 8.5, zf, 8, 4, 0.4, "red")
    box(-16, 8, -H - 8 if sz < 0 else H, 32, 5, 8, "black")
geo = {"format_version": "1.12.0", "minecraft:geometry": [{"description": {"identifier": "geometry.cw_train_car", "texture_width": 64, "texture_height": 64, "visible_bounds_width": 14, "visible_bounds_height": 5, "visible_bounds_offset": [0, 1.6, 0]},
       "bones": [{"name": "cw_pitch", "pivot": [0, 0, 0], "cubes": cubes}]}]}   # pivot (0,0,0) = centre of the car on the rail top; rotated about X by the client animation from the entity property cw:pitch (nose down +), exactly like the coaster car
ent = {"format_version": "1.10.0", "minecraft:client_entity": {"description": {"identifier": "cw:train_car", "materials": {"default": "entity_alphatest"}, "textures": {"default": "textures/entity/cw_train_car"},
       "geometry": {"default": "geometry.cw_train_car"}, "render_controllers": ["controller.render.cw_train"], "spawn_egg": {"base_color": "#1e4ea8", "overlay_color": "#ecedee"},
       "animations": {"tilt": "animation.cw_train_car.tilt"},
       "scripts": {"pre_animation": ["v.k = math.clamp(q.delta_time * 20, 0, 1);", "v.p = math.lerp(v.p ?? q.property('cw:pitch'), q.property('cw:pitch'), v.k);"], "animate": ["tilt"]}}}}
anim_t = {"format_version": "1.8.0", "animations": {"animation.cw_train_car.tilt": {"loop": True, "bones": {"cw_pitch": {"rotation": ["v.p", 0, 0]}}}}}
rc = {"format_version": "1.8.0", "render_controllers": {"controller.render.cw_train": {"geometry": "Geometry.default", "materials": [{"*": "Material.default"}], "textures": ["Texture.default"]}}}
man = {"format_version": 2, "header": {"name": "Atlantis Metro Trains [RP]", "description": "Passenger train cars for the world's rail network", "uuid": "c7f1e0a2-3b94-4d16-8a5e-6b2d90c4f7a1", "version": RPVER, "min_engine_version": [1, 21, 0]},
       "modules": [{"type": "resources", "uuid": "d2a86b4f-1c3e-4f0b-9e57-0a8c13d5b6e2", "version": [1, 0, 0]}]}
os.makedirs(RP + "/textures/entity", exist_ok=True); os.makedirs(RP + "/animations", exist_ok=True)
json.dump(anim_t, open(RP + "/animations/cw_train_car.animation.json", "w"), indent=1)
json.dump(geo, open(RP + "/models/entity/cw_train_car.geo.json", "w"), indent=1); json.dump(ent, open(RP + "/entity/cw_train_car.entity.json", "w"), indent=1)
json.dump(rc, open(RP + "/render_controllers/cw_train.rc.json", "w"), indent=1); json.dump(man, open(RP + "/manifest.json", "w"), indent=1)
im = Image.new("RGBA", (64, 64), (0, 0, 0, 255)); px = im.load()
for i, k in enumerate(ORDER):
    x0, y0 = (i % 8) * 8, (i // 8) * 8
    for a in range(8):
        for b in range(8): px[x0 + a, y0 + b] = SW[k] + (255,)
im.save(RP + "/textures/entity/cw_train_car.png")
seats = [{"position": [x, 0.55, z]} for z in (-3.6, -2.4, -1.2, 0.0, 1.2, 2.4, 3.6) for x in (-0.85, 0.85)]
bp = {"format_version": "1.21.90", "minecraft:entity": {"description": {"identifier": "cw:train_car", "is_spawnable": False, "is_summonable": True, "is_experimental": False,
      "properties": {"cw:pitch": {"type": "float", "range": [-90.0, 90.0], "default": 0.0, "client_sync": True}}},
      "components": {"minecraft:type_family": {"family": ["cw_train", "inanimate"]}, "minecraft:collision_box": {"width": 3.0, "height": 3.3}, "minecraft:health": {"value": 100, "max": 100},
                     "minecraft:physics": {"has_gravity": False, "has_collision": False}, "minecraft:knockback_resistance": {"value": 1.0}, "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": False},
                     "minecraft:nameable": {"always_show": False, "allow_name_tag_renaming": False},
                     "minecraft:damage_sensor": {"triggers": [{"cause": "all", "deals_damage": "no"}]},
                     "minecraft:rideable": {"seat_count": len(seats), "family_types": ["player", "mob"], "interact_text": "action.interact.ride.minecart", "pull_in_entities": False, "passenger_max_width": 1.2, "crouching_skip_interact": True, "seats": seats},
                     "minecraft:conditional_bandwidth_optimization": {"default_values": {"max_optimized_distance": 80.0, "max_dropped_ticks": 0, "use_motion_prediction_hints": True}}}}}
json.dump(bp, open(HERE + "/claude-chat-bridge-pack/entities/cw_train_car.json", "w"), indent=1)
# ---- lift cabin: open 3x3 platform with posts, roof and railings
cab = []
def cbox(x, y, z, w, h, d, color): cab.append({"origin": [x, y, z], "size": [w, h, d], "uv": uv(color)})
cbox(-24, 0, -24, 48, 4, 48, "dark"); cbox(-22, 4, -22, 44, 1, 44, "light"); cbox(-18, 4.2, -18, 36, 0.4, 36, "gold")
for cx in (-24, 21):
    for cz in (-24, 21): cbox(cx, 4, cz, 3, 44, 3, "silver")
cbox(-24, 48, -24, 48, 4, 48, "silver"); cbox(-20, 52, -20, 40, 2, 40, "light")
for sx in (-1, 1):
    cbox(23 if sx > 0 else -24, 12, -21, 1, 3, 42, "silver"); cbox(-21, 12, 23 if sx > 0 else -24, 42, 3, 1, "silver")
cbox(-6, 46, -6, 12, 2, 12, "yellow")
geo2 = {"format_version": "1.12.0", "minecraft:geometry": [{"description": {"identifier": "geometry.cw_lift_cab", "texture_width": 64, "texture_height": 64, "visible_bounds_width": 5, "visible_bounds_height": 5, "visible_bounds_offset": [0, 1.6, 0]},
        "bones": [{"name": "body", "pivot": [0, 0, 0], "cubes": cab}]}]}
ent2 = {"format_version": "1.10.0", "minecraft:client_entity": {"description": {"identifier": "cw:lift_cab", "materials": {"default": "entity_alphatest"}, "textures": {"default": "textures/entity/cw_train_car"},
        "geometry": {"default": "geometry.cw_lift_cab"}, "render_controllers": ["controller.render.cw_train"], "spawn_egg": {"base_color": "#c8cdd6", "overlay_color": "#e1b428"}}}}
json.dump(geo2, open(RP + "/models/entity/cw_lift_cab.geo.json", "w"), indent=1); json.dump(ent2, open(RP + "/entity/cw_lift_cab.entity.json", "w"), indent=1)
seats2 = [{"position": [x, 0.35, z]} for x in (-0.7, 0.7) for z in (-0.7, 0.7)]
bp2 = json.loads(json.dumps(bp)); bp2["minecraft:entity"]["description"]["identifier"] = "cw:lift_cab"
bp2["minecraft:entity"]["description"].pop("properties", None)       # the lift cab does not tilt
c2 = bp2["minecraft:entity"]["components"]; c2["minecraft:collision_box"] = {"width": 2.9, "height": 3.3}; c2["minecraft:type_family"] = {"family": ["cw_train", "inanimate"]}
c2["minecraft:rideable"] = {"seat_count": 4, "family_types": ["player", "mob"], "interact_text": "action.interact.ride.minecart", "pull_in_entities": False, "passenger_max_width": 1.2, "crouching_skip_interact": True, "seats": seats2}
json.dump(bp2, open(HERE + "/claude-chat-bridge-pack/entities/cw_lift_cab.json", "w"), indent=1)
# ---- roller coaster car (Leviathan): 3 blocks long (48 px), 2.3 wide, open, 2 seats side by side, lap bar; front = -z
cc = []
def kbox(x, y, z, w, h, d, color): cc.append({"origin": [x, y, z], "size": [w, h, d], "uv": uv(color)})
kbox(-14, 0, -22, 28, 4, 44, "dark")                                                   # chassis
for sx in (-1, 1):
    x0 = 14 if sx > 0 else -18
    for zc in (-16, 10): kbox(x0, -2, zc, 4, 7, 8, "black")                            # wheels
kbox(-17, 4, -24, 34, 3, 48, "red")                                                    # floor
for x0 in (-18, 15): kbox(x0, 7, -24, 3, 9, 48, "red"); kbox(x0 - 0.05, 12, -24, 3.1, 2, 48, "white")   # side walls + stripe
kbox(-17, 7, 22, 34, 9, 3, "red")                                                      # tail
kbox(-17, 4, -30, 34, 8, 7, "red"); kbox(-13, 6, -34, 26, 6, 6, "red"); kbox(-4, 8, -35, 8, 3, 1, "yellow")   # nose
kbox(-14, 7, -2, 12, 4, 14, "dark"); kbox(2, 7, -2, 12, 4, 14, "dark")                 # two seats
kbox(-14, 11, 8, 12, 9, 3, "dark"); kbox(2, 11, 8, 12, 9, 3, "dark")                   # backrests
kbox(-15, 15, -10, 30, 2, 2, "silver"); kbox(-1, 8, -10, 2, 8, 2, "silver"); kbox(-15, 8, -10, 2, 8, 2, "silver"); kbox(13, 8, -10, 2, 8, 2, "silver")   # lap bar
geo3 = {"format_version": "1.12.0", "minecraft:geometry": [{"description": {"identifier": "geometry.cw_coaster_car", "texture_width": 64, "texture_height": 64, "visible_bounds_width": 6, "visible_bounds_height": 4, "visible_bounds_offset": [0, 0.8, 0]},
        "bones": [{"name": "cw_pitch", "pivot": [0, 0, 0]}, {"name": "cw_roll", "parent": "cw_pitch", "pivot": [0, 0, 0], "cubes": cc}]}]}   # pitch bone (nose down +) -> roll bone (right side down +): driven by the entity properties cw:pitch / cw:roll
ent3 = {"format_version": "1.10.0", "minecraft:client_entity": {"description": {"identifier": "cw:coaster_car", "materials": {"default": "entity_alphatest"}, "textures": {"default": "textures/entity/cw_train_car"},
        "geometry": {"default": "geometry.cw_coaster_car"}, "render_controllers": ["controller.render.cw_train"], "spawn_egg": {"base_color": "#cd1e1e", "overlay_color": "#ecedee"},
        "animations": {"tilt": "animation.cw_coaster_car.tilt"},
        "scripts": {"pre_animation": ["v.k = math.clamp(q.delta_time * 20, 0, 1);", "v.p = math.lerp(v.p ?? q.property('cw:pitch'), q.property('cw:pitch'), v.k);", "v.r = math.lerp(v.r ?? q.property('cw:roll'), q.property('cw:roll'), v.k);"],
                    "animate": ["tilt"]}}}}
anim3 = {"format_version": "1.8.0", "animations": {"animation.cw_coaster_car.tilt": {"loop": True, "bones": {"cw_pitch": {"rotation": ["v.p", 0, 0]}, "cw_roll": {"rotation": [0, 0, "-v.r"]}}}}}
os.makedirs(RP + "/animations", exist_ok=True)
json.dump(anim3, open(RP + "/animations/cw_coaster_car.animation.json", "w"), indent=1)
json.dump(geo3, open(RP + "/models/entity/cw_coaster_car.geo.json", "w"), indent=1); json.dump(ent3, open(RP + "/entity/cw_coaster_car.entity.json", "w"), indent=1)
seats3 = [{"position": [-0.45, 0.42, 0.1]}, {"position": [0.45, 0.42, 0.1]}]
bp3 = json.loads(json.dumps(bp)); bp3["minecraft:entity"]["description"]["identifier"] = "cw:coaster_car"
bp3["minecraft:entity"]["description"]["properties"] = {"cw:pitch": {"type": "float", "range": [-90.0, 90.0], "default": 0.0, "client_sync": True}, "cw:roll": {"type": "float", "range": [-90.0, 90.0], "default": 0.0, "client_sync": True}}
c3 = bp3["minecraft:entity"]["components"]; c3["minecraft:collision_box"] = {"width": 2.2, "height": 1.8}; c3["minecraft:type_family"] = {"family": ["cw_coaster", "inanimate"]}
c3["minecraft:rideable"] = {"seat_count": 2, "family_types": ["player", "mob"], "interact_text": "action.interact.ride.minecart", "pull_in_entities": False, "passenger_max_width": 1.2, "crouching_skip_interact": True, "seats": seats3}
json.dump(bp3, open(HERE + "/claude-chat-bridge-pack/entities/cw_coaster_car.json", "w"), indent=1)
data = json.load(open(sys.argv[1]))
open(HERE + "/claude-chat-bridge-pack/scripts/trains_data.js", "w").write("// generated by tools/trains_pack.py from trains_data.py\nexport const TRAINS = " + json.dumps(data, separators=(",", ":")) + ";\n")
print("cubes", len(cubes), "seats", len(seats), "data bytes", os.path.getsize(HERE + "/claude-chat-bridge-pack/scripts/trains_data.js"))
