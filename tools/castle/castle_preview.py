"""Isometric and top pictures of a Scene, to look at a build before it is placed."""
import zlib
from PIL import Image, ImageDraw
COL = {"water": (52, 98, 190), "grass_block": (104, 158, 70), "dirt": (134, 96, 67), "oxidized_cut_copper": (80, 170, 140), "stone_bricks": (124, 124, 126), "mossy": (108, 124, 92), "andesite": (138, 138, 140), "gold": (245, 205, 60), "red": (180, 40, 38), "blue": (50, 70, 180),
       "yellow": (240, 190, 50), "dark_oak": (70, 46, 24), "spruce": (114, 84, 50), "terracotta": (216, 190, 170), "lantern": (255, 220, 120), "tnt_cannon": (230, 40, 30), "arrow_launcher": (170, 110, 50), "dragon_cannon": (170, 40, 220), "snow_cannon": (230, 245, 255), "wind_cannon": (90, 230, 210),
       "cobble": (112, 112, 112), "gravel": (132, 126, 124), "hay": (200, 170, 30), "glass": (150, 200, 240), "iron": (190, 190, 190), "deepslate": (60, 60, 66), "bookshelf": (150, 110, 60), "quartz": (236, 232, 224), "wool": (220, 220, 220), "birch": (200, 184, 130)}
def col(n):
    n = n.split(":")[-1]
    for k, c in COL.items():
        if k in n: return c
    h = zlib.crc32(n.encode()); return (90 + h % 100, 90 + (h >> 8) % 100, 90 + (h >> 16) % 100)
def render(S, CX, CZ, G, out, R=59, s=5):
    import itertools
    def iso(name, cut, flip):
        im = Image.new("RGB", (4 * R * s + 60, 4 * R * s // 2 + 100 * s), (168, 205, 240)); d = ImageDraw.Draw(im); ox = im.width // 2; oy = 78 * s
        for a, b in itertools.product(range(-R, R + 1), repeat=2):
            u, v = (a, b) if not flip else (-a, -b)
            for y in range(G - 6, cut + 1):
                n = S.get(CX + u, y, CZ + v)
                if n in ("void", "minecraft:air"): continue
                g = lambda du, dy, dv: S.get(CX + u + (du if not flip else -du), y + dy, CZ + v + (dv if not flip else -dv)) in ("void", "minecraft:air")
                t, l, r = y == cut or g(0, 1, 0), g(0, 0, 1), g(1, 0, 0)
                if not (t or l or r): continue
                c = col(n); px, py = ox + (a - b) * s, oy + (a + b) * s // 2 - (y - G) * s
                if t: d.polygon([(px, py - s), (px + s, py - s // 2), (px, py), (px - s, py - s // 2)], fill=c)
                if l: d.polygon([(px - s, py - s // 2), (px, py), (px, py + s), (px - s, py + s // 2)], fill=tuple(int(k * .78) for k in c))
                if r: d.polygon([(px + s, py - s // 2), (px, py), (px, py + s), (px + s, py + s // 2)], fill=tuple(int(k * .6) for k in c))
        im.save(f"{out}/preview_{name}.png")
    iso("front", G + 72, False); iso("back", G + 72, True); iso("ground", G + 4, False); iso("first", G + 14, False); iso("second", G + 24, False)
