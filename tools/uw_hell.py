#!/usr/bin/env python3
"""Helpers of the Underworld hell retheme (used by underworld_build.py and uw_hell_check.py):
  * install_substitution(Canvas, map): old overworld materials hard-coded in the shared building generators are mapped to hell materials while drawing; set_hall_sub(extra) adds per-hall mappings
  * VENTS / VENT_LANDING: lava vents (ceiling lava sources) registered by the builder
  * canvas_arrays(cv, H): the whole Underworld canvas as numpy arrays (opaque, emission, void, liquid) for the light simulation and the lava/fire checks
  * light_sim(...): block-light flood fill (Manhattan distance, opaque blocks stop light, opaque emitters keep their own level)
  * cover_lights(cv, H, level, g): puts invisible light blocks of LIGHT_LEVEL on standable cells that have block light 0 (greedy rounds, spaced), so hostile mobs cannot spawn anywhere that can be walked on"""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pylibs"))
import numpy as np

VENTS = []            # (x, z) of every lava vent
VENT_LANDING = {}
STATS = {}
_SUB = {}; _HALL = {}; _cache = {}
def set_hall_sub(extra): _HALL.clear(); _HALL.update(extra); _cache.clear()
_name_re = re.compile(r'^(?:minecraft:)?([a-z0-9_]+)(.*)$', re.S)
def sub(b):
    r = _cache.get(b)
    if r is None:
        m = _name_re.match(b) if b != "void" else None
        if m:
            n = m.group(1); n2 = _HALL.get(n, _SUB.get(n, n)); r = (n2 + m.group(2)) if n2 != n else b
        else: r = b
        _cache[b] = r
    return r
raw_set = None
def install_substitution(Canvas, base):
    global raw_set
    _SUB.clear(); _SUB.update(base)
    if getattr(Canvas, "_hell_patched", False): return
    o_set, o_fill = Canvas.set, Canvas.fill; raw_set = o_set
    Canvas.set = lambda self, x, y, z, b: o_set(self, x, y, z, sub(b))
    Canvas.fill = lambda self, x1, y1, z1, x2, y2, z2, b: o_fill(self, x1, y1, z1, x2, y2, z2, sub(b))
    Canvas._hell_patched = True

# ---------------------------------------------------------------------------------------------------------------- classification by block name
EMIT = {"lava": 15, "fire": 15, "soul_fire": 10, "lantern": 15, "soul_lantern": 10, "shroomlight": 15, "glowstone": 15, "sea_lantern": 15, "magma": 3, "crying_obsidian": 10,
        "lit_redstone_lamp": 15, "torch": 14, "soul_torch": 10, "beacon": 15, "ochre_froglight": 15, "verdant_froglight": 15, "pearlescent_froglight": 15, "jack_o_lantern": 15,
        "respawn_anchor": 15, "blast_furnace": 0, "campfire": 15, "soul_campfire": 10, "enchanting_table": 7, "cauldron": 0, "redstone_block": 0}
_TRANSP = re.compile(r"(^|_)(air|light_block|glass|pane|bars|lantern|rail|lava|water|fire|fence|wall|carpet|torch|chain|vines|vine|roots|fungus|sprouts|sign|button|ladder|door|trapdoor|candle|banner|web|"
                     r"flower|mushroom|plate|lever|bed|sapling|dripstone|chest|anvil|grindstone|cauldron|bookshelf_none|pressure_plate|skull|head|scaffolding|redstone_wire)(_|$)")
_OPAQUE_FORCE = re.compile(r"^(light_gray_stained_glass_none)$")
def classify(name, states=None):
    n = name.replace("minecraft:", "")
    em = EMIT.get(n, 0)
    if n == "light_block": em = int((states or {}).get("block_light_level", 0))
    if n == "cauldron" and (states or {}).get("cauldron_liquid") == "lava": em = 15
    if n == "magma": em = 3
    opaque = not _TRANSP.search(n)
    if n in ("mushroom_stem", "red_mushroom_block", "brown_mushroom_block"): opaque = True
    if n.endswith("_wall") or n.endswith("fence") or n.endswith("_pane") or n in ("iron_bars", "lava", "water", "piston", "stone_button", "anvil", "grindstone", "chest", "air"): opaque = False
    if n.endswith("slab") or n.endswith("stairs"): opaque = True                       # pessimistic: a slab / stair stops light in this model
    liquid = n in ("lava", "water", "flowing_lava", "flowing_water")
    return opaque, em, liquid

