#!/usr/bin/env python3
"""Renders of the hell-themed Underworld canvas (top views and sections, PNG via Pillow).  usage: PYTHONPATH=tools/pylibs python3 tools/uw_hell_render.py <outdir>
  plan_<hall>.png    top-most block between floor+1 and the vault of every hall (S1..S4) and of the Erebus floor city, lava red, fire yellow, light blocks not shown
  light_<hall>.png   block light level on the walkable cells (dark -> bright)
  section_*.png      vertical sections through the cavern (x-y at z=52) and the halls"""
import os, sys, math, colorsys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "pylibs"))
import numpy as np
from PIL import Image, ImageDraw
import underworld_build as U, uw_hell as W, harbor_build as H

COL = {"lava": (255, 90, 0), "fire": (255, 220, 40), "soul_fire": (80, 200, 255), "magma": (200, 70, 20), "blackstone": (64, 60, 76), "polished_blackstone": (84, 80, 98), "polished_blackstone_bricks": (96, 92, 112),
       "basalt": (84, 88, 94), "smooth_basalt": (100, 104, 110), "polished_basalt": (116, 120, 126), "nether_brick": (90, 30, 40), "red_nether_brick": (130, 30, 35), "bone_block": (225, 220, 190), "netherrack": (120, 40, 40),
       "crimson_nylium": (160, 30, 50), "warped_nylium": (30, 140, 130), "soul_soil": (80, 62, 50), "soul_sand": (95, 75, 60), "cobbled_deepslate": (90, 92, 100), "deepslate_bricks": (100, 102, 110), "obsidian": (20, 12, 35),
       "crying_obsidian": (80, 20, 160), "gilded_blackstone": (120, 100, 50), "nether_wart_block": (140, 20, 20), "warped_wart_block": (20, 110, 100), "shroomlight": (255, 160, 60), "orange_stained_glass": (255, 140, 40),
       "red_stained_glass": (200, 40, 40), "cyan_stained_glass": (60, 190, 200), "purple_stained_glass": (120, 50, 170), "crimson_planks": (110, 40, 60), "warped_planks": (40, 100, 100), "iron_bars": (120, 120, 125),
       "rail": (200, 180, 120), "crimson_stem": (120, 40, 80), "warped_stem": (30, 120, 120), "cracked_polished_blackstone_bricks": (76, 72, 90), "chiseled_polished_blackstone": (110, 106, 126), "nether_gold_ore": (110, 60, 40),
       "soul_lantern": (90, 220, 230), "lantern": (255, 200, 90), "light_block": (255, 255, 255), "polished_blackstone_wall": (64, 62, 72), "blackstone_wall": (60, 58, 66), "nether_brick_fence": (100, 40, 50),
       "weeping_vines": (180, 30, 40), "pointed_dripstone": (110, 90, 70), "deepslate_tiles": (60, 60, 66), "quartz_ore": (170, 150, 150), "magma_block": (200, 70, 20), "polished_deepslate": (70, 70, 76)}
def col(n):
    if n in COL: return COL[n]
    h = (sum(ord(c) * (i + 3) for i, c in enumerate(n)) % 360) / 360.0
    r, g, b = colorsys.hsv_to_rgb(h, 0.35, 0.45); return (int(r * 255), int(g * 255), int(b * 255))

def clamp(A, box):
    x1, z1, x2, z2 = box; nx, _, nz = A["nm"].shape
    return max(x1, A["x0"]), max(z1, A["z0"]), min(x2, A["x0"] + nx - 1), min(z2, A["z0"] + nz - 1)
def plan(A, box, ya, yb, S, path, title):
    x1, z1, x2, z2 = clamp(A, box); names = A["names"]; nm = A["nm"]; x0, z0 = A["x0"], A["z0"]
    sub = nm[x1 - x0:x2 - x0 + 1, ya + 58:yb + 59, z1 - z0:z2 - z0 + 1]
    air = names.index("air"); lb = names.index("light_block")
    solid = (sub >= 0) & (sub != air) & (sub != lb)
    top = sub.shape[1] - 1 - np.argmax(solid[:, ::-1, :], axis=1)
    has = solid.any(axis=1)
    img = Image.new("RGB", ((x2 - x1 + 1) * S, (z2 - z1 + 1) * S), (0, 0, 0)); d = ImageDraw.Draw(img)
    lut = [col(n) for n in names]
    for ix in range(sub.shape[0]):
        for iz in range(sub.shape[2]):
            if not has[ix, iz]: continue
            c = lut[int(sub[ix, top[ix, iz], iz])]
            sh = 0.75 + 0.25 * (top[ix, iz] / max(1, sub.shape[1] - 1))                              # higher = lighter
            d.rectangle([ix * S, iz * S, ix * S + S - 1, iz * S + S - 1], fill=tuple(min(255, int(v * sh)) for v in c))
    d.text((4, 4), title, fill=(255, 255, 255)); img.save(path)

