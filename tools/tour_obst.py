#!/usr/bin/env python3
"""Obstacle model for the Grand Tour planner (everything the tour must keep clear of).
  TOP(x, z)   highest solid block y (natural terrain + roads/rails + trees + every placed/staged structure piece + keep-out zones); -999 = nothing known
  GROUND(x,z) natural top solid y (sea bed under water)
  OWNER       which source supplied the max (for the clearance report)
  NOGO(x,z)   highest protected y of the column (tour2): live-only features no pack describes (fixes/*/*.txt cells, entrance signs, the Metro Park pond lights, Market plaza gantry, Port Liana lighthouse, Sandport marquee):
              ground-level tour parts (pylon feet, pads, stair towers) must not stand there; the elevated deck may pass above
Sources (offline, read from files): terrain_e.bin heightfield, roads3.bin, trees.bin, surveys hmap_*.txt (outside the designed area), every pack's place_cmds.txt
(`structure load cw:<name> x y z`, read with a minimal .mcstructure NBT reader), the Sky City pillars/lift, the ship swath (ship_paths.json), the maze (keep-out from x263), the live fixes + signs + hand-listed keep-outs (tour2).
The pack list PACKS (below) needs the STAGING directories of the other areas in /var/tmp (maze_pack, pan_pack2, fix_harbor-pier, fix_islands, fix_deep-atlantis ...); once the manager has deleted them, list the installed packs' place_cmds instead.
usage:  python3 tour_obst.py build   -> /var/tmp/tour2/obst.npz  (cached; tour_build.py loads it)     python3 tour_obst.py png <out.png>
Needs numpy (PYTHONPATH=tools/pylibs)."""
import os, re, sys, json, struct, glob
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
CACHE = "/var/tmp/tour2/obst.npz"                          # (tour2: the first tour agent used /var/tmp/tour/obst.npz; kept untouched)
X0, X1, Z0, Z1 = -320, 700, -440, 660                      # model box
NX, NZ = X1 - X0 + 1, Z1 - Z0 + 1
NONE = -999

# ------------------------------------------------------------------------------------------------ minimal little-endian NBT (enough for .mcstructure)
def _nbt(buf):
    pos = 0
    def rd(fmt):
        nonlocal pos
        v = struct.unpack_from("<" + fmt, buf, pos); pos += struct.calcsize("<" + fmt); return v[0]
    def rstr():
        nonlocal pos
        n = rd("H"); s = buf[pos:pos + n].decode("utf8", "replace"); pos += n; return s
    def payload(t):
        nonlocal pos
        if t == 1: return rd("b")
        if t == 2: return rd("h")
        if t == 3: return rd("i")
        if t == 4: return rd("q")
        if t == 5: return rd("f")
        if t == 6: return rd("d")
        if t == 7:
            n = rd("i"); v = buf[pos:pos + n]; pos += n; return v
        if t == 8: return rstr()
        if t == 9:
            et = rd("b"); n = rd("i")
            if et == 3:
                a = np.frombuffer(buf, dtype="<i4", count=n, offset=pos); pos += 4 * n; return a
            return [payload(et) for _ in range(n)]
        if t == 10:
            d = {}
            while True:
                tt = rd("b")
                if tt == 0: return d
                k = rstr(); d[k] = payload(tt)
        if t == 11:
            n = rd("i"); a = np.frombuffer(buf, dtype="<i4", count=n, offset=pos); pos += 4 * n; return a
        if t == 12:
            n = rd("i"); a = np.frombuffer(buf, dtype="<i8", count=n, offset=pos); pos += 8 * n; return a
        raise ValueError("nbt tag %d" % t)
    t = rd("b"); rstr()
    return payload(t)

