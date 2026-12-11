"""Build original block-style characters and roaming reindeer for Santa's Village."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "boom"))
from boom_build import png

BP = HERE / "santas_village_BP"
RP = HERE / "santas_village_RP"
VERSION = [1, 0, 0]
RP_ID = "af1b505a-066e-4ad7-a98c-0c29b513296f"
COLORS = {
    "red": (188, 33, 49), "red_dark": (128, 24, 38), "cream": (250, 238, 211),
    "skin": (209, 141, 105), "hair": (116, 66, 39), "black": (39, 31, 36),
    "white": (247, 247, 242), "gold": (255, 190, 63), "green": (40, 129, 71),
    "pine": (31, 87, 57), "brown": (125, 77, 49), "tan": (184, 129, 81),
    "antler": (154, 125, 100), "nose": (233, 39, 52), "eye": (30, 25, 31),
}


def write(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2) + "\n")


def cube(origin, size, color):
    u = list(COLORS).index(color)
    return {"origin": origin, "size": size, "uv": {
        face: {"uv": [u, 0], "uv_size": [1, 1]}
        for face in ("north", "south", "east", "west", "up", "down")
    }}


def bone(name, pivot, cubes):
    return {"name": name, "parent": "body", "pivot": pivot, "cubes": cubes}


def person(kind):
    elf = kind == "elf"
    missus = kind == "mrs_claus"
    coat = "green" if elf else "red"
    dark = "pine" if elf else "red_dark"
    width = 7 if elf else 9
    y = 0 if elf else 5
    body = [
        cube([-width / 2, 8, -2.5], [width, 10 + y, 5], coat),
        cube([-width / 2 - 0.1, 9, -2.6], [width + 0.2, 2, 5.2], "black"),
        cube([-1.2, 9, -2.8], [2.4, 2, 0.4], "gold"),
        cube([-width / 2 - 0.1, 7, -2.6], [width + 0.2, 1, 5.2], "cream"),
        cube([-4, 18 + y, -3.5], [8, 7, 7], "skin"),
        cube([-4, 23 + y, -3.5], [8, 2, 7], "hair" if elf else "white"),
    ]
    for x in (-2.5, 1.5):
        body.append(cube([x, 21 + y, -3.65], [1, 1, 0.2], "eye"))
    if not elf and not missus:
        body.extend((
            cube([-4, 18 + y, -4], [8, 3, 2], "white"),
            cube([-2.5, 16 + y, -4], [5, 2, 2], "white"),
        ))
    if missus:
        body.extend((
            cube([-3, 19 + y, -3.66], [6, 0.5, 0.2], "gold"),
            cube([-3, 24 + y, 1], [6, 3, 4], "white"),
            cube([-5, 4, -3], [10, 6, 6], "red_dark"),
        ))
    else:
        body.extend((
            cube([-4.5, 25 + y, -4], [9, 1.5, 8], "gold" if elf else "white"),
            cube([-4, 26 + y, -3.5], [8, 2, 7], coat),
            cube([-2.5, 28 + y, -2.5], [5, 2, 5], coat),
            cube([-0.5, 30 + y, -0.5], [3, 2, 3], "gold" if elf else "white"),
        ))
    bones = [{"name": "body", "pivot": [0, 0, 0], "cubes": body}]
    for side, sign in (("left", -1), ("right", 1)):
        x = sign * (width / 2 + 1.15)
        bones.append(bone(side + "_arm", [x, 17 + y, 0], [
            cube([x - 1.2, 10 + y, -1.5], [2.4, 8, 3], coat),
            cube([x - 1.25, 9 + y, -1.55], [2.5, 1.5, 3.1], "cream"),
            cube([x - 1.1, 7.5 + y, -1.4], [2.2, 1.5, 2.8], "skin"),
        ]))
        x = sign * 2
        bones.append(bone(side + "_leg", [x, 8, 0], [
            cube([x - 1.6, 2, -1.6], [3.2, 6.5, 3.2], dark),
            cube([x - 1.7, 0, -3], [3.4, 2.5, 5], "black"),
        ]))
    return bones


def reindeer():
    body = [
        cube([-3.5, 9, -7], [7, 7, 15], "brown"),
        cube([-2.75, 10, -8], [5.5, 11, 5.5], "tan"),
        cube([-3, 18, -11.5], [6, 4.5, 6], "brown"),
        cube([-2, 17.8, -14], [4, 2.7, 4.5], "tan"),
        cube([-1.4, 18.1, -14.5], [2.8, 1.8, 1], "nose"),
        cube([-1.5, 13, 8], [3, 2.5, 2.5], "cream"),
    ]
    for sign in (-1, 1):
        x = sign * 2.25
        body.extend((
            cube([x - 0.6, 21, -7.7], [1.2, 6, 1.2], "antler"),
            cube([min(x, x + sign * 2), 25, -7.7], [2, 1.2, 1.2], "antler"),
            cube([x + sign * 2 - 0.55, 25, -7.7], [1.1, 3.5, 1.1], "antler"),
            cube([x - 0.6, 23.2, -10], [1.2, 1.2, 2.8], "antler"),
            cube([x + sign * 0.7 - 0.65, 21, -5.4], [1.3, 2, 2.2], "tan"),
            cube([x + sign * 0.85 - 0.15, 19.7, -10.4], [0.4, 1.35, 1.5], "eye"),
        ))
    bones = [{"name": "body", "pivot": [0, 0, 0], "cubes": body}]
    for side, x in (("left", -2.4), ("right", 2.4)):
        for end, z in (("front", -4.7), ("back", 5.7)):
            bones.append(bone(side + "_" + end, [x, 10, z], [
                cube([x - 1, 1.5, z - 1], [2, 9.5, 2], "brown"),
                cube([x - 1.1, 0, z - 1.3], [2.2, 2, 2.5], "black"),
            ]))
    return bones


def entity(kind, name, bones, width, height, mobile):
    identifier = "santas:" + kind
    components = {
        "minecraft:type_family": {"family": ["santas_resident", "mob"]},
        "minecraft:collision_box": {"width": width, "height": height},
        "minecraft:health": {"value": 20, "max": 20},
        "minecraft:physics": {},
        "minecraft:nameable": {"always_show": False},
        "minecraft:pushable": {"is_pushable": mobile, "is_pushable_by_piston": False},
        "minecraft:persistent": {},
        "minecraft:damage_sensor": {"triggers": {"cause": "all", "deals_damage": "no"}},
        "minecraft:behavior.look_at_player": {"priority": 4, "look_distance": 8},
    }
    if mobile:
        components.update({
            "minecraft:movement": {"value": 0.19 if kind == "reindeer" else 0.15},
            "minecraft:movement.basic": {},
            "minecraft:jump.static": {},
            "minecraft:navigation.walk": {"avoid_water": True, "can_path_over_water": False},
            "minecraft:behavior.random_stroll": {"priority": 6, "speed_multiplier": 0.75, "xz_dist": 5, "y_dist": 2},
        })
    description = {"identifier": identifier, "is_spawnable": True, "is_summonable": True}
    write(BP / f"entities/{kind}.json", {
        "format_version": "1.21.90",
        "minecraft:entity": {"description": description, "components": components},
    })
    client = {
        "identifier": identifier, "materials": {"default": "entity_alphatest"},
        "textures": {"default": "textures/entity/winter_palette"},
        "geometry": {"default": "geometry.santas_" + kind},
        "render_controllers": ["controller.render.default"],
        "spawn_egg": {"base_color": "#8d5541" if kind == "reindeer" else "#a01d30", "overlay_color": "#fbf0cf"},
    }
    if mobile:
        client["animations"] = {"walk": "animation.santas." + ("deer" if kind == "reindeer" else "elf")}
        client["scripts"] = {"animate": [{"walk": "query.modified_move_speed > 0.01"}]}
    write(RP / f"entity/{kind}.entity.json", {
        "format_version": "1.10.0", "minecraft:client_entity": {"description": client},
    })
    write(RP / f"models/entity/{kind}.geo.json", {
        "format_version": "1.12.0",
        "minecraft:geometry": [{
            "description": {"identifier": "geometry.santas_" + kind, "texture_width": 16,
                            "texture_height": 2, "visible_bounds_width": 3,
                            "visible_bounds_height": 3, "visible_bounds_offset": [0, 1.25, 0]},
            "bones": bones,
        }],
    })
    return f"entity.{identifier}.name={name}\nitem.spawn_egg.entity.{identifier}.name=Spawn {name}\n"


def main():
    write(RP / "manifest.json", {
        "format_version": 2,
        "header": {"name": "Santa's Village Characters", "description": "Santa, Mrs. Claus, elves and reindeer",
                   "uuid": RP_ID, "version": VERSION, "min_engine_version": [1, 26, 0]},
        "modules": [{"type": "resources", "uuid": "0af1ccba-3517-42e6-a45a-8308f3aca694", "version": VERSION}],
    })
    manifest = json.loads((BP / "manifest.json").read_text())
    manifest["header"]["version"] = [1, 1, 0]
    manifest["modules"][0]["version"] = [1, 1, 0]
    manifest["dependencies"] = [{"uuid": RP_ID, "version": VERSION}]
    write(BP / "manifest.json", manifest)
    colors = [(*color, 255) for color in COLORS.values()]
    colors += [(0, 0, 0, 255)] * (16 - len(colors))
    png(RP / "textures/entity/winter_palette.png", 16, 2, colors * 2)
    write(RP / "texts/languages.json", ["en_US"])
    names = ""
    for kind, name in (("santa", "Santa Claus"), ("mrs_claus", "Mrs. Claus"), ("elf", "Workshop Elf")):
        names += entity(kind, name, person(kind), 0.65, 2.05 if kind == "elf" else 2.3, kind == "elf")
    names += entity("reindeer", "Reindeer", reindeer(), 0.9, 1.78, True)
    (RP / "texts/en_US.lang").write_text(names, encoding="utf-8")
    animations = {}
    for key, legs in (("elf", ("left_leg", "right_leg", "right_arm", "left_arm")),
                      ("deer", ("left_front", "right_front", "right_back", "left_back"))):
        animations["animation.santas." + key] = {
            "loop": True,
            "bones": {part: {"rotation": [
                ("-" if i % 2 else "") + "math.cos(query.anim_time * 330) * 27", 0, 0
            ]} for i, part in enumerate(legs)},
        }
    write(RP / "animations/winter_walk.animation.json", {"format_version": "1.8.0", "animations": animations})


if __name__ == "__main__":
    main()
