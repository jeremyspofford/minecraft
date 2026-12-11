#!/usr/bin/env python3
"""Metro Central tiles -> structure files + placement commands.
usage: city_build.py <outdir> [i,j ...]     (default: all blocks in city_plan.json)   -> <outdir>/structures/cw/metro_<i>_<j>.mcstructure + place_cmds.txt
Tile = 30x30 footprint centred on the block (24x24 block + 3 blocks of street each side).  Tile-local: x,z 0..29, ground surface at y=G.
Cells within 4 blocks of an existing rail are left untouched (index -1)."""
import json, math, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcstruct import Struct
import bldg
from bldg import B, stair, slab

G = 6
raw = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "terrain_e.bin"), "rb").read()
def E(x, z): return (raw[(x + 288) * 448 + (z + 224)] + 128) % 256 - 128
rails = set()
rr = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "roads.bin"), "rb").read()
for i in range(0, len(rr), 7):
    x, z, y, t, f = struct.unpack("<hhBBB", rr[i:i + 7])
    if f > 0 or t in (7, 9, 10): rails.add((x, z))

def oak(b, x, z, h, rng):                           # small street/park tree
    b.fill(x, G + 1, z, x, G + h, z, "oak_log")
    for dy, r in ((h - 1, 2), (h, 2), (h + 1, 1)):
        b.fill(x - r, G + dy, z - r + (1 if r == 2 else 0), x + r, G + dy, z + r - (1 if r == 2 else 0), "oak_leaves")
        if r == 2: b.fill(x - r + 1, G + dy, z - r, x + r - 1, G + dy, z + r, "oak_leaves")
    b.put(x, G + h, z, "oak_log")

def street(b, rng):
    for x in range(30):
        for z in range(30):
            ds = min(x, 29 - x, z, 29 - z)                                     # distance from tile edge
            if ds <= 2:
                if ds == 2: b.put(x, G, z, "polished_andesite")                # sidewalk
                else: b.put(x, G, z, "black_concrete")
    for k in range(0, 30, 4):                                                  # dashed centre line on the 4 half-streets
        for (x, z) in ((0, k), (29, k), (k, 0), (k, 29)): b.put(x, G, z, "yellow_concrete")
    for k in (8, 21):                                                          # street lamps on the sidewalk (corners excluded)
        for (x, z) in ((2, k), (27, k), (k, 2), (k, 27)):
            b.fill(x, G + 1, z, x, G + 4, z, "iron_bars"); b.put(x, G + 5, z, "sea_lantern")
    for (x, z) in ((2, 14), (27, 14), (14, 2), (14, 27)):
        if rng.random() < 0.8: oak(b, x, z, 4, rng)

def block_fill(b, material="stone_bricks"):
    b.fill(3, G, 3, 26, G, 26, "stone_bricks")

bedall = set()
for i in range(0, len(rr), 7):
    x, z, y, t, f = struct.unpack("<hhBBB", rr[i:i + 7])
    if f > 0 or t == 8: bedall.add((x, z))

