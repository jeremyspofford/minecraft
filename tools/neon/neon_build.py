#!/usr/bin/env python3
"""Build the "Neon" add-on: glowing blocks, animated adverts, casino signs, news TVs, a small TV and free-play lucky machines (runtime neon.js).
usage: PYTHONPATH=tools/pylibs python3 tools/neon/neon_build.py   (bump VERSION when anything changes: clients cache packs by uuid + version)"""
import json, math, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from PIL import Image, ImageDraw, ImageFont
from designs import *
OUT = HERE + "/out"; BP, RP = OUT + "/neon_BP", OUT + "/neon_RP"; VERSION = [1, 0, 0]; U = "5a0e7c94-2b1d-4f63-9c8e-d471f6a2b3"; T = 32
shutil.rmtree(OUT, ignore_errors=True); [os.makedirs(d) for d in (BP + "/blocks", BP + "/scripts", BP + "/item_catalog", RP + "/textures/blocks", RP + "/texts")]
def dump(p, j): json.dump(j, open(p, "w"), indent=None, separators=(",", ":"))
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"; font = lambda n: ImageFont.truetype(FONT, n)
def fit(d, text, w, h, big=60):
    for n in range(big, 5, -1):
        b = d.multiline_textbbox((0, 0), text, font(n), spacing=1, align="center")
        if b[2] - b[0] <= w and b[3] - b[1] <= h: return font(n)
    return font(6)
def mix(a, b, t): return tuple(int(p + (q - p) * t) for p, q in zip(a, b))
def pic(d, k, x, y, s, f):                                                    # small pictures, s = size, f = frame
    e = lambda a, b, c, g, col: d.ellipse((x + a * s, y + b * s, x + c * s, y + g * s), fill=col); r = lambda a, b, c, g, col: d.rectangle((x + a * s, y + b * s, x + c * s, y + g * s), fill=col); p = lambda pts, col: d.polygon([(x + a * s, y + b * s) for a, b in pts], fill=col)
    o = .04 * math.sin(f * math.pi / 2)
    if k == "can": r(.28, .1 + o, .72, .92 + o, (230, 30, 50)); r(.28, .4 + o, .72, .58 + o, (255, 255, 255)); r(.33, .04 + o, .67, .1 + o, (200, 205, 215))
    elif k == "burger": e(.08, .12 + o, .92, .7 + o, (214, 140, 60)); r(.08, .42 + o, .92, .5 + o, (90, 200, 70)); r(.08, .5 + o, .92, .62 + o, (110, 58, 30)); r(.08, .62 + o, .92, .68 + o, (255, 210, 50)); r(.1, .68 + o, .9, .84 + o, (214, 140, 60))
    elif k == "car": p([(.02, .6 + o), (.2, .36 + o), (.7, .32 + o), (.98, .56 + o), (.9, .7 + o), (.08, .7 + o)], (255, 210, 40)); p([(.28, .4 + o), (.62, .36 + o), (.74, .52 + o), (.24, .54 + o)], (30, 50, 80)); r(.1, .74 + o, .35, .8 + o, (80, 230, 255)); r(.62, .74 + o, .87, .8 + o, (80, 230, 255))
    elif k == "robot": r(.22, .2, .78, .66, (190, 196, 210)); r(.3, .32, .43, .44, (60, 230, 255) if f % 4 else (30, 40, 60)); r(.57, .32, .7, .44, (60, 230, 255) if f % 4 else (30, 40, 60)); r(.36, .54, .64, .59, (40, 44, 60)); r(.47, .06, .53, .2, (190, 196, 210)); e(.42, .0, .58, .12, (255, 60, 80)); r(.3, .7, .7, .96, (150, 156, 172))
    elif k == "moon": e(.1, .1, .9, .9, (236, 232, 200)); e(.28, .26, .46, .44, (200, 196, 166)); e(.55, .5, .77, .72, (200, 196, 166)); e(.35, .62, .47, .74, (200, 196, 166))
    elif k == "creeper": r(.14, .14, .86, .86, (70, 190, 70)); r(.26, .28, .42, .46, (10, 30, 10)); r(.58, .28, .74, .46, (10, 30, 10)); r(.42, .46, .58, .7, (10, 30, 10)); r(.32, .56, .42, .8, (10, 30, 10)); r(.58, .56, .68, .8, (10, 30, 10))
    elif k == "flag":
        r(.1, .06, .16, .96, (200, 200, 210))
        for a in range(6):
            for b in range(4): yy = .1 + b * .13 + .03 * math.sin(a + f * 1.57); r(.16 + a * .13, yy, .29 + a * .13, yy + .13, (250, 250, 250) if (a + b) % 2 else (20, 20, 24))
    elif k == "bowl": p([(.06, .5), (.94, .5), (.74, .9), (.26, .9)], (220, 50, 50)); r(.06, .46, .94, .52, (255, 220, 130)); [d.line([(x + (a + .04 * math.sin(b + f * 1.57)) * s, y + (.42 - b * .08) * s) for b in range(5)], fill=(235, 235, 240), width=max(1, int(s * .04))) for a in (.3, .5, .7)]
    elif k == "gem": p([(.5, .95), (.05, .4), (.25, .12), (.75, .12), (.95, .4)], (60, 230, 220)); p([(.5, .95), (.35, .4), (.65, .4)], (190, 255, 250)); p([(.25, .12), (.35, .4), (.05, .4)], (130, 245, 240))
    elif k == "dragon": p([(.5, .5), (.02, .12 + 3 * o), (.2, .6), (.42, .66)], (150, 30, 30)); p([(.5, .5), (.98, .12 + 3 * o), (.8, .6), (.58, .66)], (150, 30, 30)); e(.36, .3, .64, .9, (220, 50, 40)); e(.38, .12, .62, .4, (240, 70, 50)); r(.42, .22, .47, .27, (255, 240, 80)); r(.53, .22, .58, .27, (255, 240, 80))
