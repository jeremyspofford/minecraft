#!/usr/bin/env python3
"""Build the "Boom TNT" add-on (BP + RP) and the kid-world-only "Boom Layer" BP.

Output: tools/boom/out/{boom_tnt_BP, boom_tnt_RP, boom_layer_BP}
Kinds (index matters: the layer script and the entity property use it):
  0 regular (= vanilla minecraft:tnt), 1 lightning, 2 fire, 3 mega, 4 frost, 5 chicken, 6 jump, 7 cluster
"""
import json, os, shutil, struct, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

VERSION = [1, 2, 0]
SERVER_API = "2.10.0"
UUID = {
    "bp": "3b0f6a52-8c1d-4e27-9a64-5d2e8f1c7b01", "bp_data": "3b0f6a52-8c1d-4e27-9a64-5d2e8f1c7b02",
    "bp_script": "3b0f6a52-8c1d-4e27-9a64-5d2e8f1c7b03",
    "rp": "3b0f6a52-8c1d-4e27-9a64-5d2e8f1c7b11", "rp_res": "3b0f6a52-8c1d-4e27-9a64-5d2e8f1c7b12",
    "layer": "3b0f6a52-8c1d-4e27-9a64-5d2e8f1c7b21", "layer_script": "3b0f6a52-8c1d-4e27-9a64-5d2e8f1c7b22",
}

