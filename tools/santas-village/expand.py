"""Generate the island terrain, Northern Lights Bridge and village additions."""
from collections import defaultdict
from math import cos, exp, sin
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from mcstruct import Struct

CELLS = defaultdict(dict)
SIZE = 48
BASE = 43
TOP = 100
PACK = HERE / "santas_village_BP/structures/santas"
CABINS = [
    (-387, 284, 69, 23, 15, "red_concrete", "dark_oak_planks"),
    (-400, 313, 66, 13, 11, "dark_prismarine", "spruce_planks"),
    (-402, 344, 68, 15, 13, "red_terracotta", "spruce_planks"),
    (-400, 375, 68, 13, 11, "green_terracotta", "spruce_planks"),
    (-274, 343, 67, 15, 13, "red_concrete", "spruce_planks"),
    (-275, 377, 67, 15, 13, "dark_prismarine", "spruce_planks"),
    (-387, 405, 65, 17, 11, "green_terracotta", "spruce_planks"),
]


def block(x, y, z, material):
    assert BASE <= y <= TOP, (x, y, z)
    tile = (x // SIZE * SIZE, z // SIZE * SIZE)
    CELLS[tile][x, y, z] = material


def box(x1, y1, z1, x2, y2, z2, material):
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            for y in range(y1, y2 + 1):
                block(x, y, z, material)


def hill(x, z, cx, cz, height, spread):
    return height * exp(-((x - cx) ** 2 + (z - cz) ** 2) / spread ** 2)


def trail_y(x, z):
    if abs(x + 336) <= 4 and 270 <= z <= 309:
        return 63
    if 310 <= z <= 389 and -394 <= x <= -383:
        return 63 + min(3, (-383 - x) // 3)
    if 328 <= z <= 392 and -290 <= x <= -279:
        return 63 + min(3, (x + 290) // 3)
    if 395 <= z <= 409 and -399 <= x <= -376:
        return 63 + min(2, (z - 395) // 3)
    for cx, cz, y, width, depth, *_ in CABINS[1:]:
        door = cz + depth // 2
        if door + 2 <= z <= door + 5 and min(cx, -385 if cx < -336 else -289) <= x <= max(cx, -385 if cx < -336 else -289):
            return y - min(y - 63, abs(x - cx) // 3)
    if 292 <= z <= 298 and -387 <= x <= -340:
        return 63 + min(6, (-340 - x) // 5)
    return None


def island():
    for x in range(-419, -252):
        for z in range(263, 433):
            # A rounded, irregular coast with shallow ice shelves and exposed banks.
            radius = ((abs((x + 336) / 77) ** 4) + (abs((z - 347) / 79) ** 4)) ** 0.25
            radius += 0.035 * sin((x + z) / 7) + 0.025 * cos(z / 4.7)
            if radius > 1.02:
                continue
            old = -384 <= x <= -289 and 300 <= z <= 395
            h = 63 + hill(x, z, -399, 366, 9, 19) + hill(x, z, -276, 362, 9, 19)
            h += hill(x, z, -389, 285, 10, 26) + hill(x, z, -288, 281, 7, 18)
            h += hill(x, z, -365, 415, 9, 15) + sin(x / 4.9) * cos(z / 5.7) * 1.35
            h -= max(0, radius - 0.82) * 31
            h = round(h)
            for cx, cz, y, width, depth, *_ in CABINS:
                if abs(x - cx) <= width // 2 + 2 and abs(z - cz) <= depth // 2 + 2:
                    h = y
                    break
            if -288 <= x <= -267 and 302 <= z <= 334:
                h = 65
            path = trail_y(x, z) if not old else None
            if path is not None:
                h = path
            if old:
                # Keep the walkable square and its buildings above ground; hide its
                # straight foundation behind the surrounding hills and coast.
                h = 62
                if 354 <= z <= 387 and (x <= -380 or x >= -292):
                    h += round((2.2 + 1.8 * sin(z / 4)) * (1 if x in (-384, -289) else 0.55))
            foot = BASE + round(12 * max(0, radius - 0.74))
            box(x, foot, z, x, h - 3, z, "stone")
            box(x, h - 2, z, x, h - 1, z, "andesite" if h < 64 else "dirt")
            if not old or h > 62:
                cap = "polished_andesite" if path is not None else "snow"
                if h <= 61:
                    cap = ("packed_ice", "gravel", "stone")[(x * 13 + z * 7) % 3]
                block(x, h, z, cap)


def arch(cx, y, z, width, height):
    for dx in range(-width, width + 1):
        dome = round(height * (1 - (dx / width) ** 2) ** 0.52)
        material = "sea_lantern" if dx % 3 == 0 else "prismarine_bricks"
        box(cx + dx, y + dome, z, cx + dx, y + dome + 1, z, material)
        if dx in (-width, width):
            box(cx + dx, y - 1, z, cx + dx, y + dome, z, "prismarine_bricks")


def bridge():
    for z in range(223, 298):
        x = round(-283 - 53 * sin(min(1, (z - 223) / 65) * 1.57079632679))
        for dx in range(-5, 6):
            block(x + dx, 63, z, "dark_prismarine" if abs(dx) >= 4 else "smooth_quartz")
            if abs(dx) == 5:
                block(x + dx, 64, z, "sea_lantern" if z % 4 == 0 else "cyan_stained_glass")
            if dx == 0 and z % 3 == 0:
                block(x, 63, z, "sea_lantern")
        if z in (234, 247, 260, 273, 286):
            arch(x, 65, z, 5, 9)
            for dx in (-4, 4):
                box(x + dx - 1, 49, z - 1, x + dx + 1, 62, z + 1, "prismarine_bricks")
                block(x + dx, 64, z, "prismarine_bricks")
                block(x + dx, 65, z, 'soul_lantern ["hanging"=false]')
    # Ground-level approach onto the Fernhollow side of the mainland.
    box(-286, 63, 212, -280, 63, 222, "polished_andesite")
    box(-280, 63, 212, -260, 63, 216, "polished_andesite")
    box(-339, 63, 297, -333, 63, 301, "polished_andesite")


def house(cx, cz, h, width, depth, roof, wall, manor):
    x1, x2 = cx - width // 2, cx + width // 2
    z1, z2 = cz - depth // 2, cz + depth // 2
    box(x1, h, z1, x2, h, z2, "spruce_planks")
    box(x1, h + 1, z1, x2, h + 6, z2, wall)
    box(x1 + 1, h + 1, z1 + 1, x2 - 1, h + 6, z2 - 1, "air")
    for x in (x1, x2):
        for z in (z1, z2):
            box(x, h + 1, z, x, h + 6, z, "stripped_spruce_log")
    for x in (x1 + 2, x2 - 4):
        for z in (z1, z2):
            box(x, h + 2, z, x + 2, h + 4, z, "yellow_stained_glass")
    box(cx - 1, h + 1, z2, cx + 1, h + 3, z2, "air")
    for d in range(width // 2 + 2):
        r = width // 2 + 1 - d
        y = h + 7 + d // 2
        for x in {cx - r, cx + r}:
            box(x, y, z1 - 1, x, y, z2 + 1, roof)
            box(x, y + 1, z1 - 1, x, y + 1, z2 + 1, "snow")
        if r > 1:
            for z in (z1, z2):
                box(cx - r + 1, y, z, cx + r - 1, y, z, wall)
    box(x1 + 2, h + 1, z1 + 2, x1 + 3, h + 15, z1 + 3, "bricks")
    for x in (cx - 3, cx + 3):
        block(x, h + 4, z2 - 1, 'lantern ["hanging"=true]')
        block(x, h + 5, z2 - 1, "stripped_spruce_log")
    box(cx - 4, h + 1, z1 + 4, cx + 4, h + 1, z1 + 4, "bookshelf" if manor else "barrel")
    box(cx - 2, h, z2 + 1, cx + 2, h, z2 + 2, "spruce_planks")
    if manor:
        box(cx - 2, h + 1, cz + 2, cx + 2, h + 1, cz + 5, "red_carpet")
        box(cx - 7, h + 1, cz - 3, cx - 4, h + 1, cz - 3, "dark_oak_planks")
        box(cx + 4, h + 1, cz - 3, cx + 7, h + 1, cz - 3, "dark_oak_planks")
    else:
        box(cx + 1, h + 1, cz - 1, cx + 4, h + 1, cz - 1, "crafting_table")
        for x, material in ((cx + 1, "red_wool"), (cx + 3, "blue_wool")):
            block(x, h + 2, cz - 1, material)


def figure(x, y, z, clothes, trim, kind):
    for dx in (-1, 1):
        block(x + dx, y, z, "black_wool")
    box(x - 1, y + 1, z, x + 1, y + 2, z, clothes)
    box(x - 2, y + 2, z, x + 2, y + 2, z, clothes)
    box(x - 1, y + 3, z, x + 1, y + 4, z, "white_terracotta")
    for dx in (-1, 1):
        block(x + dx, y + 4, z + 1, "black_wool")
    box(x - 1, y + 5, z, x + 1, y + 5, z, trim)
    block(x, y + 6, z, clothes)
    if kind == "Santa":
        box(x - 1, y + 3, z + 1, x + 1, y + 3, z + 1, "white_wool")
    if kind == "Mrs":
        block(x, y + 6, z, "white_wool")
        for dx in (-2, 2):
            block(x + dx, y + 4, z, "white_wool")


def deer(x, y, z, red_nose=False):
    for dx in (-1, 1):
        for dz in (-2, 2):
            block(x + dx, y, z + dz, "black_terracotta")
            box(x + dx, y + 1, z + dz, x + dx, y + 3, z + dz, "brown_terracotta")
    box(x - 1, y + 3, z - 3, x + 1, y + 5, z + 2, "brown_terracotta")
    box(x - 1, y + 4, z + 2, x + 1, y + 7, z + 3, "terracotta")
    box(x - 1, y + 6, z + 4, x + 1, y + 7, z + 4, "brown_terracotta")
    block(x, y + 6, z + 5, "redstone_block" if red_nose else "black_terracotta")
    block(x, y + 5, z - 4, "white_terracotta")
    for dx in (-1, 1):
        block(x + dx, y + 7, z + 5, "black_terracotta")
        box(x + dx, y + 8, z + 3, x + dx, y + 10, z + 3, "dark_oak_fence")
        block(x + 2 * dx, y + 9, z + 3, "dark_oak_fence")
        block(x + 2 * dx, y + 10, z + 3, "dark_oak_fence")


def cane(x, y, z):
    for offset in range(10):
        block(x, y + offset, z, "red_wool" if offset % 4 < 2 else "white_wool")
    box(x + 1, y + 9, z, x + 2, y + 9, z, "white_wool")
    box(x + 3, y + 7, z, x + 3, y + 8, z, "red_wool")


def gingerbread(x, y, z):
    for dx in (-2, 2):
        box(x + dx - 1, y, z, x + dx + 1, y + 3, z + 1, "orange_terracotta")
        block(x + dx, y + 1, z - 1, "white_wool")
    box(x - 2, y + 3, z, x + 2, y + 7, z + 1, "orange_terracotta")
    box(x - 5, y + 6, z, x + 5, y + 7, z + 1, "orange_terracotta")
    box(x - 2, y + 8, z, x + 2, y + 11, z + 1, "orange_terracotta")
    for dx in (-1, 1):
        block(x + dx, y + 10, z - 1, "black_wool")
        block(x + dx, y + 8, z - 1, "white_wool")
    for offset, color in ((4, "lime"), (5, "red"), (6, "light_blue")):
        block(x, y + offset, z - 1, color + "_wool")


FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "G": "01111 10000 10000 10111 10001 10001 01110",
    "I": "111 010 010 010 010 010 111",
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "N": "10001 11001 11001 10101 10011 10011 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "V": "10001 10001 10001 10001 01010 01010 00100",
    "'": "11 01 10 00 00 00 00",
    " ": "000 000 000 000 000 000 000",
}


def sign():
    label = "SANTA'S VILLAGE"
    width = sum(len(FONT[c].split()[0]) + 1 for c in label) - 1
    x = -336 - width // 2
    mirror = 2 * x + width - 1
    box(x - 2, 72, 295, x + width + 1, 82, 295, "dark_prismarine")
    for y in (72, 82):
        box(x - 2, y, 294, x + width + 1, y, 294, "stripped_spruce_log")
    for support in (x, x + width - 1):
        box(support - 1, 63, 295, support + 1, 73, 296, "spruce_log")
    for c in label:
        rows = FONT[c].split()
        for row, bits in enumerate(rows):
            for dx, pixel in enumerate(bits):
                if pixel == "1":
                    ink = "sea_lantern" if row % 3 == 0 else "smooth_quartz"
                    block(mirror - x - dx, 80 - row, 294, ink)
                    block(x + dx, 80 - row, 296, ink)
        x += len(rows[0]) + 1


def timber(x, y, z, height):
    box(x, y, z, x, y + height, z, "spruce_log")
    for offset in range(2, height + 2):
        r = (height + 2 - offset) // 3
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if abs(dx) + abs(dz) <= r + 1 and (dx or dz or offset > height):
                    block(x + dx, y + offset, z + dz, 'spruce_leaves ["persistent_bit"=true]')
                    if (dx * 3 + dz * 5 + offset) % 9 == 0:
                        block(x + dx, y + offset + 1, z + dz, "snow")


def top(x, z):
    cells = CELLS[x // SIZE * SIZE, z // SIZE * SIZE]
    return max(y for xx, y, zz in cells if xx == x and zz == z and cells[xx, y, zz] != "air")


def main():
    island()
    bridge()
    for i, c in enumerate(CABINS):
        house(*c, manor=i == 0)
    for x in range(-288, -266):
        for z in range(302, 335):
            if x in (-288, -267) or z in (302, 334):
                block(x, top(x, z) + 1, z, "spruce_fence")
    box(-293, 63, 315, -291, 63, 317, "polished_andesite")
    box(-290, 64, 315, -290, 64, 317, "polished_andesite")
    box(-289, 65, 315, -288, 65, 317, "polished_andesite")
    block(-288, 66, 316, 'spruce_fence_gate ["minecraft:cardinal_direction"="east"]')
    for x, z in ((-354, 282), (-313, 286), (-285, 301), (-277, 315), (-288, 324)):
        y = top(x, z)
        if z >= 300:
            deer(x, y + 1, z, red_nose=x == -285)
        else:
            timber(x, y + 1, z, 9)
    for x, z in ((-408, 326), (-405, 359), (-394, 391), (-278, 332), (-273, 365), (-303, 412), (-359, 416), (-376, 411), (-364, 276), (-307, 276)):
        timber(x, top(x, z) + 1, z, 9 + (x + z) % 4)
    for x, z in ((-342, 289), (-330, 289), (-346, 308), (-327, 307), (-390, 349), (-282, 388)):
        cane(x, top(x, z) + 1, z)
    for x, z in ((-356, 297), (-316, 298)):
        gingerbread(x, top(x, z) + 1, z)
    for x, z in ((-345, 302), (-326, 303), (-378, 292)):
        figure(x, top(x, z) + 1, z, "green_wool", "yellow_wool", "Elf")
    sign()

    PACK.mkdir(parents=True, exist_ok=True)
    commands = []
    for (x, z), blocks in sorted(CELLS.items()):
        low, high = min(y for _, y, _ in blocks), max(y for _, y, _ in blocks)
        tile = Struct(SIZE, high - low + 1, SIZE)
        tile.fill_all("void")
        for (bx, by, bz), material in blocks.items():
            tile.set(bx - x, by - low, bz - z, material)
        name = f"island_{x + 600}_{z}"
        tile.save(PACK / f"{name}.mcstructure")
        commands.append((x, z, f"structure load santas:{name} {x} {low} {z}"))
    (HERE / "expansion-tiles.txt").write_text("".join(f"{x} {z} {command}\n" for x, z, command in commands))
    print(f"Generated {len(commands)} tiles with {sum(len(c) for c in CELLS.values()):,} blocks.")


if __name__ == "__main__":
    main()