def light_plan(A, L, st, box, ya, yb, S, path, title):
    x1, z1, x2, z2 = clamp(A, box); x0, z0 = A["x0"], A["z0"]
    img = Image.new("RGB", ((x2 - x1 + 1) * S, (z2 - z1 + 1) * S), (0, 0, 0)); d = ImageDraw.Draw(img)
    for ix in range(x2 - x1 + 1):
        for iz in range(z2 - z1 + 1):
            col_ = L[x1 - x0 + ix, ya + 58:yb + 59, z1 - z0 + iz]; s_ = st[x1 - x0 + ix, ya + 58:yb + 59, z1 - z0 + iz]
            if not s_.any(): continue
            v = int(col_[s_].min()); c = (0, 0, 0) if v == 0 else (min(255, 30 + v * 15), min(255, 15 + v * 10), 20)
            if v == 0: c = (255, 0, 255)
            d.rectangle([ix * S, iz * S, ix * S + S - 1, iz * S + S - 1], fill=c)
    d.text((4, 4), title, fill=(255, 255, 255)); img.save(path)

def section(A, axis, c, box, ya, yb, S, path, title):
    """vertical section: axis 'z' = x-y view at z=c over x box range; axis 'x' = z-y view at x=c"""
    names = A["names"]; nm = A["nm"]; x0, z0 = A["x0"], A["z0"]; a1, a2 = box
    lut = [col(n) for n in names]
    n = a2 - a1 + 1; hgt = yb - ya + 1
    img = Image.new("RGB", (n * S, hgt * S), (0, 0, 0)); d = ImageDraw.Draw(img)
    for i in range(n):
        for j in range(hgt):
            if axis == "z": v = nm[a1 - x0 + i, ya + 58 + j, c - z0]
            else: v = nm[c - x0, ya + 58 + j, a1 - z0 + i]
            if v < 0 or names[int(v)] == "air": continue
            if names[int(v)] == "light_block": continue
            d.rectangle([i * S, (hgt - 1 - j) * S, i * S + S - 1, (hgt - 1 - j) * S + S - 1], fill=lut[int(v)])
    d.text((4, 4), title, fill=(255, 255, 255)); img.save(path)

def main(out):
    os.makedirs(out, exist_ok=True)
    cv, info, rails = U.build(); A = W.canvas_arrays(cv, H); L = W.light_sim(A["op"], A["em"]); st = W.standable(A)
    for k, name in ((1, "S1_lumen"), (2, "S2_crystal"), (3, "S3_forge"), (4, "S4_erebus_gate")):
        c = U.CH[k]; (x1, x2), (z1, z2) = c["x"], c["z"]; y = U.UP.LEVELS[k]
        plan(A, (x1 - 2, z1 - 4, x2 + 2, z2 + 2), y, y + c["h"], 6, os.path.join(out, "plan_%s.png" % name), "%s floor y%d, top-most block above the floor" % (name, y))
        light_plan(A, L, st, (x1 - 2, z1 - 4, x2 + 2, z2 + 2), y + 1, y + 2, 6, os.path.join(out, "light_%s.png" % name), "%s block light on standable cells (magenta = 0)" % name)
    plan(A, (-26, 6, 70, 98), -55, 35, 6, os.path.join(out, "plan_erebus_city.png"), "Erebus floor city, top-most block")
    light_plan(A, L, st, (-26, 6, 70, 98), -55, -54, 6, os.path.join(out, "light_erebus_city.png"), "Erebus floor, block light")
    section(A, "z", 52, (-26, 70), -57, 40, 6, os.path.join(out, "section_cavern_z52.png"), "cavern section x -26..70 at z=52 (y -57..40)")
    section(A, "z", 131, (-34, 78), 19, 34, 6, os.path.join(out, "section_S1_z131.png"), "S1 section z=131")
    section(A, "z", 155, (-34, 78), -29, -10, 6, os.path.join(out, "section_S3_z155.png"), "S3 section z=155 (foundry east, smithy west)")
    section(A, "z", -62, (-34, 78), -53, -36, 6, os.path.join(out, "section_S4_z-62.png"), "S4 section z=-62 (ossuary west, black market east)")
    section(A, "x", 22, (-70, 12), -53, -36, 6, os.path.join(out, "section_S4_x22.png"), "S4 section x=22: boulevard from the arch (right) to the Hellmouth skull (left)")
    print("renders in", out)
if __name__ == "__main__": main(sys.argv[1])
