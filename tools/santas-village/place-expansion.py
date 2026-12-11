"""Emit paced placement commands with one preloaded area at a time."""
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
groups = defaultdict(list)
for row in (HERE / "expansion-tiles.txt").read_text().splitlines():
    x, z, command = row.split(maxsplit=2)
    groups[(int(x) + 432) // 96, (int(z) - 192) // 96].append(command)

for (ix, iz), commands in sorted(groups.items()):
    x, z = -432 + ix * 96, 192 + iz * 96
    print(f"tickingarea add {x} 0 {z} {x + 95} 0 {z + 95} santa_build true")
    print("#sleep 10")
    for command in commands:
        print(command)
        print("#sleep 1")
    print("#sleep 3")
    print("tickingarea remove santa_build")

print("""tickingarea add -402 0 272 -258 0 336 santa_finish true
#sleep 8
testforblock -336 63 298 polished_andesite
testforblock -336 82 295 dark_prismarine
testforblock -387 69 284 spruce_planks
summon santas:santa "Santa Claus" -393 70 283
summon santas:mrs_claus "Mrs. Claus" -381 70 283
summon santas:elf "Jingle" -339 64 310
summon santas:elf "Holly" -333 64 326
summon santas:elf "Peppermint" -400 67 313
summon santas:reindeer "Rudolph" -280 66 309
summon santas:reindeer "Comet" -272 66 320
summon santas:reindeer "Dasher" -282 66 327
scriptevent claude:sign -389 70 292 S spruce Santa and Mrs. Claus|Claus House|Santa's Village
scriptevent claude:sign -293 64 315 W spruce Reindeer Meadow|Santa's Village
#sleep 2
testfor @e[type=santas:santa,name="Santa Claus"]
testfor @e[type=santas:mrs_claus,name="Mrs. Claus"]
testfor @e[type=santas:reindeer]
tickingarea remove santa_finish
tickingarea add -304 0 208 -273 0 239 santa_bridge true
#sleep 5
testforblock -283 63 223 smooth_quartz
scriptevent claude:sign -279 64 217 N spruce Northern Lights Bridge|Santa's Village
#sleep 2
tickingarea remove santa_bridge""")
