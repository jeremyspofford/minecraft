#!/usr/bin/env python3
"""Giant original Christmas elf sitting on a big bookshelf (KidWorld, near spawn).

Local coords: x 0..47 (left->right as seen from the front), y up, z 0..25 with z=0 the FRONT (the elf faces -z).
Writes out/elf.mcstructure and preview PNGs (front, side, 3/4) to out/.
"""
import math, os, struct, sys, zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from mcstruct import Struct

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
SX, SY, SZ = 48, 72, 26
CX = 24.0  # centre line (voxel centres are i + 0.5)

V = {}  # (x,y,z) -> block


def put(x, y, z, b):
    if 0 <= x < SX and 0 <= y < SY and 0 <= z < SZ:
        V[(x, y, z)] = b


def ellipsoid(c, r, block_fn, only_empty=False):
    cx, cy, cz = c; rx, ry, rz = r
    for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for z in range(int(cz - rz) - 1, int(cz + rz) + 2):
                px, py, pz = x + .5, y + .5, z + .5
                if ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 + ((pz - cz) / rz) ** 2 <= 1:
                    if only_empty and (x, y, z) in V: continue
                    b = block_fn(x, y, z) if callable(block_fn) else block_fn
                    if b: put(x, y, z, b)


def capsule(a, b, r, block_fn):
    ax, ay, az = a; bx, by, bz = b
    L2 = (bx - ax) ** 2 + (by - ay) ** 2 + (bz - az) ** 2
    for x in range(int(min(ax, bx) - r) - 1, int(max(ax, bx) + r) + 2):
        for y in range(int(min(ay, by) - r) - 1, int(max(ay, by) + r) + 2):
            for z in range(int(min(az, bz) - r) - 1, int(max(az, bz) + r) + 2):
                px, py, pz = x + .5, y + .5, z + .5
                t = max(0, min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay) + (pz - az) * (bz - az)) / L2))
                qx, qy, qz = ax + t * (bx - ax), ay + t * (by - ay), az + t * (bz - az)
                if (px - qx) ** 2 + (py - qy) ** 2 + (pz - qz) ** 2 <= r * r:
                    bb = block_fn(x, y, z, t) if callable(block_fn) else block_fn
                    if bb: put(x, y, z, bb)


SKIN, GREEN, RED, WHITE, GOLD = "hardened_clay", "green_concrete", "black_concrete", "white_concrete", "gold_block"
HAIR, BROWN, BLACK, PINK, CHEEK = "brown_concrete", "black_concrete", "black_concrete", "pink_terracotta", "pink_concrete"