_AIR = re.compile(r"(^|:)(air|void|structure_void|water|flowing_water|light_block|barrier)$")
_WATER = re.compile(r"(^|:)(water|flowing_water)$")
_PAVED = re.compile(r"(^|:)(black_concrete|gray_concrete|polished_andesite|yellow_concrete|smooth_stone|white_concrete|light_gray_concrete|stone_bricks|smooth_sandstone|cut_sandstone|polished_deepslate)$")
def load_struct(path):
    """-> (sx, sy, sz, solid[sx,sy,sz] bool, names[sx,sy,sz] palette index or -1, palette names)  solid = non-void and not air/water/light"""
    d = _nbt(open(path, "rb").read())
    sx, sy, sz = (int(v) for v in d["size"])
    st = d["structure"]; idx = np.asarray(st["block_indices"][0], dtype=np.int32).reshape(sx, sy, sz)
    pal = [b["name"] for b in st["palette"]["default"]["block_palette"]]
    isair = np.array([bool(_AIR.search(n)) for n in pal] + [True])        # index -1 (void) -> last entry (True)
    solid = ~isair[idx]                                                  # idx == -1 indexes the appended True
    return sx, sy, sz, solid, idx, pal

_NATURAL = re.compile(r"(^|:)(dirt|grass_block|coarse_dirt|podzol|sand|red_sand|gravel|stone|dirt_path|grass_path|mud|clay|mycelium|moss_block|moss_carpet|sandstone|snow|snow_layer|short_grass|tall_grass|fern|large_fern|dandelion|poppy|seagrass|kelp|tall_seagrass|dead_bush|[a-z_]*tulip|[a-z_]*flower[a-z_]*|azure_bluet|cornflower|allium|lily_of_the_valley|oxeye_daisy|peony|rose_bush|lilac|bamboo|sugar_cane|vine|[a-z_]*leaves)$")
def surface_masks(sx, sy, sz, solid, idx, pal, y0, gcol=None):
    """per column: wet (water block at y >= 62) and paved (the highest solid block is a street/plaza material, or - tour2 - ANY non-natural block (fence, planks, brick...) stands above the natural ground height gcol:
    a pylon foot / pad there would overwrite it, even when it is only 1 block high)"""
    isw = np.array([bool(_WATER.search(n)) for n in pal] + [False]); isp = np.array([bool(_PAVED.search(n)) for n in pal] + [False])
    ys = np.arange(sy)[None, :, None] + y0
    wet = ((isw[idx]) & (ys >= 62)).any(axis=1)
    any_col = solid.any(axis=1); top_i = sy - 1 - np.argmax(solid[:, ::-1, :], axis=1)
    topidx = np.take_along_axis(idx, top_i[:, None, :], axis=1)[:, 0, :]
    paved = any_col & isp[topidx]
    if gcol is not None:
        nat = np.array([bool(_NATURAL.search(n)) for n in pal] + [True])
        above = ys > gcol[:, None, :]                                           # cells above the natural ground of their column (ys: (1,sy,1), gcol: (sx,sz))
        paved = paved | (solid & ~nat[idx] & above).any(axis=1)
    return wet, paved