def canvas_arrays(cv, H):
    """returns dict(op, em, void, liq, x0, z0, y0, names) over the whole allowed tile range; arrays are indexed [x - x0, y_struct, z - z0]"""
    ti = [k[0] for k in cv.t]; tj = [k[1] for k in cv.t]
    i0, i1, j0, j1 = min(ti), max(ti), min(tj), max(tj)
    P, HT = H.P, H.HT
    NX, NZ = (i1 - i0 + 1) * P, (j1 - j0 + 1) * P
    op = np.ones((NX, HT, NZ), bool); em = np.zeros((NX, HT, NZ), np.int8); vd = np.ones((NX, HT, NZ), bool); lq = np.zeros((NX, HT, NZ), bool)
    nm = np.zeros((NX, HT, NZ), np.int32); allnames = []; nameid = {}
    for (i, j), s in cv.t.items():
        ox, oz = (i - i0) * P, (j - j0) * P
        cells = np.array(s.cells, dtype=np.int32).reshape(P, HT, P)
        optab = np.ones(len(s.palette) + 1, bool); emtab = np.zeros(len(s.palette) + 1, np.int8); lqtab = np.zeros(len(s.palette) + 1, bool); idtab = np.zeros(len(s.palette) + 1, np.int32)
        for pi, (name, states) in enumerate(s.palette):
            o, e, l = classify(name, states); optab[pi] = o; emtab[pi] = e; lqtab[pi] = l
            key = name.replace("minecraft:", "")
            if key not in nameid: nameid[key] = len(allnames); allnames.append(key)
            idtab[pi] = nameid[key]
        c2 = np.where(cells < 0, len(s.palette), cells)                              # the extra entry = void: opaque, no light
        op[ox:ox + P, :, oz:oz + P] = optab[c2]; em[ox:ox + P, :, oz:oz + P] = emtab[c2]; vd[ox:ox + P, :, oz:oz + P] = cells < 0
        lq[ox:ox + P, :, oz:oz + P] = lqtab[c2]; nm[ox:ox + P, :, oz:oz + P] = np.where(cells < 0, -1, idtab[np.minimum(c2, len(s.palette) - 1)])
    return dict(op=op, em=em, vd=vd, lq=lq, nm=nm, names=allnames, x0=H.tile_origin(i0, j0)[0], z0=H.tile_origin(i0, j0)[1], i0=i0, j0=j0)

def light_sim(op, em, iters=15):
    L = em.astype(np.int16).copy()
    for _ in range(iters):
        m = L.copy()
        for ax in (0, 1, 2):
            a = [slice(None)] * 3; b = [slice(None)] * 3
            a[ax] = slice(1, None); b[ax] = slice(0, -1)
            m[tuple(a)] = np.maximum(m[tuple(a)], L[tuple(b)] - 1)
            m[tuple(b)] = np.maximum(m[tuple(b)], L[tuple(a)] - 1)
        Ln = np.where(op, em, np.maximum(em, m)).astype(np.int16); Ln = np.maximum(Ln, 0)
        if (Ln == L).all(): break
        L = Ln
    return L

AIRY = {"air", "light_block", "crimson_roots", "warped_roots", "nether_sprouts", "crimson_fungus", "warped_fungus", "weeping_vines", "twisting_vines", "rail", "black_carpet", "gray_carpet", "purple_carpet", "red_carpet",
        "hanging_roots", "glow_lichen", "stone_button", "soul_fire", "fire"}