def ad(a, f, F=8):
    W, H = AW * T, AH * T; im = Image.new("RGB", (W, H)); d = ImageDraw.Draw(im); _, t1, t2, bg, fg, k = a
    for y in range(H): d.line((0, y, W, y), fill=mix(bg, tuple(min(255, c * 2 + 20) for c in bg), y / H))
    for i in range(-2, 8): x = i * 32 + f * 32 / F * 1; d.line((x, 0, x - 30, H), fill=mix(bg, fg, .22), width=5)
    pic(d, k, 4, 22, 50, f); d.text((W / 2, 12), t1, fg if f % 4 != 3 else (255, 255, 255), fit(d, t1, W - 10, 18), anchor="mm")
    words = t2.split(); m = (len(words) + 1) // 2; s = " ".join(words[:m]) + "\n" + " ".join(words[m:]); d.multiline_text((92, 52), s, (255, 255, 255), fit(d, s, 62, 34, 15), anchor="mm", align="center")
    q = f // 4; r = ["OPEN NOW", "LEVEL 2"][q]; d.rectangle((8, 78, W - 9, 91), fill=fg); d.text((W / 2, 85), r, bg, font(11), anchor="mm"); d.rectangle((0, 0, W - 1, H - 1), outline=fg, width=2); return im
def sign(s, f, F=4):
    W, H = SW * T, SH * T; im = Image.new("RGB", (W, H), (14, 10, 24)); d = ImageDraw.Draw(im); _, t, a, b = s; ft = fit(d, t, W - 30, H - 20)
    for o in (3, 2): d.multiline_text((W / 2, H / 2), t, mix((14, 10, 24), a, .22 * (4 - o)), ft, anchor="mm", align="center", spacing=1, stroke_width=o)
    d.multiline_text((W / 2, H / 2), t, mix(a, (255, 255, 255), .25 if f % 2 else 0), ft, anchor="mm", align="center", spacing=1); n = 0
    for x in list(range(4, W, 8)): [d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=b if (x // 8 + f) % 4 < 2 else mix(b, (0, 0, 0), .7)) for y in (4, H - 5)]
    for y in list(range(12, H - 6, 8)): [d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=b if (y // 8 + f) % 4 < 2 else mix(b, (0, 0, 0), .7)) for x in (4, W - 5)]
    return im
TICK = "   +++   ".join(n[2] for n in NEWS) + "   +++   "
def news(f, F=32):
    W, H = AW * T, AH * T; im = Image.new("RGB", (W, H), (16, 24, 56)); d = ImageDraw.Draw(im); n = NEWS[f * len(NEWS) // F]; g = f % 8
    for i in range(0, W, 16): d.line((i, 0, i - 20, 60), fill=(26, 38, 84), width=3)
    d.rectangle((62, 8, 121, 54), fill=mix(n[3], (0, 0, 0), .55), outline=(220, 225, 240)); pic(d, n[4], 72, 11, 40, g)                              # the picture beside the newsreader
    d.ellipse((20, 8, 42, 34), fill=(238, 190, 150)); d.pieslice((18, 4, 44, 28), 180, 360, fill=(70, 40, 24)); d.rectangle((25, 20, 28, 22), fill=(30, 30, 40)); d.rectangle((34, 20, 37, 22), fill=(30, 30, 40))
    d.ellipse((27, 26, 35, 31 if g % 2 else 28), fill=(150, 40, 40)); d.polygon([(8, 62), (14, 40), (25, 35), (37, 35), (48, 40), (54, 62)], fill=(40, 60, 130)); d.polygon([(27, 35), (35, 35), (31, 50)], fill=(250, 250, 250)); d.line((31, 37, 31, 50), fill=n[3], width=3)
    d.rectangle((0, 58, W, 70), fill=n[3]); d.text((4, 64), n[0], (255, 255, 255), font(10), anchor="lm"); d.rectangle((W - 33, 59, W - 2, 69), fill=(255, 255, 255)); d.text((W - 17, 64), "LIVE", (220, 20, 30) if g % 4 < 2 else (120, 120, 130), font(9), anchor="mm")
    d.rectangle((0, 70, W, 83), fill=(245, 246, 250)); d.text((W / 2, 77), n[1], (16, 20, 40), fit(d, n[1], W - 4, 11, 11), anchor="mm")
    d.rectangle((0, 83, W, H), fill=(12, 14, 26)); L = d.textlength(TICK, font(9)); off = f / F * L; [d.text((k * L - off, 90), TICK, (255, 220, 70), font(9), anchor="lm") for k in (0, 1)]; return im
TERR, FLIP = {}, []
def strip(name, frames, ticks=10):
    h = frames[0].size[1]; im = Image.new("RGB", (frames[0].size[0], h * len(frames))); [im.paste(f, (0, i * h)) for i, f in enumerate(frames)]; im.save(RP + f"/textures/blocks/neon_{name}.png"); TERR["neon_" + name] = {"textures": "textures/blocks/neon_" + name}
    if len(frames) > 1: FLIP.append({"flipbook_texture": "textures/blocks/neon_" + name, "atlas_tile": "neon_" + name, "ticks_per_frame": ticks, "blend_frames": False})
def tiles(prefix, frames, w, h, ticks):
    for j in range(h):
        for i in range(w): strip(f"{prefix}_{j * w + i}", [f.crop((i * T, j * T, i * T + T, j * T + T)) for f in frames], ticks)
for i, a in enumerate(ADS): tiles(f"ad{i}", [ad(a, f) for f in range(8)], AW, AH, 8)
for i, s in enumerate(SIGNS): tiles(f"sign{i}", [sign(s, f) for f in range(4)], SW, SH, 8)
tv = [news(f) for f in range(32)]; tiles("tv", tv, AW, AH, 8); strip("tvs", [f.resize((64, 48), 3).crop((0, 0, 64, 48)).resize((32, 32), 3) for f in tv], 8)
case = Image.new("RGB", (16, 16), (24, 24, 30)); ImageDraw.Draw(case).rectangle((0, 0, 15, 15), outline=(50, 50, 62)); strip("case", [case])
for n, c in GLOW.items():
    im = Image.new("RGB", (16, 16), c); d = ImageDraw.Draw(im); d.rectangle((0, 0, 15, 15), outline=mix(c, (0, 0, 0), .25)); d.rectangle((3, 3, 12, 12), fill=mix(c, (255, 255, 255), .45)); strip(n, [im])
def slot(f):
    im = Image.new("RGB", (32, 32), (170, 20, 40)); d = ImageDraw.Draw(im); d.rectangle((0, 0, 31, 31), outline=(255, 210, 70)); d.rectangle((3, 9, 28, 20), fill=(250, 250, 250)); d.text((16, 5), "LUCKY", (255, 230, 90), font(7), anchor="mm")
    for k in range(3): c = [(255, 60, 60), (255, 200, 40), (60, 200, 90), (70, 130, 255)][(f * (k + 1) + k) % 4]; d.ellipse((5 + k * 8, 11, 11 + k * 8, 18), fill=c)
    [d.rectangle((4 + k * 7, 24, 8 + k * 7, 27), fill=(255, 240, 120) if (k + f) % 2 else (120, 90, 30)) for k in range(4)]; return im
im = Image.new("RGB", (32, 32), (58, 62, 74)); d = ImageDraw.Draw(im); d.rectangle((0, 0, 31, 31), outline=(60, 230, 255)); d.polygon([(16, 3), (25, 13), (7, 13)], fill=(120, 255, 120)); d.polygon([(16, 29), (25, 19), (7, 19)], fill=(255, 120, 120)); strip("lift", [im])
strip("slot", [slot(f) for f in range(4)], 12)
dump(RP + "/textures/terrain_texture.json", {"resource_pack_name": "neon", "texture_name": "atlas.terrain", "padding": 8, "num_mip_levels": 4, "texture_data": TERR}); dump(RP + "/textures/flipbook_textures.json", FLIP)
# ---- blocks
ROT = [("north", 0), ("west", 90), ("south", 180), ("east", 270)]; mi = lambda t: {"texture": "neon_" + t, "render_method": "opaque", "ambient_occlusion": 0, "face_dimming": False}
NAMES = {"tv": "News TV (wall tile)", "tv_small": "News TV", "ad": "Billboard (wall tile)", "sign": "Neon Sign (wall tile)", "sign_b": "Neon Sign (wall tile)", "slot": "Lucky Machine (free)", "lift": "Lift Button", **{n: n.capitalize() + " Neon" for n in GLOW}}
def block(name, front, light, states=None, perms=(), facing=True, extra=None):
    d = {"identifier": "neon:" + name, "menu_category": {"category": "construction"}}; m = {"*": mi("case" if facing else front)}
    if facing: d["traits"] = {"minecraft:placement_direction": {"enabled_states": ["minecraft:cardinal_direction"], "y_rotation_offset": 180}}; m["north"] = mi(front)
    if states: d["states"] = states
    pr = [{"condition": f"q.block_state('minecraft:cardinal_direction') == '{n}'", "components": {"minecraft:transformation": {"rotation": [0, r, 0]}}} for n, r in ROT] if facing else []
    dump(BP + f"/blocks/{name}.json", {"format_version": "1.26.0", "minecraft:block": {"description": d, "permutations": pr + list(perms), "components": {"minecraft:geometry": "minecraft:geometry.full_block", "minecraft:material_instances": m, "minecraft:light_emission": light, "minecraft:destructible_by_mining": {"seconds_to_destroy": 0.6}, "minecraft:destructible_by_explosion": {"explosion_resistance": 6}, "minecraft:map_color": "#%02x%02x%02x" % GLOW.get(name, (40, 60, 120)), **(extra or {})}}})
def face(cond, t): return {"condition": cond, "components": {"minecraft:material_instances": {"*": mi("case"), "north": mi(t)}}}
D_, T_ = "q.block_state('neon:d')", "q.block_state('neon:t')"
def st(n): return {"values": {"min": 0, "max": n - 1}}
block("tv", "tv_0", 12, {"neon:t": st(AW * AH)}, [face(f"{T_} == {t}", f"tv_{t}") for t in range(AW * AH)]); block("tv_small", "tvs", 10); block("slot", "slot", 10, extra={"neon:slot": {}}); block("lift", "lift", 8, extra={"neon:lift": {}})
block("ad", "ad0_0", 13, {"neon:d": st(len(ADS)), "neon:t": st(AW * AH)}, [face(f"{D_} == {i} && {T_} == {t}", f"ad{i}_{t}") for i in range(len(ADS)) for t in range(AW * AH)])
for nm, lo, hi in (("sign", 0, 16), ("sign_b", 16, len(SIGNS))): block(nm, f"sign{lo}_0", 13, {"neon:d": st(max(2, hi - lo)), "neon:t": st(SW * SH)}, [face(f"{D_} == {i - lo} && {T_} == {t}", f"sign{i}_{t}") for i in range(lo, hi) for t in range(SW * SH)])
for n in GLOW: block(n, n, 15, facing=False)
dump(RP + "/blocks.json", {"format_version": "1.21.40", **{"neon:" + n: {"sound": "glass"} for n in NAMES}}); open(RP + "/texts/en_US.lang", "w").write("".join(f"tile.neon:{k}.name={v}\n" for k, v in NAMES.items()) + "neon:blocks=Neon and Screens\n"); dump(RP + "/texts/languages.json", ["en_US"])
dump(BP + "/item_catalog/crafting_item_catalog.json", {"format_version": "1.21.60", "minecraft:crafting_items_catalog": {"categories": [{"category_name": "construction", "groups": [{"group_identifier": {"icon": "neon:tv_small", "name": "neon:blocks"}, "items": ["neon:" + n for n in ("tv_small", "slot", "lift", *GLOW)]}]}]}})
for d, u, mods, desc in ((BP, "01", [{"type": "data", "uuid": U + "02", "version": VERSION}, {"type": "script", "language": "javascript", "uuid": U + "03", "version": VERSION, "entry": "scripts/neon.js"}], "Neon blocks, billboards, news TVs and lucky machines."), (RP, "11", [{"type": "resources", "uuid": U + "12", "version": VERSION}], "Pictures for the Neon blocks. Made locally.")):
    dump(d + "/manifest.json", {"format_version": 2, "header": {"name": "Neon" + (" (resources)" if u == "11" else ""), "description": desc, "uuid": U + u, "version": VERSION, "min_engine_version": [1, 26, 0]}, "modules": mods, **({"dependencies": [{"module_name": "@minecraft/server", "version": "2.10.0"}, {"uuid": U + "11", "version": VERSION}]} if u == "01" else {})})
lay = HERE + "/../areas/vegas_layout.json"; show = [json.load(open(lay))["show"]] if os.path.exists(lay) else []
open(BP + "/scripts/neon.js", "w").write(open(HERE + "/neon.js").read().replace("/*SHOW*/[]", json.dumps(show)))
W = 5 * 136; sh = Image.new("RGB", (W, 2 * 104 + 4 * 72 * 2 + 104), (40, 40, 48))
for i, a in enumerate(ADS): sh.paste(ad(a, 1), (4 + i % 5 * 136, 4 + i // 5 * 104))
for i, s in enumerate(SIGNS): sh.paste(sign(s, 1).resize((160, 53), 1), (4 + i % 4 * 168, 212 + i // 4 * 60))
for i in range(4): sh.paste(tv[i * 8 + 2], (4 + i * 136, 520))
sh.resize((W * 2, sh.height * 2), 0).save(OUT + "/pictures.png"); print("built", VERSION, "textures", len(TERR), "flipbooks", len(FLIP))