# ------------------------------------------------------------------------------------------------ the packs (latest generated version of each family)
SRV = os.path.dirname(HERE) + "/server/behavior_packs"
PACKS = [                                                                                    # tour2: the FINAL sets (what the world has / will have after the manager's phase A)
    ("settle", SRV + "/cw_set", SRV + "/cw_set/place_cmds.txt"),                               # installed packs (identical to tools/lab-extra-packs/cw_set, cw_city)
    ("metro", SRV + "/cw_city", SRV + "/cw_city/place_cmds.txt"),
    ("harbor", "/var/tmp/harbor_pack", "/var/tmp/harbor_pack/place_cmds.txt"),
    ("atlantis", "/var/tmp/atl3_pack", "/var/tmp/atl3_pack/place_cmds.txt"),
    ("deepholm", "/var/tmp/deepholm_pack2", "/var/tmp/deepholm_pack2/place_cmds.txt"),
    ("pier", "/var/tmp/fix_harbor-pier", "/var/tmp/fix_harbor-pier/place_pier_only.txt"),       # new Leviathan pier set pier_* (the 4 pier pieces only, as the manager places them)
    ("ports", "/var/tmp/ports_pack", "/var/tmp/ports_pack/place_cmds.txt"),
    ("sunscar", "/var/tmp/sun_pack2", "/var/tmp/sun_pack2/place_cmds.txt"),
    ("verdant", "/var/tmp/vrd_pack", "/var/tmp/vrd_pack/place_cmds.txt"),
    ("maze", "/var/tmp/maze_pack", "/var/tmp/maze_pack/place_cmds.txt"),
    ("pandora", "/var/tmp/pan_pack2", "/var/tmp/pan_pack2/place_cmds.txt"),
    ("verdant2", "/var/tmp/vrd_fix", "/var/tmp/vrd_fix/place_cmds.txt"),                       # newer staged versions by the attraction agents (max of old and new is taken)
    ("ports2", "/var/tmp/ports_fix", "/var/tmp/ports_fix/place_cmds.txt"),
    ("islands", "/var/tmp/fix_islands", "/var/tmp/fix_islands/place_cmds.txt"),                # final islands / deep-atlantis sets (match the live fixes; not placed, but part of the model)
    ("deepatl", "/var/tmp/fix_deep-atlantis", "/var/tmp/fix_deep-atlantis/place_cmds.txt"),
]
def pack_pieces(only=None):
    for fam, d, cmds in PACKS:
        if only and fam not in only: continue
        if not os.path.exists(cmds): continue
        for line in open(cmds):
            m = re.match(r"\s*structure load (?:cw:)?(\S+) (-?\d+) (-?\d+) (-?\d+)(.*)", line)
            if not m: continue
            name, x, y, z = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
            path = d + "/structures/cw/" + name + ".mcstructure"
            if not os.path.exists(path):                                          # deployed pack fallback
                alt = HERE + "/lab-extra-packs/cw_set/structures/cw/" + name + ".mcstructure"
                alt2 = HERE + "/lab-extra-packs/cw_city/structures/cw/" + name + ".mcstructure"
                path = alt if os.path.exists(alt) else (alt2 if os.path.exists(alt2) else path)
            yield fam, name, x, y, z, path, m.group(5).strip()


