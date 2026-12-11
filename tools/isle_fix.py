#!/usr/bin/env python3
"""Post-passes for the island generators (desert_build.py / jungle_build.py) so that vegetation PERSISTS in the live world.
Found by a lab experiment (2026-11-18, structures vrd_* loaded into a lab world and compared block by block, then again after random ticks):
  * VINES   survive only while every set direction bit has a solid block (leaves/log/stone..., NOT bamboo/plants/vines) on that side, OR the vine directly above carries
            the same bit and is itself supported (Java rule; the lab data: 214/214 side-supported + 7/7 same-bit chains survived, 29/29 unsupported ones were removed).
            The old generator fell back to bit 1 (south) when a hanging cell had no leaf beside it -> ~470 of 1350 vines were doomed (73 had already dropped live).
  * BAMBOO  needs a soil block (grass/dirt/podzol/moss/coarse dirt/sand/gravel...) directly under the column.  The old generator put the 2nd/3rd stalk of a clump at the
            height of the 1st stalk's ground, so on slopes whole columns floated or started on leaves -> ~46 columns (~220 cells) popped on placement.
  * TALL GRASS (double plant) pops when the cell above it is solid (leaf/log/bamboo).
  * GRASS under a log/planks/stone turns to dirt (harmless, but cmp noise) -> the generator writes podzol/dirt there.
  * CACTUS  needs sand under it.
Every function works on a scene.Scene (world coordinates) and edits it in place; each returns a small stats dict."""
import re

VB = {1: (0, 1), 2: (-1, 0), 4: (0, -1), 8: (1, 0)}         # Bedrock vine_direction_bits: 1 south (+z), 2 west (-x), 4 north (-z), 8 east (+x)
_NOT_SOLID = re.compile(r"^(air|void|vine|bamboo|short_grass|tall_grass|fern|large_fern|dead_bush|red_mushroom|brown_mushroom|water|flowing_water|lava|lantern|soul_lantern|cocoa|torch|ladder|"
                        r"cactus|sugar_cane|snow_layer|redstone_wire|lever|chain|iron_bars|cobweb|[a-z_]*(fence|fence_gate|pane|stairs|slab|wall|sign|button|door|trapdoor|carpet|banner|bed|candle|sapling|flower|tulip|pressure_plate|rail))$")
SOIL = ("grass_block", "dirt", "podzol", "moss_block", "coarse_dirt", "sand", "red_sand", "gravel", "mycelium", "rooted_dirt", "mud")
OPAQUE_ABOVE = re.compile(r"(log|planks|stone|brick|cobblestone|concrete|wool|sandstone|terracotta|dirt|podzol|moss_block|bookshelf|gold_block|lapis_block|emerald_block|clay|gravel|sand)")

def get(sc, x, y, z):
    """(name without minecraft:, states) or None for a void cell / outside the scene"""
    if not (sc.x1 <= x <= sc.x2 and sc.z1 <= z <= sc.z2 and sc.y0 <= y <= sc.y1): return None
    s, i, j = sc._piece(x, z, create=False)
    if s is None: return None
    c = s.cells[s.idx(x - sc.x1 - i * sc.P, y - sc.y0, z - sc.z1 - j * sc.P)]
    if c < 0: return None
    n, st = s.palette[c]; return n.replace("minecraft:", ""), st

def name(sc, x, y, z):
    g = get(sc, x, y, z); return g[0] if g else "void"

def cells_of(sc, names):
    """all cells whose block is one of `names` -> [(x, y, z, states)]"""
    names = set(names); out = []
    for (i, j), s in sc.t.items():
        ids = {k for k, (n, st) in enumerate(s.palette) if n.replace("minecraft:", "") in names}
        if not ids: continue
        ox, oz = sc.x1 + i * sc.P, sc.z1 + j * sc.P
        for idx, c in enumerate(s.cells):
            if c in ids:
                x, rem = divmod(idx, s.sy * s.sz); y, z = divmod(rem, s.sz)
                out.append((ox + x, sc.y0 + y, oz + z, s.palette[c][1]))
    return out

def solid(n): return not _NOT_SOLID.match(n)

def fix_vines(sc):
    """top-down: keep only the direction bits that are supported (a solid side block, or the same bit on a supported vine above); drop the vine otherwise"""
    vines = {(x, y, z): st.get("vine_direction_bits", 1) for (x, y, z, st) in cells_of(sc, ["vine"])}
    kept = changed = removed = 0
    for (x, y, z) in sorted(vines, key=lambda k: -k[1]):
        bits = vines[(x, y, z)]
        side = 0
        for b, (dx, dz) in VB.items():
            if bits & b and solid(name(sc, x + dx, y, z + dz)): side |= b
        if side: new = side
        else:
            up = vines.get((x, y + 1, z), 0)                                    # already resolved (processed earlier); 0 = removed / not a vine
            new = bits & up if (bits & up) else up                               # inherit the chain's bit(s)
        if not new:
            sc.set(x, y, z, "void"); vines[(x, y, z)] = 0; removed += 1; continue
        if new != bits: sc.set(x, y, z, f'vine ["vine_direction_bits"={new}]'); changed += 1
        vines[(x, y, z)] = new; kept += 1
    return dict(vines=kept, rebit=changed, removed=removed)

def fix_bamboo(sc):
    """remove every bamboo column whose lowest cell has no soil directly below (the whole run above it would pop)"""
    cols = {}
    for (x, y, z, st) in cells_of(sc, ["bamboo"]): cols.setdefault((x, z), []).append(y)
    bad = cells = 0
    for (x, z), ys in cols.items():
        ys.sort(); runs = []; cur = [ys[0]]
        for y in ys[1:]:
            if y == cur[-1] + 1: cur.append(y)
            else: runs.append(cur); cur = [y]
        runs.append(cur)
        for r in runs:
            if name(sc, x, r[0] - 1, z) in SOIL: continue
            bad += 1; cells += len(r)
            for y in r: sc.set(x, y, z, "void")
    return dict(columns=len(cols), bad_columns=bad, cells_removed=cells)