# name, display name, rgb, extra recipe ingredients, glyph (5 rows x 4 cols on the white band... we use 4 rows)
KINDS = [
    ("regular", "TNT", (219, 40, 30), None, None),
    ("lightning", "Lightning TNT", (235, 200, 35), [{"item": "minecraft:lightning_rod"}],
     ["..##", ".##.", "####", ".##.", "##.."]),
    ("fire", "Fire TNT", (240, 110, 20), [{"item": "minecraft:coal"}],
     [".#..", ".##.", "####", "####", ".##."]),
    ("mega", "Mega TNT", (120, 35, 160), [{"item": "minecraft:tnt", "count": 3}, {"item": "minecraft:gunpowder"}],
     ["#..#", "####", "#..#", "#..#", "#..#"]),
    ("frost", "Frost TNT", (110, 195, 240), [{"item": "minecraft:snowball"}],
     ["#.#.", ".#..", "####", ".#..", "#.#."]),
    ("chicken", "Chicken TNT", (215, 175, 110), [{"item": "minecraft:egg"}],
     [".##.", "####", "####", "####", ".##."]),
    ("jump", "Jump TNT", (85, 195, 70), [{"item": "minecraft:slime_ball"}],
     [".##.", "####", ".##.", ".##.", ".##."]),
    ("cluster", "Cluster TNT", (95, 95, 100), [{"item": "minecraft:gunpowder", "count": 2}],
     ["#..#", "....", ".##.", "....", "#..#"]),
    ('confetti', 'Confetti TNT', (230, 90, 174), [{"item": 'minecraft:firework_rocket'}],
     ['#..#', '.##.', '####', '.##.', '#..#']),
    ('garden', 'Garden TNT', (34, 130, 82), [{"item": 'minecraft:dandelion'}],
     ['.##.', '####', '.##.', '..#.', '.##.']),
    ('glow', 'Glow TNT', (240, 169, 68), [{"item": 'minecraft:glowstone_dust'}],
     ['..#.', '.###', '####', '.###', '..#.']),
    ('bubble', 'Bubble TNT', (46, 124, 203), [{"item": 'minecraft:kelp'}],
     ['.##.', '#..#', '#..#', '.##.', '....']),
    ('smoke', 'Smoke TNT', (93, 82, 126), [{"item": 'minecraft:ink_sac'}],
     ['###.', '#...', '.##.', '...#', '.##.']),
    ('frog', 'Frog TNT', (100, 160, 31), [{"item": 'minecraft:waterlily'}],
     ['#..#', '####', '####', '....', '.##.']),
    ('healing', 'Healing TNT', (197, 45, 104), [{"item": 'minecraft:glistering_melon_slice'}],
     ['.#..', '.#..', '####', '.#..', '.#..']),
    ('speed', 'Speed TNT', (32, 190, 171), [{"item": 'minecraft:sugar'}],
     ['##..', '.##.', '..##', '.##.', '##..']),
    # 1.2.0
    ('storm', 'Thunderstorm TNT', (60, 70, 130), [{"item": 'minecraft:copper_block'}, {"item": 'minecraft:redstone'}, {"item": 'minecraft:gunpowder'}],
     ['####', '####', '.#..', '##..', '#...']),
    ('thunder', 'Thunder Ring TNT', (250, 225, 90), [{"item": 'minecraft:glowstone'}, {"item": 'minecraft:redstone'}, {"item": 'minecraft:gunpowder'}],
     ['.##.', '#..#', '#..#', '.##.', '....']),
    ('zap', 'Zap TNT', (150, 240, 255), [{"item": 'minecraft:amethyst_shard'}, {"item": 'minecraft:redstone'}, {"item": 'minecraft:gunpowder'}],
     ['...#', '..#.', '####', '.#..', '#...']),
    ('vortex', 'Vortex TNT', (35, 20, 60), [{"item": 'minecraft:ender_pearl'}, {"item": 'minecraft:redstone'}, {"item": 'minecraft:gunpowder'}],
     ['###.', '#..#', '#.##', '#...', '####']),
    ('tornado', 'Tornado TNT', (170, 180, 185), [{"item": 'minecraft:feather'}, {"item": 'minecraft:redstone'}, {"item": 'minecraft:gunpowder'}],
     ['####', '.##.', '..#.', '.#..', '..#.']),
    ('drill', 'Drill TNT', (130, 100, 70), [{"item": 'minecraft:iron_pickaxe'}, {"item": 'minecraft:redstone'}, {"item": 'minecraft:gunpowder'}],
     ['####', '####', '.##.', '.##.', '..#.']),
    ('rainbow', 'Rainbow TNT', (240, 80, 80), [{"item": 'minecraft:red_dye'}, {"item": 'minecraft:redstone'}, {"item": 'minecraft:gunpowder'}],
     ['.##.', '#..#', '#..#', '#..#', '....']),
    ('fireworks', 'Fireworks TNT', (50, 60, 170), [{"item": 'minecraft:paper'}, {"item": 'minecraft:redstone'}, {"item": 'minecraft:gunpowder'}],
     ['#.#.', '.#.#', '#.#.', '.#..', '.#..']),
    ('treasure', 'Treasure TNT', (225, 180, 30), [{"item": 'minecraft:gold_ingot'}, {"item": 'minecraft:redstone'}, {"item": 'minecraft:gunpowder'}],
     ['####', '#..#', '####', '#..#', '####']),
    ('pumpkin', 'Pumpkin TNT', (225, 125, 25), [{"item": 'minecraft:pumpkin'}, {"item": 'minecraft:redstone'}, {"item": 'minecraft:gunpowder'}],
     ['..#.', '####', '#.##', '####', '#..#']),
    ('snowman', 'Snowman TNT', (225, 235, 245), [{"item": 'minecraft:snow'}, {"item": 'minecraft:redstone'}, {"item": 'minecraft:gunpowder'}],
     ['.##.', '.##.', '####', '####', '.##.']),
    ('bunny', 'Bunny TNT', (190, 150, 120), [{"item": 'minecraft:carrot'}, {"item": 'minecraft:redstone'}, {"item": 'minecraft:gunpowder'}],
     ['#..#', '#..#', '####', '####', '.##.']),
    ('volcano', 'Volcano TNT', (150, 30, 15), [{"item": 'minecraft:magma_cream'}, {"item": 'minecraft:redstone'}, {"item": 'minecraft:gunpowder'}],
     ['..#.', '.#..', '.##.', '####', '####']),
]