# ------------------------------------------------------------------------------------------------ live-only features (not in any structure pack)
# Everything the live world has that no pack piece describes: the live fixes of the area agents (fixes/*/*.txt: setblock / fill), entrance signs, and hand-listed keep-outs.
# The tour must not overwrite any of it (ground-level parts: pylon feet, pads, stair towers) and the deck must clear its height.
MAZE_X0 = 263                                          # maze keep-out starts here (x263..559 z-160..159): the maze pieces start at x265, the West Gate road x250..280 and the Tarn End / Fairground lots west of x263 are ordinary obstacles
BBOX_TOUR = (-177, -198, 404, 487)                       # x1 z1 x2 z2 of the tour's reach (the model box is larger)
KEEPOUT_BOXES = [                                         # (name, x1, z1, x2, z2, ytop)  ground-level keep-out columns (the elevated deck may pass above ytop)
    ("Metro Park pond lights: lever (-40,65,-26) + pedestal, ring dust + lamps, fountain (fixes/metro-towns/fix_park.txt)", -50, -41, -27, -19, 70),
    ("Metro Market plaza floor grid + MARKET neon gantry + lever (41,65,-22) (fixes/metro-towns/fix_neon*.txt)", 38, -44, 65, -17, 74),
    ("Port Liana lighthouse x232..236 z384..388 (fixes/islands/fix5_vrd_features.txt)", 230, 382, 238, 390, 92),
    ("Sandport neon marquee x316..354 z398..400 y64..80 (fixes/islands/fix6_sun_marquee.txt)", 314, 396, 356, 402, 82),
]
SIGN_FILES = ["/var/tmp/signs.txt", "tools/*signs*.txt", "fixes/*/signs*.txt"]
def live_fix_cells(bb=BBOX_TOUR, ymax=130):
    """non-air cells written by fixes/*/*.txt (skipping undo/test/removal lists and fills > 30000 blocks) -> {(x,y,z): block}"""
    cells = {}; root = os.path.dirname(HERE)
    for f in sorted(glob.glob(root + "/fixes/*/*.txt")):
        b = os.path.basename(f)
        if b.startswith("undo") or "test" in b or "rm" in b: continue
        for line in open(f):
            t = line.split()
            if not t or t[0] not in ("setblock", "fill"): continue
            try:
                if t[0] == "setblock": x1, y1, z1 = int(t[1]), int(t[2]), int(t[3]); x2, y2, z2 = x1, y1, z1; blk = t[4]
                else: x1, y1, z1, x2, y2, z2 = (int(v) for v in t[1:7]); blk = t[7]
            except (ValueError, IndexError): continue
            blk = blk.replace("minecraft:", "")
            if blk in ("air", "water"): continue
            x1, x2, y1, y2, z1, z2 = min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2), min(z1, z2), max(z1, z2)
            if y1 > ymax: continue                                   # floating things (Sky City lamps y180+, lift top) are not ground-connected: the line passes under them
            if (x2 - x1 + 1) * (y2 - y1 + 1) * (z2 - z1 + 1) > 30000 or x2 < bb[0] or x1 > bb[2] or z2 < bb[1] or z1 > bb[3]: continue
            for x in range(max(x1, bb[0]), min(x2, bb[2]) + 1):
                for y in range(y1, min(y2, ymax) + 1):
                    for z in range(max(z1, bb[1]), min(z2, bb[3]) + 1): cells[(x, y, z)] = blk
    return cells
def sign_cells(bb=BBOX_TOUR):
    """entrance signs (every sign list + `scriptevent claude:sign` lines in the fixes) inside the box -> {(x, z): ytop of the sign + post}"""
    out = {}; root = os.path.dirname(HERE)
    def add(x, y, z):
        if y is not None and (y < 60 or y > 120): return                       # underground / Sky City signs are not on the tour's ground
        if bb[0] <= x <= bb[2] and bb[1] <= z <= bb[3]: out[(x, z)] = max(out.get((x, z), 0), (y if y is not None else 64) + 3)
    for pat in SIGN_FILES:
        for f in glob.glob(pat if pat.startswith("/") else root + "/" + pat):
            if os.path.basename(f) == "tour_signs.txt": continue                   # the tour's own signs
            for line in open(f):
                m = re.match(r"[^|#]*\|(-?\d+)\|(auto|-?\d+)\|(-?\d+)\|[NESW]\|", line)
                if m: add(int(m.group(1)), None if m.group(2) == "auto" else int(m.group(2)), int(m.group(3)))
    for f in glob.glob(root + "/fixes/*/*.txt"):
        for line in open(f):
            m = re.match(r"\s*scriptevent claude:sign (-?\d+) (auto|-?\d+) (-?\d+) ", line)
            if m: add(int(m.group(1)), None if m.group(2) == "auto" else int(m.group(2)), int(m.group(3)))
    return out