def fix_plants(sc):
    """tall_grass pops when something solid sits above it (lab: 12/12 with a free cell above survived, 2/2 under a leaf/log vanished) -> downgrade those to short_grass.
    (The upper half is NOT written: mcstruct.validate_supports removes any tall_grass that is not on soil, i.e. every upper half.)"""
    down = 0
    for (x, y, z, st) in cells_of(sc, ["tall_grass"]):
        if name(sc, x, y + 1, z) not in ("void", "air"): sc.set(x, y, z, "short_grass"); down += 1
    return dict(downgraded=down)

def trunk_soil(sc):
    """grass_block under a log/planks/stone... becomes dirt in the game (podzol under jungle logs): write that instead"""
    n = 0
    for (x, y, z, st) in cells_of(sc, ["grass_block"]):
        a = name(sc, x, y + 1, z)
        if a in ("void", "air") or not OPAQUE_ABOVE.search(a): continue
        sc.set(x, y, z, "podzol" if "jungle_log" in a else "dirt"); n += 1
    return dict(grass_under_solid=n)

def fix_cactus(sc):
    n = 0
    for (x, y, z, st) in cells_of(sc, ["cactus"]):
        if name(sc, x, y - 1, z) in ("sand", "red_sand", "cactus"): continue
        sc.set(x, y, z, "void"); n += 1
    return dict(cactus_removed=n)

def all_passes(sc, desert=False):
    r = {}
    r["trunk_soil"] = trunk_soil(sc); r["plants"] = fix_plants(sc); r["bamboo"] = fix_bamboo(sc); r["vines"] = fix_vines(sc)
    if desert: r["cactus"] = fix_cactus(sc)
    return r

# ---------------------------------------------------------------------------------------------------- lighting
import collections
EMIT = {"lantern": 15, "sea_lantern": 15, "glowstone": 15, "shroomlight": 15, "torch": 14, "campfire": 15, "beacon": 15, "ochre_froglight": 15, "pearlescent_froglight": 15, "verdant_froglight": 15,
        "lit_redstone_lamp": 15, "jack_o_lantern": 15, "soul_lantern": 10}
_TRANSP = re.compile(r"^(air|void|lantern|soul_lantern|vine|ladder|water|short_grass|tall_grass|fern|bamboo|glass|torch|chest|[a-z_]*(_pane|_stairs|_slab|_fence|_wall|_door|_trapdoor|_button|_carpet|_leaves|_sign|stained_glass|_plate))$")
def _transparent(n): return bool(_TRANSP.match(n)) or "glass" in n

def auto_light(sc, starts, region, open_boxes=(), min_level=8, label="", interior_above=7, max_new=400):
    """Walk (offline BFS, secret doors counted open) the walkable cells inside `region` (x1,y1,z1,x2,y2,z2) that are roofed (a solid block within `interior_above` above) and put a hanging lantern
    under the ceiling wherever the block light would stay below `min_level` (flood fill, 1 per step through transparent cells).  Returns the list of new lantern cells."""
    import scene as S
    def getn(x, y, z):
        for (a, b, c, d, e, f) in open_boxes:
            if a <= x <= d and b <= y <= e and c <= z <= f: return "minecraft:air"
        return sc.get(x, y, z)
    seen = set()
    for st in starts: seen |= S.Walk(getn).reach(st, limit=900000)
    x1, y1, z1, x2, y2, z2 = region
    nm = lambda x, y, z: getn(x, y, z).replace("minecraft:", "")
    cells = [c for c in seen if x1 <= c[0] <= x2 and y1 <= c[1] <= y2 and z1 <= c[2] <= z2
             and any(not _transparent(nm(c[0], c[1] + k, c[2])) for k in range(2, interior_above + 1))]
    light = {}; dq = collections.deque()
    def spread(src, lv):
        light[src] = max(light.get(src, 0), lv); dq.append(src)
        while dq:
            c = dq.popleft(); l = light[c]
            if l <= 1: continue
            for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                n = (c[0] + dx, c[1] + dy, c[2] + dz)
                if not _transparent(nm(*n)): continue
                if light.get(n, 0) < l - 1: light[n] = l - 1; dq.append(n)
    for x in range(x1 - 2, x2 + 3):
        for z in range(z1 - 2, z2 + 3):
            for y in range(y1 - 2, y2 + 4):
                e = EMIT.get(nm(x, y, z), 0)
                if e: spread((x, y, z), e)
    new = []
    for c in sorted(cells, key=lambda c: (c[0], c[2], c[1])):
        if light.get(c, 0) >= min_level or len(new) >= max_new: continue
        x, y, z = c; L = None
        for yy in range(y + 2, y + 9):                                         # lowest air cell (>= head+1) that has a full block above it
            if nm(x, yy, z) in ("air", "void") and not _transparent(nm(x, yy + 1, z)): L = yy; break
            if not _transparent(nm(x, yy, z)): break
        if L is None: continue
        if any(a <= x <= d and b <= L <= e and c <= z <= f for (a, b, c, d, e, f) in open_boxes): continue      # never inside a secret-door box (the door closes over it)
        sc.set(x, L, z, 'lantern ["hanging"=true]'); new.append((x, L, z)); spread((x, L, z), 15)
    left = sum(1 for c in cells if light.get(c, 0) < min_level)
    print(f"  auto_light[{label}]: {len(cells)} roofed walkable cells, {len(new)} lanterns added, {left} cells still < {min_level}")
    return new
