"""Build the waterfront village and copy the KidWorld elf into its behavior pack."""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from mcstruct import Struct

PACK = HERE / "santas_village_BP"
STRUCTURES = PACK / "structures" / "santas"
VILLAGE_X, VILLAGE_Y, VILLAGE_Z = -384, 62, 300


def main():
    STRUCTURES.mkdir(parents=True, exist_ok=True)
    manifest = {
        "format_version": 2,
        "header": {
            "name": "Santa's Village",
            "description": "Waterfront Christmas village and the KidWorld elf",
            "uuid": "f5556943-a2f9-45d4-8eb3-fc020b1900c6",
            "version": [1, 0, 0],
            "min_engine_version": [1, 26, 0],
        },
        "modules": [{
            "type": "data", "uuid": "699f54bc-2581-4ec4-87ee-e3920cde7cdf",
            "version": [1, 0, 0],
        }],
    }
    (PACK / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    elf = HERE.parents[2] / "mc-kid/server/behavior_packs/kid_structs_BP/structures/kid"
    for name in ("elf_a", "elf_b"):
        shutil.copyfile(elf / f"{name}.mcstructure", STRUCTURES / f"{name}.mcstructure")

    village = Struct(96, 24, 96)
    village.fill_all("void")
    village.fill(0, 0, 0, 95, 0, 95, "stone_bricks")
    village.fill(1, 1, 1, 94, 1, 94, "snow")
    village.fill(45, 1, 0, 51, 1, 60, "polished_andesite")
    village.fill(1, 1, 30, 94, 1, 35, "polished_andesite")
    village.fill(29, 1, 38, 66, 1, 62, "stone_bricks")
    village.fill(32, 1, 40, 63, 1, 59, "packed_ice")
    village.fill(46, 1, 38, 50, 1, 62, "polished_andesite")
    for x in range(3, 94, 8):
        for z in (2, 93):
            lamp(village, x, z)
    for z in (11, 24, 36, 56, 66):
        for x in (43, 53):
            lamp(village, x, z)

    for x, z, width, depth, trim in (
        (8, 12, 22, 15, "red_concrete"),
        (66, 12, 22, 15, "green_concrete"),
        (6, 39, 20, 13, "green_concrete"),
        (70, 39, 20, 13, "red_concrete"),
    ):
        lodge(village, x, z, width, depth, trim)

    tree(village, 18, 38, 10)
    tree(village, 78, 38, 10)
    tree(village, 48, 48, 15)
    for x, z, color in ((43, 47, "red"), (52, 49, "blue"), (46, 53, "green"), (50, 44, "purple")):
        village.set(x, 2, z, color + "_wool")
        village.set(x, 3, z, "gold_block")

    for x, z in ((18, 28), (75, 28), (14, 54), (78, 54)):
        village.fill(x - 2, 1, z - 1, x + 2, 1, z + 1, "stone_bricks")

    for x in (37, 59):
        for y in range(2, 11):
            village.fill(x, y, 7, x + 1, y, 8, "red_wool" if y % 4 < 2 else "white_wool")
    village.fill(37, 10, 7, 60, 11, 8, "spruce_planks")
    village.fill(39, 12, 7, 58, 12, 8, "snow")
    for x in (40, 48, 57):
        village.set(x, 9, 7, 'lantern ["hanging"=true]')

    # Leave terrain above the deck alone except inside buildings. Split at Bedrock's 64-block limit.
    for dx in (0, 48):
        for dz in (0, 48):
            tile = Struct(48, 24, 48)
            for x in range(48):
                for y in range(24):
                    for z in range(48):
                        tile.cells[tile.idx(x, y, z)] = village.cells[village.idx(dx + x, y, dz + z)]
            tile.palette = village.palette
            tile.save(STRUCTURES / f"deck_{dx}_{dz}.mcstructure")

    commands = ["tickingarea add circle -336 64 347 4 santas_village", "#sleep 12"]
    for dx in (0, 48):
        for dz in (0, 48):
            commands.append(f"structure load santas:deck_{dx}_{dz} {VILLAGE_X + dx} {VILLAGE_Y} {VILLAGE_Z + dz}")
    commands += [
        "structure load santas:elf_a -374 64 355",
        "structure load santas:elf_b -336 64 355",
        "#sleep 4",
        "scriptevent claude:sign -341 64 305 N spruce Santa's Village|-336 64 305|Workshop & market|Waterfront",
        "scriptevent claude:sign -366 64 328 S spruce Toy Workshop|Santa's Village",
        "scriptevent claude:sign -309 64 328 S spruce Reindeer Lodge|Santa's Village",
        "scriptevent claude:sign -370 64 354 S spruce Cocoa Cabin|Santa's Village",
        "scriptevent claude:sign -306 64 354 S spruce Gift Shop|Santa's Village",
        "testforblock -336 63 305 polished_andesite",
        "#sleep 3",
        "tickingarea remove santas_village",
    ]
    (HERE / "place.txt").write_text("\n".join(commands) + "\n")


def lamp(village, x, z):
    village.fill(x, 2, z, x, 4, z, "spruce_fence")
    village.set(x, 5, z, "lantern")


def lodge(v, x, z, width, depth, trim):
    end_x, end_z = x + width - 1, z + depth - 1
    mid = x + width // 2
    v.fill(x, 1, z, end_x, 1, end_z, "spruce_planks")
    v.fill(x, 2, z, end_x, 6, end_z, "spruce_planks")
    v.fill(x + 1, 2, z + 1, end_x - 1, 6, end_z - 1, "air")
    for side in (x, end_x):
        for corner in (z, end_z):
            v.fill(side, 2, corner, side, 7, corner, "stripped_spruce_log")
    for wall in (z, end_z):
        for pane_x in (x + 3, end_x - 5):
            v.fill(pane_x, 3, wall, pane_x + 2, 5, wall, "glass")
    v.fill(mid - 1, 2, end_z, mid + 1, 4, end_z, "air")
    v.fill(mid - 2, 1, end_z + 1, mid + 2, 1, end_z + 3, "spruce_planks")
    v.fill(mid - 2, 5, end_z, mid + 2, 5, end_z + 2, trim)
    for inset, y in enumerate(range(7, 7 + width // 2)):
        left, right = x + inset, end_x - inset
        for edge in (left, right):
            v.fill(edge, y, z - 1, edge, y, end_z + 1, trim)
            v.fill(edge, y + 1, z - 1, edge, y + 1, end_z + 1, "snow")
        for gable in (z, end_z):
            if right - left > 1:
                v.fill(left + 1, y, gable, right - 1, y, gable, "spruce_planks")
    v.fill(x + 2, 7, z + 3, x + 3, 17, z + 4, "bricks")
    v.fill(x + 2, 2, z + 2, end_x - 2, 2, z + 2, "barrel")
    v.fill(mid - 3, 2, z + 6, mid + 3, 2, z + 7, "dark_oak_planks")
    for lx in (x + 2, end_x - 2):
        v.set(lx, 2, z + 2, "jack_o_lantern")


def tree(v, x, z, height):
    v.fill(x, 2, z, x, height, z, "spruce_log")
    for y in range(5, height + 2):
        radius = max(0, (height + 1 - y) // 2)
        for dx in range(-radius, radius + 1):
            for dz in range(-radius, radius + 1):
                if abs(dx) + abs(dz) <= radius + 1 and (dx or dz or y > height):
                    v.set(x + dx, y, z + dz, 'spruce_leaves ["persistent_bit"=true]')
        if radius and y % 2:
            v.set(x - radius, y, z, "red_wool")
            v.set(x + radius, y, z, "glowstone")
    v.set(x, height + 2, z, "gold_block")


if __name__ == "__main__":
    main()