# ------------------------------------------------------------------------------------------------ build
def build():
    top = np.full((NX, NZ), NONE, np.int16); own = np.zeros((NX, NZ), np.uint8)       # owner codes
    OWN = ["none", "terrain", "road", "tree", "survey"] + ["pack:" + f for f, _, _ in PACKS] + ["zone:sky", "zone:ship", "zone:maze", "scan", "live"]
    def put(x1, z1, arr, code):                                                       # arr: heights in (x,z) order starting at world (x1,z1); keeps the max
        i0, j0 = x1 - X0, z1 - Z0
        a = arr; ii0, jj0 = max(0, -i0), max(0, -j0)
        ii1, jj1 = min(a.shape[0], NX - i0), min(a.shape[1], NZ - j0)
        if ii0 >= ii1 or jj0 >= jj1: return
        a = a[ii0:ii1, jj0:jj1]; T = top[i0 + ii0:i0 + ii1, j0 + jj0:j0 + jj1]; O = own[i0 + ii0:i0 + ii1, j0 + jj0:j0 + jj1]
        m = a > T; T[m] = a[m]; O[m] = OWN.index(code)
    # 1) natural terrain (designed area) : top block y = 63 + e
    raw = np.fromfile(HERE + "/terrain_e.bin", dtype=np.int8).reshape(560, 448).astype(np.int16)
    ground = np.full((NX, NZ), NONE, np.int16); wet = np.zeros((NX, NZ), bool); paved = np.zeros((NX, NZ), bool)
    gx, gz = -288 - X0, -224 - Z0; ground[gx:gx + 560, gz:gz + 448] = 63 + raw
    put(-288, -224, 63 + raw, "terrain")
    # 2) surveys outside the designed area (z >= 224, step 2/4) : fill by nearest sample
    import scene as S; S._load()
    for (x, z), y in S._FLOOR.items():
        st = S._STEP[(x, z)]
        for dx in range(st):
            for dz in range(st):
                xx, zz = x + dx, z + dz
                if X0 <= xx <= X1 and Z0 <= zz <= Z1 and ground[xx - X0, zz - Z0] == NONE:
                    ground[xx - X0, zz - Z0] = y; top[xx - X0, zz - Z0] = y; own[xx - X0, zz - Z0] = OWN.index("survey")
    # 3) roads / rails (rail on y+1)
    rr = open(HERE + "/roads3.bin", "rb").read()
    for i in range(0, len(rr), 7):
        x, z, y, t, f = struct.unpack("<hhBBB", rr[i:i + 7])
        if X0 <= x <= X1 and Z0 <= z <= Z1 and (t < 28 or t > 39):
            v = y + 1
            if v > top[x - X0, z - Z0]: top[x - X0, z - Z0] = v; own[x - X0, z - Z0] = OWN.index("road")
    # 4) trees (designed area): trunk+canopy
    tb = open(HERE + "/trees.bin", "rb").read()
    for i in range(0, len(tb), 6):
        x, z, sp, h = struct.unpack("<hhBB", tb[i:i + 6])
        g = int(ground[x - X0, z - Z0]); g = 63 if g == NONE else g
        r = 5 if sp == 3 else (3 if sp == 2 else 3)
        a = np.full((2 * r + 1, 2 * r + 1), g + h, np.int16)
        put(x - r, z - r, a, "tree")
    # 5) pack pieces
    for fam, name, x, y, z, path, extra in pack_pieces():
        if not os.path.exists(path): print("missing", fam, name); continue
        if extra and not extra.startswith("0"): print("note rotation/mirror", name, extra)
        sx, sy, sz, solid, idx, pal = load_struct(path)
        any_col = solid.any(axis=1)
        ytop = np.where(any_col, y + (sy - 1 - np.argmax(solid[:, ::-1, :], axis=1)), NONE).astype(np.int16)
        put(x, z, ytop, "pack:" + fam)
        gsl = ground[max(x - X0, 0):max(x - X0, 0) + sx, max(z - Z0, 0):max(z - Z0, 0) + sz].astype(np.int32) if (0 <= x - X0 and x - X0 + sx <= NX and 0 <= z - Z0 and z - Z0 + sz <= NZ) else None
        if gsl is not None: gsl = np.where(gsl <= NONE, 63, gsl)
        w_, p_ = surface_masks(sx, sy, sz, solid, idx, pal, y, gsl)
        i0, j0 = x - X0, z - Z0
        if 0 <= i0 and i0 + sx <= NX and 0 <= j0 and j0 + sz <= NZ:
            wet[i0:i0 + sx, j0:j0 + sz] |= w_; paved[i0:i0 + sx, j0:j0 + sz] |= p_
    # 5b) live read-only scans (tools/live_scan.sh output saved in /var/tmp/tour/scans/*.txt): the highest non-ground block per scanned column (trees!) raises the model; a hit in the top scanned layer
    #     means 'at least this high', so +6 is added unless another scan covers the layers above
    import glob, json as _json
    covtop = np.full((NX, NZ), -999, np.int16); nontop = np.full((NX, NZ), -999, np.int16); margin_cols = np.zeros((NX, NZ), bool)
    GROUNDRE = re.compile(r"^(air|water|flowing_water|dirt|grass_block|coarse_dirt|podzol|stone|sand|gravel|snow|snow_layer|short_grass|tall_grass|fern|large_fern|dandelion|poppy|[a-z_]*flower[a-z_]*|granite|diorite|andesite|deepslate|tuff|sandstone|red_sand|clay|mud|mycelium|moss_block|moss_carpet|dirt_path|farmland|ice|packed_ice|bedrock|netherrack|[a-z_]*_ore|seagrass|kelp|tall_seagrass|dead_bush|cobblestone|mossy_cobblestone)$")
    for sf in sorted(glob.glob("/var/tmp/tour/scans/*.txt")):
        legend = {}; layers = {}
        for ln in open(sf):
            if ln.startswith("legend"):
                try: legend = _json.loads(ln[len("legend"):].strip())
                except Exception: legend = {}
            m = re.match(r"y=(-?\d+) x1=(-?\d+) z1=(-?\d+) (.*)", ln)
            if m: layers[int(m.group(1))] = (int(m.group(2)), int(m.group(3)), m.group(4).rstrip().split("|"))
        if not layers or not legend: continue
        isbad = {ch: not GROUNDRE.match(re.sub(r"\[.*", "", nm).replace("minecraft:", "")) for ch, nm in legend.items()}
        ytop = max(layers); canopy_scan = os.path.basename(sf).startswith("east")          # only the tree scans of the natural land get the +6 'there may be more above' margin
        for y, (x1, z1, rows) in layers.items():
            for dz, row in enumerate(rows):
                for dx, ch in enumerate(row):
                    i, j = x1 + dx - X0, z1 + dz - Z0
                    if not (0 <= i < NX and 0 <= j < NZ): continue
                    if y == ytop and covtop[i, j] < ytop: covtop[i, j] = ytop
                    if canopy_scan: margin_cols[i, j] = True
                    if ch != "." and isbad.get(ch, True) and nontop[i, j] < y: nontop[i, j] = y
    add = np.where(nontop > -999, nontop + np.where((nontop == covtop) & margin_cols, 6, 0), -999).astype(np.int16)
    put(X0, Z0, add, "scan")
    # 6) zones
    for (cx, cz) in ((84, -204), (160, -190), (236, -204), (84, -140), (160, -148), (244, -140)):      # Sky City pillars stand on the ground (r9 pads + margin)
        a = np.full((25, 25), 200, np.int16)
        for i in range(25):
            for j in range(25):
                if (i - 12) ** 2 + (j - 12) ** 2 > 144: a[i, j] = NONE
        put(cx - 12, cz - 12, a, "zone:sky")
    put(112, -165, np.full((9, 9), 200, np.int16), "zone:sky")                                           # Sky Lift shaft x114..118 z-163..-159 (+margin)
    sp = json.load(open("/var/tmp/ship_paths.json"))
    for key, path in sp.items():
        pa = path
        for i, (x, z, o) in enumerate(pa):
            hx, hz = (46, 12) if o in (0, 2) else (12, 46)
            put(x - hx, z - hz, np.full((2 * hx + 1, 2 * hz + 1), 105, np.int16), "zone:ship")
            if i and pa[i - 1][:2] == (x, z) and pa[i - 1][2] != o: put(x - 48, z - 48, np.full((97, 97), 105, np.int16), "zone:ship")
    put(MAZE_X0, -160, np.full((560 - MAZE_X0, 320), 100, np.int16), "zone:maze")                                       # maze keep-out x250..559 z-160..159
    # 7) live-only features: raise `top` to the feature height (deck clearance) and record the protected columns in `nogo` (highest protected y per column)
    nogo = np.full((NX, NZ), NONE, np.int16); cellmax = {}
    for (x, y, z) in live_fix_cells():
        if (x, z) not in cellmax or cellmax[(x, z)] < y: cellmax[(x, z)] = y
    live_top = np.full((NX, NZ), NONE, np.int16)
    def protect(x1, z1, x2, z2, ytop, dil=0, raise_top=True):
        a, b, c, d = max(x1 - dil, X0) - X0, min(x2 + dil, X1) - X0, max(z1 - dil, Z0) - Z0, min(z2 + dil, Z1) - Z0
        if a > b or c > d: return
        sl = (slice(a, b + 1), slice(c, d + 1)); nogo[sl] = np.maximum(nogo[sl], ytop)
        if raise_top:
            x, z = np.meshgrid(np.arange(max(x1, X0), min(x2, X1) + 1) - X0, np.arange(max(z1, Z0), min(z2, Z1) + 1) - Z0, indexing="ij"); live_top[x, z] = np.maximum(live_top[x, z], ytop)
    for (x, z), y in cellmax.items(): protect(x, z, x, z, y + 1, dil=1, raise_top=False); protect(x, z, x, z, y, raise_top=True)
    for (x, z), y in sign_cells().items(): protect(x, z, x, z, y, dil=1, raise_top=False)
    for (nm, x1, z1, x2, z2, yt) in KEEPOUT_BOXES: protect(x1, z1, x2, z2, yt)
    put(X0, Z0, live_top, "live")
    np.savez_compressed(CACHE, top=top, own=own, ground=ground, owners=np.array(OWN), wet=wet, paved=paved, nogo=nogo)
    print("saved", CACHE, "known columns", int((top > NONE).sum()))

