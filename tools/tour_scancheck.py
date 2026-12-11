#!/usr/bin/env python3
"""Compare the Grand Tour blocks with a LIVE read-only scan (tools/live_scan.sh output) of the same area.
usage: PYTHONPATH=tools/pylibs python3 tools/tour_scancheck.py <scan.txt> [<scan2.txt> ...]
For every scanned file: which existing blocks would be overwritten by tour blocks (grouped by tour category), which existing non-air blocks sit in the car envelope (4 cells above the deck)
and the ground height under the stair feet.  'ground-like' = air, water, dirt, grass, stone, sand, gravel, snow, short grass/flowers (harmless to overwrite); anything else is reported."""
import sys, os, json, re, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import tour_build as TB

GROUND = re.compile(r"^(air|water|flowing_water|dirt|grass_block|coarse_dirt|podzol|stone|sand|gravel|snow|snow_layer|short_grass|tall_grass|fern|large_fern|dandelion|poppy|[a-z_]*flower[a-z_]*|"
                    r"granite|diorite|andesite|deepslate|tuff|sandstone|red_sand|clay|mud|mycelium|moss_block|moss_carpet|grass_path|dirt_path|farmland|ice|packed_ice|bedrock|netherrack|"
                    r"[a-z_]*_ore|seagrass|kelp|tall_seagrass|dead_bush|sugar_cane|cobblestone|mossy_cobblestone|stone_bricks|smooth_sandstone|cut_sandstone|sea_lantern|light_gray_concrete)$")
def parse(path):
    txt = open(path).read().splitlines(); legend = {}; layers = {}
    for ln in txt:
        if ln.startswith("legend"): legend = json.loads(ln[len("legend"):].strip())
        m = re.match(r"y=(-?\d+) x1=(-?\d+) z1=(-?\d+) (.*)", ln)
        if m: layers[int(m.group(1))] = (int(m.group(2)), int(m.group(3)), m.group(4).split("|"))
    blocks = {}
    for y, (x1, z1, rows) in layers.items():
        for dz, row in enumerate(rows):
            for dx, ch in enumerate(row): blocks[(x1 + dx, y, z1 + dz)] = "air" if ch == "." else re.sub(r"\[.*", "", legend.get(ch, "?")).replace("minecraft:", "")
    return blocks, layers
if __name__ == "__main__":
    tb = TB.build("/var/tmp/tour_dbg")
    cells = tb.cat
    for path in sys.argv[1:]:
        blocks, layers = parse(path)
        if not blocks: print(path, "no data"); continue
        ys = sorted(layers); xs = [k[0] for k in blocks]; zs = [k[2] for k in blocks]
        box = (min(xs), ys[0], min(zs), max(xs), ys[-1], max(zs)); print("==", os.path.basename(path), "box", box, "blocks", len(blocks))
        over = collections.defaultdict(collections.Counter); inbox = 0
        for (x, y, z), cat in cells.items():
            b = blocks.get((x, y, z))
            if b is None: continue
            inbox += 1
            if not GROUND.match(b): over[cat][b] += 1
        print("  tour blocks inside the scanned box: %d" % inbox)
        for cat, c in over.items(): print("  OVERWRITES non-ground blocks (%s): %s" % (cat, dict(c.most_common(8))))
        # car envelope
        env = collections.Counter(); ex = []
        for (x, z), T in tb.bed.items():
            dy, thick = tb.bed_dy.get((x, z), (None, 1))
            if dy is None: continue
            for y in range(dy + 1, dy + 5):
                b = blocks.get((x, y, z))
                if b is not None and b != "air" and not (b in ("water",)):
                    env[b] += 1; ex.append((x, y, z, b)) if len(ex) < 6 else None
        print("  car envelope (4 cells above the deck): non-air blocks %s %s" % (dict(env.most_common(6)), ex))
        # ground under stair feet
        for st in tb.stations:
            ct = st["ct"]; x, z = ct(st["foot_l"], 6)
            col = [(y, blocks.get((x, y, z))) for y in range(ys[0], min(ys[-1], st["G"] + 2) + 1) if (x, y, z) in blocks]
            if col: print("  %s foot (%d,%d) G=%d: column %s" % (st["ent"]["name"], x, z, st["G"], [(y, b) for y, b in col if y >= st["G"] - 3]))