def make_tile(blk, H, rng):
    if blk["zone"] == "station":
        import station
        cx0, cz0 = blk["wx"] - 15, blk["wz"] - 15
        bed = {(x - cx0, z - cz0) for (x, z) in bedall if 0 <= x - cx0 < 30 and 0 <= z - cz0 < 30}
        return station.make_station(blk, H, rng, bed, G, street, oak)
    st = Struct(30, H, 30); st.fill_all("void"); b = B(st)
    cx0, cz0 = blk["wx"] - 15, blk["wz"] - 15
    # ground: dirt body + clear air above (flattens the site); skip rail-corridor columns
    near = set()
    for (rx, rz) in rails:
        if cx0 - 5 <= rx < cx0 + 35 and cz0 - 5 <= rz < cz0 + 35:
            for dx in range(-4, 5):
                for dz in range(-4, 5): near.add((rx + dx, rz + dz))
    for x in range(30):
        for z in range(30):
            if (cx0 + x, cz0 + z) in near: continue
            st.fill(x, 0, z, x, G - 1, z, "dirt"); st.set(x, G, z, "grass_block"); st.fill(x, G + 1, z, x, H - 1, z, "air")
    street(b, rng)
    zone = blk["zone"]; added = []; skipped = []
    def tower(x, z, w, d, F, pal, crown):
        if any((cx0 + xx, cz0 + zz) in near for xx in range(x - 1, x + w + 2) for zz in range(z - 1, z + d + 3)):
            skipped.append((x, z)); return 0                       # would touch a rail corridor: leave that lot as lawn
        added.append(dict(x=x, z=z, w=w, d=d, F=F))
        return bldg.tower(b, x, z, w, d, F, pal, crown, G, rng)
    if zone in ("core", "highrise", "midrise", "old_quarter", "civic"): block_fill(b)            # paving first, buildings on top
    if zone == "lowrise": st.fill(3, G, 3, 26, G, 26, "grass_block")
    if zone == "core":                                          # the skyline: two tall towers + a lower podium building
        for (x, z, w, d) in ((4, 4, 11, 12), (16, 4, 10, 12)):
            tower(x, z, w, d, rng.randint(18, 30), rng.choice(["glass_blue", "glass_dark", "glass_green", "white"]), rng.choice(["spire", "stepped", "helipad"]))
        tower(8, 18, 12, 8, rng.randint(7, 11), rng.choice(["stone", "white", "glass_blue"]), "terrace")
    elif zone == "railway":                                      # railway land: lawn, trees, benches; the rails themselves are untouched (void)
        st.fill(3, G, 3, 26, G, 26, "grass_block")
        for _ in range(14):
            x, z = rng.randint(4, 25), rng.randint(4, 25)
            if st.get(x, G, z) == "grass_block": oak(b, x, z, rng.randint(4, 6), rng)
    elif zone == "highrise":
        for (x, z, w, d) in ((4, 4, 11, 12), (16, 4, 10, 12)):
            tower(x, z, w, d, rng.randint(11, 18), rng.choice(["glass_blue", "stone", "white", "glass_green"]), rng.choice(["stepped", "helipad", "terrace"]))
        tower(8, 18, 12, 8, rng.randint(6, 9), rng.choice(["stone", "brick", "white"]), "terrace")
    elif zone == "midrise":
        for (x, z, w, d) in ((4, 4, 10, 10), (15, 4, 10, 10), (4, 16, 10, 9), (15, 16, 10, 9)):
            tower(x, z, w, d, rng.randint(5, 10), rng.choice(["brick", "stone", "sand", "terracotta", "white"]), "terrace")
    elif zone == "lowrise":                                     # suburban houses with front gardens
        styles = ["timber", "brick", "whitewash", "stone", "cottage", "terracotta"]
        for (x, z) in ((4, 4), (15, 4), (4, 15), (15, 15)):
            w, d = rng.randint(8, 10), rng.randint(8, 9)
            if (cx0 + x, cz0 + z) in near: continue
            bldg.house(b, x, z, w, d, rng.choice(styles), G, rng)
    elif zone == "old_quarter":
        for (x, z, w, d) in ((4, 4, 9, 10), (14, 4, 9, 10), (4, 16, 9, 9), (14, 16, 9, 9)):
            tower(x, z, w, d, rng.randint(3, 5), rng.choice(["brick", "terracotta", "stone"]), "terrace")
    elif zone in ("park", "park_small"):
        st.fill(3, G, 3, 26, G, 26, "grass_block")
        for k in range(8, 22): b.put(k, G, 14, "dirt_path"); b.put(14, G, k, "dirt_path")                  # cross paths
        if zone == "park":                                                                               # pond with a sand shore
            for x in range(3, 27):
                for z in range(3, 27):
                    d = math.hypot((x - 12) / 7.5, (z - 12) / 5.5)
                    if d < 1.0: st.fill(x, G - 3, z, x, G, z, "air"); st.fill(x, G - 3, z, x, G - 1, z, "water"); st.set(x, G - 4, z, "sand")
                    elif d < 1.2: st.set(x, G, z, "sand")
        for _ in range(26 if zone == "park" else 14):
            x, z = rng.randint(4, 25), rng.randint(4, 25)
            if st.get(x, G, z) == "grass_block" and st.get(x, G + 1, z) == "air" and abs(x - 14) > 1 and abs(z - 14) > 1:
                oak(b, x, z, rng.randint(4, 6), rng)
        for (x, z) in ((13, 17), (15, 17), (17, 13), (17, 15)): b.put(x, G + 1, z, stair("spruce", "N" if z > 14 else "S"))
    elif zone == "plaza_market":
        b.fill(3, G, 3, 26, G, 26, "smooth_stone")
        for k, col in enumerate(("red", "white", "yellow", "blue", "orange", "lime")):
            x = 5 + (k % 3) * 8; z = 6 + (k // 3) * 10
            b.fill(x, G + 1, z, x, G + 3, z, "oak_fence"); b.fill(x + 4, G + 1, z, x + 4, G + 3, z, "oak_fence")
            b.fill(x, G + 4, z, x + 4, G + 4, z + 2, f"{col}_wool"); b.fill(x + 1, G + 1, z + 1, x + 3, G + 1, z + 1, "spruce_planks")
        b.fill(13, G, 12, 16, G + 1, 15, "stone_bricks"); b.fill(14, G + 1, 13, 15, G + 1, 14, "water"); b.put(14, G + 2, 13, "sea_lantern")      # fountain
    elif zone == "civic":
        b.fill(3, G, 3, 26, G, 26, "stone_bricks"); st.fill(5, G, 18, 24, G, 25, "grass_block")
        tower(6, 4, 18, 12, 5, "stone", "terrace")                                                         # town-hall style block (clock tower later)
    elif zone == "station":
        b.fill(3, G, 3, 26, G, 26, "smooth_stone")                                                         # plaza; the station building itself is a later step
    for (x, z) in ((xx, zz) for xx in range(30) for zz in range(30) if (cx0 + xx, cz0 + zz) in near):
        st.fill(x, 0, z, x, H - 1, z, "void")                       # rail corridors are never touched
    return st, added, skipped

if __name__ == "__main__":
    out = sys.argv[1]; want = set(sys.argv[2:])
    plan = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "city_plan.json")))
    os.makedirs(os.path.join(out, "structures", "cw"), exist_ok=True)
    cmds = []
    for blk in plan:
        key = f"{blk['i']},{blk['j']}"
        if want and key not in want: continue
        rng = random.Random(1000 + blk["i"] * 31 + blk["j"] * 7)
        H = 160
        st, added, skipped = make_tile(blk, H, rng)
        # trim the tile height to what is used
        used = 0
        for y in range(H - 1, -1, -1):
            if any(st.cells[st.idx(x, y, z)] > 0 for x in range(30) for z in range(30)): used = y; break
        st2 = Struct(30, used + 2, 30); st2.palette = st.palette; st2.pidx = st.pidx
        for x in range(30):
            for z in range(30):
                for y in range(used + 2): st2.cells[st2.idx(x, y, z)] = st.cells[st.idx(x, y, z)]
        name = f"metro_{blk['i']}_{blk['j']}".replace("-", "m")
        st2.save(os.path.join(out, "structures", "cw", name + ".mcstructure"))
        g = 63                                                      # the whole city sits on one flat level (terrain here is flat by design)
        cmds.append(f"structure load cw:{name} {blk['wx'] - 15} {g - G} {blk['wz'] - 15}")
        print(f"{name}: zone {blk['zone']:12s} height {used + 2:3d} palette {len(st2.palette)} buildings {len(added)} skipped {len(skipped)}  ground y{g}")
    open(os.path.join(out, "place_cmds.txt"), "w").write("\n".join(cmds) + "\n")