_SUPPORT_OK = re.compile(r"(iron_bars|_wall|_fence|chain)$")
def fix_standing_lanterns(cv):
    """a standing lantern only survives on a full block, bars, a fence, a wall or a chain: remove the ones the generators put on a stair / slab / glass / plant (the game would pop them off); returns how many"""
    n = 0
    for s in cv.t.values():
        pal = s.palette
        lant = {i for i, (nm, st) in enumerate(pal) if nm.endswith("lantern") and nm != "minecraft:sea_lantern" and not st.get("hanging", False)}
        if not lant: continue
        for x in range(s.sx):
            for y in range(1, s.sy):
                for z in range(s.sz):
                    c = s.cells[s.idx(x, y, z)]
                    if c not in lant: continue
                    b = s.cells[s.idx(x, y - 1, z)]
                    if b < 0: s.cells[s.idx(x, y, z)] = 0; n += 1; continue
                    nm, st = pal[b]; nm = nm.replace("minecraft:", "")
                    o, em, lq = classify(nm, st)
                    if _SUPPORT_OK.search(nm): continue
                    if nm.endswith(("_stairs", "_slab")):
                        top = (st.get("upside_down_bit") is True) or st.get("minecraft:vertical_half") == "top"
                        if top: continue
                        s.cells[s.idx(x, y, z)] = 0; n += 1; continue
                    if not o or lq: s.cells[s.idx(x, y, z)] = 0; n += 1
    return n

def standable(A):
    """cells where a hostile mob could spawn / a player stands: a free cell (air, plants, rails, carpets, ...) with a free cell above and something solid underneath"""
    op, vd, lq, nm, names = A["op"], A["vd"], A["lq"], A["nm"], A["names"]
    ids = [i for i, n in enumerate(names) if n in AIRY]
    free = np.isin(nm, ids) & ~vd
    st = np.zeros_like(free)
    st[:, 1:-1, :] = free[:, 1:-1, :] & free[:, 2:, :] & op[:, :-2, :] & (~vd[:, :-2, :])
    return st

def cover_lights(cv, H, level, g, verbose=False):
    """greedy rounds: every standable cell with block light 0 gets a light_block (at the cell, or above a rail) - spaced by `level` so one light serves its whole neighbourhood"""
    A = canvas_arrays(cv, H); op, em = A["op"], A["em"].copy(); st = standable(A)
    P, HT = H.P, H.HT; x0, z0 = A["x0"], A["z0"]
    vent_cols = {(vx - x0, vz - z0) for (vx, vz) in VENTS}
    placed = 0; skipped = 0; rounds = 0
    blk = f'light_block ["block_light_level"={level}]'
    air_id = A["names"].index("air") if "air" in A["names"] else -9
    while True:
        L = light_sim(op, em)
        dark = np.argwhere(st & (L == 0)); rounds += 1
        if len(dark) == 0 or rounds > 12: break
        blocked = np.zeros(op.shape, bool); chosen = 0
        for (ix, iy, iz) in dark:
            if blocked[ix, iy, iz]: continue
            if (ix, iz) in vent_cols: skipped += 1; continue
            tgt = None
            for dy in (0, 1):                                                         # the cell itself, or the one above a rail / plant
                yy = iy + dy
                if A["nm"][ix, yy, iz] == air_id and not op[ix, yy, iz] and em[ix, yy, iz] == 0: tgt = (ix, yy, iz); break
            if tgt is None: skipped += 1; blocked[ix, iy, iz] = True; continue
            em[tgt] = level; chosen += 1
            r = level - 1
            blocked[max(0, ix - r):ix + r + 1, max(0, iy - r):iy + r + 1, max(0, iz - r):iz + r + 1] = True
            cv.set(ix + x0, tgt[1] - H.YOFF, iz + z0, blk); placed += 1
        if verbose: print("light round", rounds, "dark", len(dark), "placed", chosen)
        if chosen == 0: break
    L = light_sim(op, em); dark = int((st & (L == 0)).sum())
    return dict(lights=placed, rounds=rounds, standable=int(st.sum()), dark_left=dark, skipped=skipped)