class Obst:
    def __init__(self):
        d = np.load(CACHE); self.top, self.own, self.ground = d["top"], d["own"], d["ground"]; self.owners = list(d["owners"])
        self.wet = d["wet"]; self.paved = d["paved"]; self.nogo = d["nogo"]
    def T(self, x, z):
        x, z = int(round(x)), int(round(z))
        if not (X0 <= x <= X1 and Z0 <= z <= Z1): return NONE
        return int(self.top[x - X0, z - Z0])
    def G(self, x, z):
        x, z = int(round(x)), int(round(z))
        if not (X0 <= x <= X1 and Z0 <= z <= Z1): return NONE
        return int(self.ground[x - X0, z - Z0])
    def owner(self, x, z): return self.owners[int(self.own[int(round(x)) - X0, int(round(z)) - Z0])]

if __name__ == "__main__":
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    if sys.argv[1] == "build": build()
    elif sys.argv[1] == "png":
        from PIL import Image
        o = Obst(); t = o.top.astype(float); s = 2
        img = np.zeros((NZ // s, NX // s, 3), np.uint8)
        for j in range(0, NZ - s, s):
            for i in range(0, NX - s, s):
                v = t[i:i + s, j:j + s].max()
                if v <= NONE: c = (20, 20, 30)
                elif v < 62: c = (30, 70, 140)
                elif v <= 62: c = (50, 110, 190)
                else:
                    h = min(1.0, (v - 62) / 90.0); c = (int(90 + 150 * h), int(140 + 90 * h * (1 - h * 0.5)), int(80 + 140 * h))
                img[j // s, i // s] = c
        Image.fromarray(img).save(sys.argv[2]); print("png", sys.argv[2])
