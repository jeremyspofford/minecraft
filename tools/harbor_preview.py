"""Preview images of a Harbor Canvas: top-down map and a south elevation.  Needs PIL (PYTHONPATH=<pylibs>)."""
import hashlib
from PIL import Image
import harbor_build as H

KEY = [("water", (40, 90, 200)), ("glass", (170, 210, 235)), ("grass", (90, 160, 70)), ("leaves", (40, 110, 40)), ("dirt_path", (150, 120, 80)), ("dirt", (120, 85, 55)), ("sand", (225, 215, 150)),
       ("black_concrete", (40, 40, 45)), ("yellow_concrete", (240, 200, 40)), ("red_concrete", (170, 40, 40)), ("white_concrete", (240, 240, 240)), ("gray_concrete", (90, 90, 95)),
       ("light_gray", (160, 160, 165)), ("blue_concrete", (50, 80, 190)), ("orange_concrete", (230, 120, 30)), ("green_concrete", (60, 150, 60)), ("brown_concrete", (110, 75, 45)), ("cyan", (40, 160, 170)),
       ("polished_andesite", (140, 140, 140)), ("smooth_stone", (170, 170, 170)), ("stone_brick", (125, 125, 125)), ("bricks", (160, 80, 60)), ("quartz", (235, 230, 225)), ("gravel", (130, 125, 120)),
       ("dark_oak", (65, 45, 25)), ("spruce", (110, 80, 45)), ("oak", (170, 135, 80)), ("wool", (230, 230, 230)), ("sea_lantern", (200, 240, 230)), ("lantern", (250, 210, 120)), ("iron", (150, 150, 155)),
       ("rail", (120, 90, 70)), ("cobblestone", (110, 110, 110)), ("barrel", (120, 90, 50)), ("terracotta", (190, 120, 90)), ("sandstone", (215, 200, 150)), ("log", (90, 65, 40)), ("fence", (140, 110, 70)), ("ladder", (140, 110, 70))]
def col(name):
    n = name.replace("minecraft:", "")
    for k, c in KEY:
        if k in n: return c
    h = hashlib.md5(n.encode()).digest(); return (80 + h[0] % 120, 80 + h[1] % 120, 80 + h[2] % 120)

def render(cv, base, box=(-245, 95, -96, 215), S=4, clip=None):
    x1, z1, x2, z2 = box
    top = {}; col_by_y = {}
    for (i, j), s in cv.t.items():
        x0, z0 = H.tile_origin(i, j)
        for lx in range(H.P):
            for lz in range(H.P):
                ymax = (clip(x0 + lx, z0 + lz) + H.YOFF) if clip else s.sy - 1
                for y in range(min(s.sy - 1, ymax), -1, -1):
                    i_ = s.cells[s.idx(lx, y, lz)]
                    if i_ > 0:
                        nm = s.palette[i_][0]
                        top[(x0 + lx, z0 + lz)] = (y - H.YOFF, nm); break
                for y in range(s.sy):
                    i_ = s.cells[s.idx(lx, y, lz)]
                    if i_ > 0: col_by_y.setdefault((x0 + lx, y - H.YOFF), []).append((z0 + lz, s.palette[i_][0]))
    im = Image.new("RGB", ((x2 - x1 + 1) * S, (z2 - z1 + 1) * S), (60, 120, 60)); px = im.load()
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            e = H.E(x, z)
            if (x, z) in top:
                y, nm = top[(x, z)]; c = col(nm)
                if y > H.G + 1: c = tuple(max(0, min(255, int(v * (0.75 + 0.012 * min(y, 30))))) for v in c)
            elif (x, z) in H.PROT: c = (200, 60, 200) if (x, z) in H.RAIL else (120, 120, 120)
            elif (x, z) in H.OCC: c = (150, 110, 70)
            elif e <= -2: c = (30, 70 + max(-40, e * 4) + 40, 190 + max(-60, e * 4) + 20)
            else: c = (95, 150, 75)
            for a in range(S):
                for b in range(S): px[(x - x1) * S + a, (z - z1) * S + b] = c
    im.save(base + "_top.png")
    # south elevation: looking north from z=z2, nearest (largest z) block per (x,y)
    H_ = 60; im2 = Image.new("RGB", ((x2 - x1 + 1) * S, H_ * S), (170, 205, 235)); p2 = im2.load()
    for x in range(x1, x2 + 1):
        for y in range(-6, H_ - 6):
            lst = col_by_y.get((x, y))
            if lst:
                z, nm = max(lst); c = col(nm)
                for a in range(S):
                    for b in range(S): p2[(x - x1) * S + a, (H_ - 1 - (y + 6)) * S + b] = c
    im2.save(base + "_south.png")
    print("preview:", base + "_top.png", base + "_south.png")


def section(cv, base, axis, c, a1, a2, y1=-4, y2=50, S=8):
    """vertical section: axis 'z' = plane z=c seen from the south (x horizontal a1..a2); axis 'x' = plane x=c seen from the west (z horizontal)"""
    W = (a2 - a1 + 1) * S; Hh = (y2 - y1 + 1) * S
    im = Image.new("RGB", (W, Hh), (170, 205, 235)); px = im.load()
    for a in range(a1, a2 + 1):
        for y in range(y1, y2 + 1):
            x, z = (a, c) if axis == "z" else (c, a)
            b = cv.get(x, y, z)
            if b in ("void", "minecraft:air"): continue
            cc = col(b)
            for i in range(S):
                for j in range(S): px[(a - a1) * S + i, (y2 - y) * S + j] = cc
    im.save(base)
    print("section:", base)


def slice_h(cv, base, y, box, S=6):
    """horizontal slice: the block at canvas level y (g6) for every (x,z) in box; air/void = background"""
    x1, z1, x2, z2 = box
    im = Image.new("RGB", ((x2 - x1 + 1) * S, (z2 - z1 + 1) * S), (30, 50, 80)); px = im.load()
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            b = cv.get(x, y, z)
            if b in ("void", "minecraft:air"): continue
            c = col(b)
            for a in range(S):
                for d in range(S): px[(x - x1) * S + a, (z - z1) * S + d] = c
    im.save(base); print("slice:", base)
