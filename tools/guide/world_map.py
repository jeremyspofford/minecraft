#!/usr/bin/env python3
"""Satellite picture of the world from a top-down survey (tools/guide/survey_lab.js, run in a lab server).
usage: PYTHONPATH=tools/pylibs python3 tools/guide/world_map.py parse <lab console log> [<more logs>]   -> survey.npz (block and height of every 2nd column, 4th outside)
       PYTHONPATH=tools/pylibs python3 tools/guide/world_map.py picture                   -> out/world_map.png (labelled map to look at outside the game) and out/area.png (wide view for finding building sites)"""
import math, os, re, sys, zlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
COL = [("deepslate", (70, 70, 76)), ("water|kelp|seagrass|coral|sea_pickle|bubble", (48, 92, 176)), ("red_sand", (190, 102, 40)), ("sandstone", (216, 202, 152)), ("sand", (222, 208, 158)), ("snow|powder", (244, 248, 252)), ("packed_ice|blue_ice|ice", (160, 196, 248)), ("lava|magma|fire", (232, 96, 20)),
       ("grass_block|short_grass|tall_grass|fern|flower|tulip|dandelion|poppy|daisy|allium|orchid|bluet|cornflower|lily|bush|clover", (112, 164, 72)), ("jungle_leaves|jungle_l|bamboo|vine|cocoa|melon", (46, 122, 34)), ("spruce_leaves|spruce_l", (58, 92, 62)), ("birch_leaves", (112, 144, 78)), ("dark_oak_leaves", (52, 98, 36)), ("cherry_leaves", (238, 170, 200)), ("azalea", (104, 130, 60)), ("leaves|moss", (70, 122, 48)),
       ("dirt|podzol|mud|farmland|rooted", (130, 94, 64)), ("gravel", (136, 130, 128)), ("cobble|andesite|stone_brick|stone$|stone_|tuff|furnace", (128, 128, 130)), ("diorite|calcite|quartz|white_|bone|iron_block|birch", (230, 228, 222)), ("granite", (154, 108, 88)), ("basalt|blackstone|black_|obsidian|coal", (38, 36, 42)), ("light_gray", (156, 158, 154)), ("gray_", (84, 88, 92)),
       ("terracotta", (160, 96, 70)), ("brick", (150, 90, 74)), ("prismarine|cyan_|warped", (64, 148, 148)), ("light_blue", (110, 176, 222)), ("blue_", (56, 70, 170)), ("red_|crimson|nether", (162, 44, 40)), ("orange_|copper|acacia", (214, 120, 50)), ("yellow|gold|hay|wheat|glowstone|shroom|sponge", (240, 198, 64)), ("lime|slime|emerald", (112, 192, 56)), ("green|cactus", (84, 110, 36)), ("purple|magenta|amethyst|purpur|chorus", (150, 80, 180)), ("pink", (236, 150, 180)), ("brown|spruce|oak|jungle|log|wood|plank|chest|barrel|crafting|bookshelf|fence", (122, 90, 54)), ("lantern|lamp|torch|end_rod|froglight", (250, 226, 150)), ("glass", (180, 210, 230))]
COL += [("neon:pink|neon:red", (255, 60, 150)), ("neon:cyan|neon:blue", (60, 200, 255)), ("neon:purple", (170, 90, 255)), ("neon:lime", (140, 255, 80)), ("neon:", (255, 210, 70)), ("blackstone", (52, 48, 56)), ("gray_concrete", (90, 94, 100))]
RX = [(re.compile(k), np.array(v, float)) for k, v in COL]
def colour(n):
    n = n.split(":")[-1]
    for r, c in RX:
        if r.search(n): return c
    h = zlib.crc32(n.encode()); return np.array((110 + h % 60, 110 + (h >> 8) % 60, 110 + (h >> 16) % 60), float)
X1, Z1, X2, Z2 = -896, -896, 1024, 896                                             # surveyed box
def parse(*logs):
    W, H = (X2 - X1) // 2, (Z2 - Z1) // 2; ids = np.full((H, W), -1, np.int16); ys = np.full((H, W), -999, np.int16); fl = ys.copy(); glob = {}; miss = 0     # fl = floor under water
    for log in logs:
        names = {}
        for l in open(log, errors="replace"):
            m = re.search(r"\[SVD\] (\d+) (\S+)", l)
            if m: names[int(m[1])] = glob.setdefault(m[2], len(glob)); continue
            m = re.search(r"\[SV\] (-?\d+) (-?\d+) (\d) (\S+)", l)
            if not m: continue
            x, z, s = int(m[1]), int(m[2]), int(m[3]); k = s // 2; r = (z - Z1) // 2
            for i, c in enumerate(m[4].split(",")):
                if ":" not in c: continue
                p = c.split(":"); q = (x - X1) // 2 + i * k; ids[r:r + k, q:q + k] = names[int(p[0], 36)]; ys[r:r + k, q:q + k] = int(p[1]); fl[r:r + k, q:q + k] = int(p[-1])
    np.savez_compressed(HERE + "/survey.npz", ids=ids, ys=ys, fl=fl, names=np.array(list(glob))); print("kinds", len(glob), "unfilled", int((ids < 0).sum()))