# ---------------------------------------------------------------- shelf (z 7..18, y 0..17, x 1..46)
SH_Z0, SH_Z1, SH_TOP = 7, 18, 17
def shelf():
    for x in range(1, 47):
        for y in range(0, SH_TOP + 1):
            for z in range(SH_Z0, SH_Z1 + 1):
                put(x, y, z, "air")
    for x in range(1, 47):
        for z in range(SH_Z0 - 1, SH_Z1 + 1):
            put(x, SH_TOP, z, "dark_oak_planks")              # top board, overhangs 1 at the front
        for z in range(SH_Z0, SH_Z1 + 1):
            put(x, 0, z, "dark_oak_planks")                   # plinth
            put(x, 6, z, "spruce_planks"); put(x, 11, z, "spruce_planks")   # shelves
        for y in range(1, SH_TOP):
            put(x, y, SH_Z1, "spruce_planks")                 # back panel
    for y in range(0, SH_TOP + 1):
        for z in range(SH_Z0, SH_Z1 + 1):
            for x in (1, 2, 45, 46, 23, 24):
                put(x, y, z, "dark_oak_planks")               # sides + middle divider
    for x in range(1, 47):                                    # front trim on the shelves
        put(x, 6, SH_Z0, "dark_oak_planks"); put(x, 11, SH_Z0, "dark_oak_planks"); put(x, 0, SH_Z0, "dark_oak_planks")
    # contents: books at the back of every compartment, presents in front
    for (xa, xb) in ((3, 22), (25, 44)):
        for (ya, yb) in ((1, 5), (7, 10), (12, 16)):
            for x in range(xa, xb + 1):
                for y in range(ya, yb + 1):
                    for z in (SH_Z1 - 2, SH_Z1 - 1):
                        put(x, y, z, "bookshelf")
    presents = [(4, 1, 9, 3, "red_concrete", "yellow_wool"), (16, 1, 9, 4, "blue_wool", WHITE), (27, 1, 9, 3, "lime_wool", "red_concrete"),
                (38, 1, 9, 4, "purple_wool", "yellow_wool"), (6, 7, 9, 3, "yellow_wool", "red_concrete"), (35, 7, 9, 3, "red_concrete", WHITE),
                (8, 12, 9, 4, "light_blue_wool", "yellow_wool"), (30, 12, 9, 3, "magenta_wool", WHITE),
                (41, 12, 10, 2, "orange_wool", "lime_wool"), (19, 7, 10, 2, "cyan_wool", "yellow_wool")]
    for (px, py, pz, s, col, rib) in presents:
        for x in range(px, px + s):
            for y in range(py, py + s):
                for z in range(pz, pz + s):
                    mid = s // 2
                    put(x, y, z, rib if (x - px == mid or z - pz == mid) else col)
        put(px + s // 2, py + s, pz + s // 2, rib)            # bow


# ---------------------------------------------------------------- elf
SEAT = SH_TOP + 1          # 18
BZ = 13.0                  # body centre z
HEAD = (CX, 43.0, BZ)
HR = 8.5

def legs():
    for s in (-1, 1):
        lx = CX + s * 4.0
        # thighs (green shorts) lying on the shelf, pointing forward
        capsule((lx, SEAT + 2.5, BZ), (lx, SEAT + 2.5, 5.0), 3.0, GREEN)
        # shins hanging down in front of the shelf: red/white stockings
        capsule((lx, SEAT + 2.0, 3.8), (lx, 7.0, 3.8), 2.6,
                lambda x, y, z, t: RED if (y // 2) % 2 == 0 else WHITE)
        # curly-toed shoes
        ellipsoid((lx, 4.5, 3.2), (2.9, 2.3, 3.4), GREEN)
        for (dy, dz) in ((5, 0), (6, 0), (7, 0)):
            put(int(lx), dy, dz, GREEN); put(int(lx - .5), dy, dz, GREEN)
        put(int(lx), 8, 0, GOLD); put(int(lx - .5), 8, 0, GOLD)                 # bells on the toes
        for x in range(int(lx - 3), int(lx + 3)):                              # red sole
            for z in range(0, 7):
                if (x, 2, z) in V: put(x, 2, z, RED)


def torso():
    def col(x, y, z):
        if y <= SEAT + 1: return RED                                            # hem
        if y in (23, 24): return BLACK                                          # belt
        return GREEN
    for y in range(SEAT, 33):
        k = (y - SEAT) / 14
        rx, rz = 8.0 - 1.5 * k, 5.4 - 0.6 * k
        for x in range(0, SX):
            for z in range(0, SZ):
                if ((x + .5 - CX) / rx) ** 2 + ((z + .5 - BZ) / rz) ** 2 <= 1:
                    put(x, y, z, col(x, y, z))
    # zig-zag hem points
    for x in range(0, SX):
        for z in range(0, SZ):
            if (x, SEAT + 2, z) in V and (x + z) % 3 == 0: put(x, SEAT + 2, z, RED)
    front = lambda x, y: min(z for z in range(SZ) if (x, y, z) in V)
    for x in range(22, 26):                                                     # buckle
        for y in (23, 24):
            put(x, y, front(x, y), GOLD)
    put(23, 24, front(23, 24), BLACK); put(24, 24, front(24, 24), BLACK)       # buckle hole... top row inner
    put(23, 23, front(23, 23), BLACK); put(24, 23, front(24, 23), BLACK)
    for x in (21, 26):
        for y in (23, 24): put(x, y, front(x, y), GOLD)
    for y in (27, 30):                                                          # buttons
        for x in (23, 24): put(x, y, front(x, y), GOLD)


def arms():
    for s in (-1, 1):
        sh = (CX + s * 7.0, 30.5, BZ)
        el = (CX + s * 9.5, 25.0, BZ - 2.5)
        ha = (CX + s * 6.0, SEAT + 5.0, 6.5)
        capsule(sh, el, 2.4, GREEN)
        capsule(el, ha, 2.3, lambda x, y, z, t: RED if t > 0.72 else GREEN)    # red cuffs
        ellipsoid(ha, (2.3, 2.1, 2.3), SKIN)                                    # mitten hands on the knees
        put(int(ha[0] - s * 2.2), int(ha[1] + 1), int(ha[2]), SKIN)            # thumb


def neck_scarf():
    capsule((CX, 32, BZ), (CX, 36, BZ), 3.2, SKIN)
    for y in (32, 33, 34):
        for x in range(0, SX):
            for z in range(0, SZ):
                d = math.hypot(x + .5 - CX, z + .5 - BZ)
                if 3.0 <= d <= 5.6: put(x, y, z, RED if y != 33 else WHITE)
    for y in range(25, 33):                                                     # scarf end hanging down the front
        for x in (26, 27, 28):
            z = min(z for z in range(SZ) if (x, y, z) in V) - 1
            put(x, y, z, WHITE if y % 3 == 0 else RED)


def head():
    ellipsoid(HEAD, (HR, HR, HR), SKIN)
    hx, hy, hz = HEAD
    # hair (sides and back, under the hat)
    for (x, y, z), b in list(V.items()):
        if b != SKIN or not (44 <= y <= 50): continue
        if math.dist((x + .5, y + .5, z + .5), HEAD) > HR - 1.3 and (z + .5 > hz - 2 or abs(x + .5 - hx) > 6.6):
            put(x, y, z, HAIR)
    # face: paint the two frontmost voxels of every (x, y) column
    def paint(x, y, b, depth=2):
        zs = sorted(z for z in range(SZ) if V.get((x, y, z)) in (SKIN, HAIR) and z < hz)
        for z in zs[:depth]: put(x, y, z, b)
    for x in range(int(hx - HR), int(hx + HR) + 1):
        for y in range(int(hy - HR), int(hy + HR) + 1):
            px, py = x + .5, y + .5
            for s in (-1, 1):
                ex, ey = hx + s * 3.6, hy + 1.6
                if ((px - ex) / 2.45) ** 2 + ((py - ey) / 3.1) ** 2 <= 1:
                    ix, iy = ex - s * 0.4, ey - 0.6                          # iris looks a little inward/down
                    b = WHITE
                    if ((px - ix) / 1.6) ** 2 + ((py - iy) / 2.1) ** 2 <= 1: b = "light_blue_concrete"
                    if ((px - ix) / 1.0) ** 2 + ((py - iy) / 1.2) ** 2 <= 1: b = BLACK
                    if abs(px - (ix + 0.5 * s * -1 + 0.0)) < 0.5 and abs(py - (iy + 1.0)) < 0.5: b = WHITE   # sparkle
                    paint(x, y, b)
                if abs(py - (ey + 4.2 - 0.15 * (px - ex) ** 2)) < 0.55 and abs(px - ex) < 2.6:
                    paint(x, y, BROWN)                                          # eyebrows
                if math.hypot(px - (hx + s * 5.4), py - (hy - 2.0)) <= 1.7:
                    paint(x, y, CHEEK, 1)                                       # rosy cheeks
            d = px - hx
            top, bot = (hy - 4.2) + 0.04 * d * d, (hy - 7.4) + 0.2 * d * d
            if bot <= py <= top + 0.5 and abs(d) <= 4.2:                        # open smile
                b = BLACK
                if py >= top - 0.6: b = WHITE                                   # teeth
                elif py <= bot + 0.9 and abs(d) < 2: b = "red_concrete"         # tongue
                paint(x, y, b)
            if py > top + 0.4 and py < top + 1.4 and 3.6 < abs(d) < 4.6:
                paint(x, y, BROWN, 1)                                           # smile corners
    for (fx, fy) in ((-6, 40), (-5, 39), (-7, 39), (5, 40), (6, 39), (4, 39)):  # freckles
        x, y = int(hx + fx), fy
        zs = sorted(z for z in range(SZ) if V.get((x, y, z)) in (SKIN, CHEEK) and z < hz)
        if zs: put(x, y, zs[0], "brown_terracotta")
    ellipsoid((hx, hy - 1.6, hz - HR - 0.2), (1.4, 1.3, 1.6), SKIN)            # nose
    put(int(hx), int(hy - 1.6), int(hz - HR - 1.6), PINK); put(int(hx) - 1, int(hy - 1.6), int(hz - HR - 1.6), PINK)
    # fringe on the forehead
    for x in range(int(hx - 6), int(hx + 6) + 1):
        y = 49 if x % 2 else 48
        for yy in range(y, 51): paint(x, yy, HAIR, 3)
    # regular rounded ears
    for sd in (-1, 1):
        ex, ey, ez = hx + sd * (HR - 0.2), hy + 0.3, hz + 0.5
        for x in range(int(ex - 3), int(ex + 3) + 1):
            for y in range(int(ey - 3), int(ey + 3) + 1):
                for z in range(int(ez - 2), int(ez + 2) + 1):
                    px, py, pz = x + .5, y + .5, z + .5
                    if ((px - ex) / 1.9) ** 2 + ((py - ey) / 2.9) ** 2 + ((pz - ez) / 1.9) ** 2 <= 1 and (px - hx) * sd > HR - 1.5:
                        inner = abs(py - ey) < 1.5 and (px - hx) * sd > HR + 0.3 and pz < ez
                        put(x, y, z, PINK if inner else SKIN)


def hat():
    hx, hy, hz = HEAD
    for y in range(49, 52):                                                     # red band (with white trim row)
        for x in range(0, SX):
            for z in range(0, SZ):
                if math.hypot(x + .5 - hx, z + .5 - hz) <= HR + 0.9: put(x, y, z, WHITE if y == 49 else RED)
    top = 70
    for y in range(52, top):
        h = y - 52
        k = h / (top - 52)
        r = (HR + 0.4) * (1 - k) ** 1.15 + 0.6
        ox, oz = hx + 0.035 * h * h, hz + 0.012 * h * h                         # flops over to the right and back
        for x in range(0, SX):
            for z in range(0, SZ):
                if math.hypot(x + .5 - ox, z + .5 - oz) <= r:
                    put(x, y, z, RED if h in (6, 11) else GREEN)                # two red stripes
    tip = (hx + 0.035 * 17 * 17 + 1.5, top - 2.5, hz + 0.012 * 17 * 17)
    ellipsoid(tip, (1.7, 1.7, 1.7), GOLD)                                       # bell


def build():
    shelf(); legs(); torso(); arms(); neck_scarf(); head(); hat()
    os.makedirs(OUT, exist_ok=True)
    s = Struct(SX, SY, SZ)
    s.fill_all("void")
    for (x, y, z), b in V.items():
        s.set(x, y, z, b)
    s.save(os.path.join(OUT, "elf.mcstructure"))
    from collections import Counter
    c = Counter(V.values())
    print("blocks:", sum(n for b, n in c.items() if b != "air"), "height:", max(y for (x, y, z), b in V.items() if b != "air") + 1)
    print(dict(c.most_common()))
    previews()


# ---------------------------------------------------------------- preview PNGs
COL = {"white_terracotta": (209, 178, 161), "hardened_clay": (152, 94, 67), "brown_terracotta": (77, 51, 35), "green_concrete": (73, 91, 36), "red_concrete": (142, 33, 33),
       "white_concrete": (207, 213, 214), "gold_block": (246, 208, 61), "orange_terracotta": (161, 83, 37),
       "brown_concrete": (96, 60, 32), "black_concrete": (8, 10, 15), "pink_terracotta": (161, 78, 78),
       "pink_concrete": (213, 101, 142), "light_blue_concrete": (36, 137, 199), "dark_oak_planks": (66, 43, 20),
       "spruce_planks": (114, 84, 48), "bookshelf": (117, 94, 59), "yellow_wool": (248, 197, 39),
       "blue_wool": (53, 57, 157), "lime_wool": (112, 185, 25), "purple_wool": (121, 42, 172),
       "light_blue_wool": (58, 175, 217), "magenta_wool": (189, 68, 179), "orange_wool": (240, 118, 19),
       "cyan_wool": (21, 137, 145)}


def write_png(path, w, h, px):
    raw = b"".join(b"\x00" + bytes(c for p in px[y * w:(y + 1) * w] for c in p) for y in range(h))
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + ch(b"IDAT", zlib.compress(raw, 9)) + ch(b"IEND", b""))


def render(name, view, S=8):
    """view: 'front' (from -z), 'side' (from -x), 'iso' (from front-left-above, simple painter's)."""
    solid = {k: b for k, b in V.items() if b != "air"}
    if view == "iso":
        W, H = (SX + SZ) * S // 1 + 20, (SY + SZ // 2) * S + 20
        img = [(150, 200, 235)] * (W * H)
        order = sorted(solid.items(), key=lambda kv: (-kv[0][2], kv[0][1], kv[0][0]))   # back to front
        for (x, y, z), b in order:
            c = COL.get(b, (255, 0, 255))
            sx0 = 10 + (x + (SZ - z) * 0.5) * S
            sy0 = H - 10 - (y + (SZ - z) * 0.35) * S
            shade = 0.75 + 0.25 * (1 - z / SZ)
            cc = tuple(int(v * shade) for v in c)
            for yy in range(int(sy0 - S), int(sy0)):
                for xx in range(int(sx0), int(sx0 + S)):
                    if 0 <= xx < W and 0 <= yy < H: img[yy * W + xx] = cc
        write_png(os.path.join(OUT, name), W, H, img); return
    A, D = (SX, SZ) if view == "front" else (SZ, SX)
    W, H = A * S, SY * S
    img = [(150, 200, 235)] * (W * H)
    for a in range(A):
        for y in range(SY):
            for d in range(D):
                k = (a, y, d) if view == "front" else (d, y, SZ - 1 - a)
                if k in solid:
                    c = COL.get(solid[k], (255, 0, 255))
                    shade = 1.0 - 0.5 * d / D
                    cc = tuple(int(v * shade) for v in c)
                    for yy in range((SY - 1 - y) * S, (SY - y) * S):
                        for xx in range(a * S, (a + 1) * S):
                            img[yy * W + xx] = cc if (xx % S and yy % S) else tuple(int(v * 0.8) for v in cc)
                    break
    write_png(os.path.join(OUT, name), W, H, img)


def previews():
    render("front.png", "front"); render("side.png", "side"); render("iso.png", "iso", 7)
    print("previews in", OUT)


if __name__ == "__main__":
    build()