def png(path, w, h, px):
    raw = b"".join(b"\x00" + bytes(c for p in px[y * w:(y + 1) * w] for c in p) for y in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(data)


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def tex_side(c, glyph):
    px = []
    for y in range(16):
        for x in range(16):
            if 5 <= y <= 10:  # white label band
                col = (235, 235, 228, 255)
                gx, gy = x - 6, y - 5
                if glyph and 0 <= gx < 4 and 0 <= gy < 5 and glyph[gy][gx] == "#":
                    col = (25, 25, 25, 255)
                elif not glyph and y in (7, 8) and x in (3, 4, 5, 7, 8, 10, 11, 12):  # "TNT"-ish marks
                    col = (25, 25, 25, 255)
            else:
                col = shade(c, 0.78 if x % 4 in (0, 3) else 1.0) + (255,)
            px.append(col)
    return px


def tex_top(c):
    px = []
    for y in range(16):
        for x in range(16):
            d = max(abs(x - 7.5), abs(y - 7.5))
            if d < 2:
                col = (40, 40, 40, 255)  # fuse
            elif d < 6:
                col = (200, 200, 195, 255)
            else:
                col = shade(c, 0.9) + (255,)
            px.append(col)
    return px


def tex_bottom(c):
    return [shade(c, 0.6 if (x + y) % 5 == 0 else 0.75) + (255,) for y in range(16) for x in range(16)]


def entity_tex(c, glyph):
    """64x32 box-uv texture for one 16x16x16 cube (top at (16,0), bottom at (32,0), sides at y=16)."""
    side, top, bot = tex_side(c, glyph), tex_top(c), tex_bottom(c)
    px = [(0, 0, 0, 0)] * (64 * 32)
    def blit(src, ox, oy):
        for y in range(16):
            for x in range(16):
                px[(oy + y) * 64 + ox + x] = src[y * 16 + x]
    blit(top, 16, 0); blit(bot, 32, 0)
    for ox in (0, 16, 32, 48):
        blit(side, ox, 16)
    return px


def wj(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=2)


def build():
    shutil.rmtree(OUT, ignore_errors=True)
    bp, rp, lay = (os.path.join(OUT, n) for n in ("boom_tnt_BP", "boom_tnt_RP", "boom_layer_BP"))

    # ---------- manifests
    wj(f"{rp}/manifest.json", {"format_version": 2, "header": {
        "name": "Boom TNT (resources)", "description": "Textures for Boom TNT. Made locally, no network access.",
        "uuid": UUID["rp"], "version": VERSION, "min_engine_version": [1, 26, 0]},
        "modules": [{"type": "resources", "uuid": UUID["rp_res"], "version": VERSION}]})
    wj(f"{bp}/manifest.json", {"format_version": 2, "header": {
        "name": "Boom TNT", "description": "28 kinds of TNT. Craft with TNT and a specialty ingredient.",
        "uuid": UUID["bp"], "version": VERSION, "min_engine_version": [1, 26, 0]},
        "modules": [{"type": "data", "uuid": UUID["bp_data"], "version": VERSION},
                    {"type": "script", "language": "javascript", "uuid": UUID["bp_script"], "version": VERSION,
                     "entry": "scripts/boom.js"}],
        "dependencies": [{"module_name": "@minecraft/server", "version": SERVER_API},
                         {"uuid": UUID["rp"], "version": VERSION}]})
    wj(f"{lay}/manifest.json", {"format_version": 2, "header": {
        "name": "Boom Layer", "description": "Kid world only: turns the block under the surface into TNT, 100x100 zones per TNT kind.",
        "uuid": UUID["layer"], "version": VERSION, "min_engine_version": [1, 26, 0]},
        "modules": [{"type": "script", "language": "javascript", "uuid": UUID["layer_script"], "version": VERSION,
                     "entry": "scripts/layer.js"}],
        "dependencies": [{"module_name": "@minecraft/server", "version": SERVER_API},
                         {"uuid": UUID["bp"], "version": VERSION}]})

    # ---------- RP
    terrain = {"resource_pack_name": "boom", "texture_name": "atlas.terrain", "padding": 8, "num_mip_levels": 4,
               "texture_data": {}}
    lang = ["boom:itemGroup.name.tnt=Boom TNT", "entity.boom:primed_tnt.name=Lit TNT"]
    blocks_json = {"format_version": "1.21.40"}
    for i, (k, disp, c, _, g) in enumerate(KINDS):
        png(f"{rp}/textures/entity/boom_{k}.png", 64, 32, entity_tex(c, g))
        if i == 0:
            continue
        png(f"{rp}/textures/blocks/boom_{k}_side.png", 16, 16, tex_side(c, g))
        png(f"{rp}/textures/blocks/boom_{k}_top.png", 16, 16, tex_top(c))
        png(f"{rp}/textures/blocks/boom_{k}_bottom.png", 16, 16, tex_bottom(c))
        for f in ("side", "top", "bottom"):
            terrain["texture_data"][f"boom_{k}_{f}"] = {"textures": f"textures/blocks/boom_{k}_{f}"}
        lang.append(f"tile.boom:{k}_tnt.name={disp}")
        blocks_json[f"boom:{k}_tnt"] = {"sound": "grass"}
    wj(f"{rp}/textures/terrain_texture.json", terrain)
    wj(f"{rp}/blocks.json", blocks_json)
    os.makedirs(f"{rp}/texts", exist_ok=True)
    open(f"{rp}/texts/en_US.lang", "w").write("\n".join(lang) + "\n")
    wj(f"{rp}/texts/languages.json", ["en_US"])
    wj(f"{rp}/models/entity/boom_primed.geo.json", {"format_version": "1.12.0", "minecraft:geometry": [{
        "description": {"identifier": "geometry.boom_primed", "texture_width": 64, "texture_height": 32,
                        "visible_bounds_width": 2, "visible_bounds_height": 2, "visible_bounds_offset": [0, 0.5, 0]},
        "bones": [{"name": "root", "pivot": [0, 0, 0],
                   "cubes": [{"origin": [-8, 0, -8], "size": [16, 16, 16], "uv": [0, 0]}]}]}]})
    tex_keys = {f"k{i}": f"textures/entity/boom_{k}" for i, (k, *_r) in enumerate(KINDS)}
    wj(f"{rp}/entity/boom_primed_tnt.entity.json", {"format_version": "1.10.0", "minecraft:client_entity": {
        "description": {"identifier": "boom:primed_tnt", "materials": {"default": "entity_alphatest"},
                        "textures": tex_keys, "geometry": {"default": "geometry.boom_primed"},
                        "render_controllers": ["controller.render.boom_primed"]}}})
    wj(f"{rp}/render_controllers/boom_primed.render_controllers.json", {"format_version": "1.10.0",
        "render_controllers": {"controller.render.boom_primed": {
            "arrays": {"textures": {"Array.kinds": [f"Texture.k{i}" for i in range(len(KINDS))]}},
            "geometry": "Geometry.default", "materials": [{"*": "Material.default"}],
            "textures": ["Array.kinds[q.property('boom:kind')]"],
            "overlay_color": {"r": 1.0, "g": 1.0, "b": 1.0,
                              "a": "math.mod(q.life_time, 0.5) < 0.25 ? 0.55 : 0.0"}}}})

    # ---------- BP
    wj(f"{bp}/item_catalog/crafting_item_catalog.json", {"format_version": "1.21.130", "minecraft:crafting_items_catalog": {
        "categories": [{"category_name": "items", "groups": [{
            "group_identifier": {"icon": "boom:lightning_tnt", "name": "boom:itemGroup.name.tnt"},
            "items": [f"boom:{k}_tnt" for k, *_r in KINDS[1:]]}]}]}})
    for i, (k, disp, c, extra, _g) in enumerate(KINDS):
        if i == 0:
            continue
        wj(f"{bp}/blocks/{k}_tnt.json", {"format_version": "1.21.90", "minecraft:block": {
            "description": {"identifier": f"boom:{k}_tnt", "menu_category": {"category": "items"}},
            "components": {
                "minecraft:geometry": "minecraft:geometry.full_block",
                "minecraft:material_instances": {
                    "*": {"texture": f"boom_{k}_side", "render_method": "opaque"},
                    "up": {"texture": f"boom_{k}_top", "render_method": "opaque"},
                    "down": {"texture": f"boom_{k}_bottom", "render_method": "opaque"}},
                "minecraft:destructible_by_mining": {"seconds_to_destroy": 0},
                "minecraft:destructible_by_explosion": {"explosion_resistance": 0},
                "minecraft:map_color": "#%02x%02x%02x" % c,
                "boom:tnt": {}}}})
        wj(f"{bp}/recipes/{k}_tnt.json", {"format_version": "1.20.10", "minecraft:recipe_shapeless": {
            "description": {"identifier": f"boom:{k}_tnt_recipe"}, "tags": ["crafting_table"],
            "unlock": [{"item": "minecraft:tnt"}],
            "ingredients": [{"item": "minecraft:tnt"}] + extra + (
                [{"item": "minecraft:redstone"}, {"item": "minecraft:copper_ingot"}] if k in {"chicken", "frost", "glow", "confetti", "jump"} else []
            ), "result": {"item": f"boom:{k}_tnt"}}})
    wj(f"{bp}/entities/boom_primed_tnt.json", {"format_version": "1.21.90", "minecraft:entity": {
        "description": {"identifier": "boom:primed_tnt", "is_spawnable": False, "is_summonable": True,
                        "properties": {"boom:kind": {"type": "int", "range": [0, len(KINDS) - 1], "default": 1,
                                                     "client_sync": True}}},
        "components": {
            "minecraft:collision_box": {"width": 0.98, "height": 0.98},
            "minecraft:physics": {}, "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": True},
            "minecraft:damage_sensor": {"triggers": {"cause": "all", "deals_damage": "no"}},
            "minecraft:fire_immune": {},
            "minecraft:type_family": {"family": ["boom_tnt", "inanimate"]}}}})
    shutil.copy(os.path.join(HERE, "boom.js"), _mk(f"{bp}/scripts") + "/boom.js")
    shutil.copy(os.path.join(HERE, "layer.js"), _mk(f"{lay}/scripts") + "/layer.js")
    print("built", OUT)


def _mk(d):
    os.makedirs(d, exist_ok=True)
    return d


if __name__ == "__main__":
    build()