def picture(x1, z1, x2, z2, size):
    """RGB image of the box, `size` pixels wide"""
    d = np.load(HERE + "/survey.npz"); ids, ys = d["ids"], d["ys"].astype(float); C = np.array([colour(n) for n in d["names"]] + [np.array((200, 200, 200.))])
    a, b, c, e = (z1 - Z1) // 2, (z2 - Z1) // 2, (x1 - X1) // 2, (x2 - X1) // 2; ids, ys = ids[a:b, c:e], ys[a:b, c:e]; im = C[ids]
    water = np.array(["water" in n or "kelp" in n or "seagrass" in n for n in d["names"]] + [False])[ids]
    dy = np.clip(ys - np.roll(np.roll(ys, 1, 0), 1, 1), -6, 6); dy[0] = 0; dy[:, 0] = 0; sh = np.where(water, 1.0, 1 + dy * .045); im = np.clip(im * sh[..., None], 0, 255).astype(np.uint8)
    h = round(size * (z2 - z1) / (x2 - x1)); return Image.fromarray(im).resize((size, h), Image.LANCZOS if size > im.shape[1] else Image.BOX)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def label(d, pts, size, dot, cats, bounds):
    """pins with names: pts = [(px, py, text, category)], names are moved round the pin until they do not cover each other"""
    f = ImageFont.truetype(FONT, size); col = {c[0]: c[2] for c in cats}; used = [(x - dot, y - dot, x + dot, y + dot) for x, y, _, _ in pts]; out = []
    for x, y, t, c in sorted(pts, key=lambda p: -len(p[2])):
        w = d.textlength(t, f); h = size * 1.1; best = None
        for r in range(1, 14):
            for k in range(16):
                a = k * math.pi / 8; q = dot + 3 + (r - 1) * size * .55; cx, cy = x + math.cos(a) * (q + w / 2), y + math.sin(a) * (q + h / 2); b = (cx - w / 2 - 2, cy - h / 2 - 1, cx + w / 2 + 2, cy + h / 2 + 1)
                if b[0] < bounds[0] or b[1] < bounds[1] or b[2] > bounds[2] or b[3] > bounds[3]: continue
                hit = sum(max(0, min(b[2], u[2]) - max(b[0], u[0])) * max(0, min(b[3], u[3]) - max(b[1], u[1])) for u in used)
                if hit == 0: best = b; break
                if best is None: best = b
            else: continue
            break
        used.append(best); out.append((x, y, t, c, best))
    for x, y, t, c, b in out:
        cx, cy = min(max(x, b[0]), b[2]), min(max(y, b[1]), b[3])
        if math.hypot(cx - x, cy - y) > dot + 5: d.line((x, y, cx, cy), fill=(255, 255, 255), width=max(1, size // 8)); 
    for x, y, t, c, b in out:
        d.ellipse((x - dot, y - dot, x + dot, y + dot), fill=col[c], outline=(255, 255, 255), width=max(1, dot // 3)); d.text((b[0] + 2, (b[1] + b[3]) / 2), t, (255, 255, 255), f, anchor="lm", stroke_width=max(2, size // 6), stroke_fill=(16, 20, 30))
def overlay(*files):
    """put finished builds on the survey (files written by tools/areas/kit.topmap), so the maps show them without a new survey"""
    import json
    d = np.load(HERE + "/survey.npz"); ids, ys, fl, names = d["ids"], d["ys"], d["fl"], list(d["names"]); n = 0
    for f in files:
        for x, z, y, b in json.load(open(f)):
            if b not in names: names.append(b)
            q = (z - Z1) // 2, (x - X1) // 2; ids[q], ys[q], fl[q] = names.index(b), y, y; n += 1
    np.savez_compressed(HERE + "/survey.npz", ids=ids, ys=ys, fl=fl, names=np.array(names)); print("overlay cells", n)
if __name__ == "__main__":
    if sys.argv[1] == "parse": parse(*sys.argv[2:])
    elif sys.argv[1] == "overlay": overlay(*sys.argv[2:])
    else:
        from places import P, CATS, HUB
        os.makedirs(HERE + "/out", exist_ok=True); x1, z1, x2, z2 = -540, -490, 1000, 720; S = 2926; k = S / (x2 - x1); im = picture(x1, z1, x2, z2, S); d = ImageDraw.Draw(im)
        label(d, [((p[3] - x1) * k, (p[5] - z1) * k, p[1], p[2]) for p in P + [HUB] if p[0] not in ("station", "tour", "stratdeck", "dungeon")], 24, 9, CATS, (4, 4, S - 4, im.height - 4)); im.save(HERE + "/out/world_map.png")
        im = picture(X1, Z1, X2, Z2, 1920); d = ImageDraw.Draw(im)
        for v in range(-800, 1001, 200): d.line(((v - X1), 0, (v - X1), im.height), fill=(255, 255, 255)); d.line((0, v - Z1, 1920, v - Z1), fill=(255, 255, 255)); d.text((v - X1 + 3, 3), f"x {v}", (255, 255, 0)); d.text((3, v - Z1 + 3), f"z {v}", (255, 255, 0))
        im.save(HERE + "/out/area.png")
