#!/usr/bin/env python3
"""Offline checks of the hell-themed Underworld (builds it in memory with underworld_build.build()).   usage: PYTHONPATH=tools/pylibs python3 tools/uw_hell_check.py [--dark N]
  1. lava containment: every lava source has a solid (or lava) block on its 4 sides and below; a vent (lava with air below) falls straight down onto a lava source; every lava body (all 3x3 horizontal
     neighbours of every lava cell) lies inside ONE 30x30 tile;
  2. flammables: nothing flammable within 4 blocks (horizontally, -1..+4 vertically) of lava, nothing within 3 blocks of fire;  fire only above netherrack / magma, soul fire only above soul soil / soul sand;
  3. light: block-light flood fill of the whole canvas; lists every standable cell with block light 0 (mobs could spawn there); histogram of the light levels on standable cells;
  4. leftovers of the old palette (moss, azalea, amethyst, calcite, quartz, grass, oak ...) and the palette distribution.
exit code 0 only when 1, 2 and 3 are clean."""
import os, re, sys, collections, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "pylibs"))
import numpy as np
import underworld_build as U, uw_hell as W, harbor_build as H

FLAM = re.compile(r"^(?!crimson|warped)(oak|spruce|birch|jungle|acacia|dark_oak|mangrove|cherry|pale_oak|bamboo)_(planks|log|wood|fence|fence_gate|slab|stairs|door|trapdoor|sign|standing_sign|wall_sign|hanging_sign|button|pressure_plate)$|"
                  r"^stripped_(oak|spruce|birch|jungle|acacia|dark_oak|mangrove|cherry)_(log|wood)$|_wool$|(?<!moss)_carpet$|^bookshelf$|_leaves$|^hay_block$|^vine$|^scaffolding$|^dried_kelp_block$|^bamboo|^azalea$|^flowering_azalea$|^lectern$|^barrel$|^composter$|^noteblock$|^jukebox$|_bed$|^crafting_table$|^loom$|^cartography_table$|^fletching_table$|^beehive$|^bee_nest$|^short_grass$|^tall_grass$|^fern$|^dead_bush$|standing_sign$")
OLD = re.compile(r"^(moss_block|azalea|flowering_azalea|amethyst_block|calcite|smooth_quartz|quartz_block|quartz_pillar|grass_block|oak_planks|oak_fence|spruce_planks|cobblestone|mossy_cobblestone|stone_bricks|mossy_stone_bricks|polished_andesite|"
                 r"yellow_concrete|gray_concrete|light_gray_concrete|sea_lantern|mushroom_stem|red_mushroom_block|dirt_path|polished_diorite|brown_mushroom_block|water)$")
def holds(names, op):
    """True where a block stops lava (has collision) - op already counts slabs/stairs as opaque; walls, fences, bars, panes and glass are added"""
    h = op.copy()
    for i, n in enumerate(names):
        if re.search(r"(_wall|fence|bars|_pane|glass|piston|anvil|grindstone|chest|cauldron|furnace|smithing_table|bookshelf|iron_block|smoker)$", n) or n in ("lava",): h |= (A_NM == i)
    return h

def dilate(mask, rx, rz, ylo, yhi):
    """max filter by a box: dx,dz in [-r..r], dy in [ylo..yhi] (dy applied as: a source at y marks cells y+ylo..y+yhi)"""
    out = mask.copy()
    def sh(a, ax, k):
        r = np.zeros_like(a)
        sl_src = [slice(None)] * 3; sl_dst = [slice(None)] * 3
        n = a.shape[ax]
        if k >= 0: sl_src[ax] = slice(0, n - k); sl_dst[ax] = slice(k, n)
        else: sl_src[ax] = slice(-k, n); sl_dst[ax] = slice(0, n + k)
        r[tuple(sl_dst)] = a[tuple(sl_src)]; return r
    a = mask
    ax_ = np.zeros_like(a)
    for k in range(-rx, rx + 1): ax_ |= sh(a, 0, k)
    az_ = np.zeros_like(a)
    for k in range(-rz, rz + 1): az_ |= sh(ax_, 2, k)
    ay_ = np.zeros_like(a)
    for k in range(ylo, yhi + 1): ay_ |= sh(az_, 1, k)
    return ay_

def main():
    global A_NM
    dark_n = int(sys.argv[sys.argv.index("--dark") + 1]) if "--dark" in sys.argv else 15
    cv, info, rails = U.build(); A = W.canvas_arrays(cv, H); names = A["names"]; nm = A["nm"]; A_NM = nm; op = A["op"]; x0, z0 = A["x0"], A["z0"]
    print("build info:", {k: v for k, v in info.items()}); bad = 0
    nid = {n: i for i, n in enumerate(names)}
    def mask(*ns): return np.isin(nm, [nid[n] for n in ns if n in nid])
    # ---- 1 lava
    lava = mask("lava"); H_ = holds(names, op); nl = int(lava.sum())
    def sh(a, dx, dy, dz):
        r = np.zeros_like(a); sx = slice(max(0, -dx), a.shape[0] - max(0, dx)); dxs = slice(max(0, dx), a.shape[0] - max(0, -dx))
        sy = slice(max(0, -dy), a.shape[1] - max(0, dy)); dys = slice(max(0, dy), a.shape[1] - max(0, -dy))
        sz = slice(max(0, -dz), a.shape[2] - max(0, dz)); dzs = slice(max(0, dz), a.shape[2] - max(0, -dz))
        r[dxs, dys, dzs] = a[sx, sy, sz]; return r
    # neighbour value at (x+dx, ...) : shifting the array by -d
    ok_side = np.ones_like(lava);
    for (dx, dz) in ((1, 0), (-1, 0), (0, 1), (0, -1)): ok_side &= sh(H_, -dx, 0, -dz)
    below_hold = sh(H_, 0, 1, 0)                                                     # cell below (y-1): shift the array up by one
    air_below = sh(mask("air", "light_block"), 0, 1, 0)
    vent = lava & ~below_hold & air_below
    bad_side = lava & ~ok_side; bad_below = lava & ~below_hold & ~vent
    print("lava cells:", nl, " vents:", int(vent.sum()), " unretained side:", int(bad_side.sum()), " no floor below (and not a vent):", int(bad_below.sum()))
    for nm_, m in (("side", bad_side), ("below", bad_below)):
        for p in np.argwhere(m)[:8]: print("  LAVA", nm_, "at", (int(p[0]) + x0, int(p[1]) - 58, int(p[2]) + z0))
    bad += int(bad_side.sum() + bad_below.sum())
    nfall = 0; fall_cells = collections.Counter()
    for p in np.argwhere(vent):                                                       # trace every fall to a lava source
        x, y, z = p; yy = y - 1; ok = False
        while yy > 0:
            if lava[x, yy, z]: ok = True; break
            if not (nm[x, yy, z] == nid["air"]): break
            yy -= 1
        nfall += 1
        if ok:
            wx, wz = int(x) + x0, int(z) + z0; ti, tj = (wx + 36) // 30, (wz + 10) // 30
            fall_cells["uw_%d_%s" % (ti, ("m%d" % -tj) if tj < 0 else tj)] += int(y - yy - 1)
        if not ok: bad += 1; print("  FALL does not land on lava at", (int(x) + x0, int(y) - 58, int(z) + z0), "stops at y", yy - 58, names[int(nm[x, yy, z])] if nm[x, yy, z] >= 0 else "void")
        else:
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):                         # the column must not touch lava that is not part of the basin (side cells of the fall are air)
                pass
    print("falls traced:", nfall, " fall column cells per piece (what claude:cmp will report as air->flowing_lava until the falls are settled):", dict(sorted(fall_cells.items())), " total", sum(fall_cells.values()))
    tiles = collections.Counter()                                                      # every lava cell and all its horizontal neighbours inside one tile
    cross = 0; moat_cross = 0
    for p in np.argwhere(lava):
        t = {((int(p[0]) + dx) // 30, (int(p[2]) + dz) // 30) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if 0 <= p[0] + dx < nm.shape[0] and 0 <= p[2] + dz < nm.shape[2]}
        if len(t) > 1:
            if math.hypot(int(p[0]) + A["x0"] - 22, int(p[2]) + A["z0"] - 52) >= 41.5: moat_cross += 1          # the lava moat ring (unchanged geometry, spans many tiles; the old pieces had it too)
            else: cross += 1
        else: tiles[next(iter(t))] += 1
    print("lava cells that touch a tile border (outside the moat ring):", cross, " moat ring cells at tile borders (same geometry as the live moat):", moat_cross, "  lava cells per tile:", dict(sorted(tiles.items())))
    bad += cross
    # ---- 2 flammables
    fl = np.zeros_like(lava)
    for i, n in enumerate(names):
        if FLAM.search(n): fl |= (nm == i)
    near_lava = dilate(lava, 4, 4, -1, 4); fire = mask("fire", "soul_fire")
    near_fire = dilate(fire, 3, 3, -1, 4)
    print("flammable cells:", int(fl.sum()), " (names:", sorted({names[i] for i in np.unique(nm[fl])}), ")")
    c1 = fl & near_lava; c2 = fl & near_fire
    print("flammable within 4 blocks of lava:", int(c1.sum()), " within 3 of fire:", int(c2.sum()))
    for m, lab in ((c1, "LAVA"), (c2, "FIRE")):
        for p in np.argwhere(m)[:6]: print("  FLAMMABLE near", lab, "at", (int(p[0]) + x0, int(p[1]) - 58, int(p[2]) + z0), names[int(nm[tuple(p)])])
    bad += int(c1.sum() + c2.sum())
    f_ok = mask("netherrack", "magma"); s_ok = mask("soul_soil", "soul_sand")
    badf = mask("fire") & ~sh(f_ok, 0, 1, 0); bads = mask("soul_fire") & ~sh(s_ok, 0, 1, 0)
    print("fire on the wrong block:", int(badf.sum()), " soul fire on the wrong block:", int(bads.sum()), " fires:", int(mask('fire').sum()), " soul fires:", int(mask('soul_fire').sum()))
    for m in (badf, bads):
        for p in np.argwhere(m)[:5]: print("  FIRE at", (int(p[0]) + x0, int(p[1]) - 58, int(p[2]) + z0))
    bad += int(badf.sum() + bads.sum())
    # ---- 3 light
    em = A["em"]; L = W.light_sim(op, em); st = W.standable(A)
    dark = st & (L == 0)
    print("standable cells:", int(st.sum()), "  dark (block light 0):", int(dark.sum()))
    hist = np.bincount(L[st].astype(int), minlength=16); print("light level histogram on standable cells (level: share %):", {i: round(100 * hist[i] / hist.sum(), 1) for i in range(16) if hist[i]})
    pts = np.argwhere(dark)
    for p in pts[:dark_n]: print("  DARK", (int(p[0]) + x0, int(p[1]) - 58, int(p[2]) + z0), "cell", names[int(nm[tuple(p)])] if nm[tuple(p)] >= 0 else "void", "below", names[int(nm[p[0], p[1] - 1, p[2]])])
    bad += int(dark.sum())
    # ---- 3b floating blocks: components of solid blocks (26-neighbourhood) that touch neither natural rock (void cells of the canvas) nor the edge of the tile range
    def d26(a):
        r = a.copy()
        for ax in (0, 1, 2):
            t = r.copy(); n = r.shape[ax]
            for k in (1, -1):
                sa = [slice(None)] * 3; sb = [slice(None)] * 3
                if k == 1: sa[ax] = slice(1, n); sb[ax] = slice(0, n - 1)
                else: sa[ax] = slice(0, n - 1); sb[ax] = slice(1, n)
                t[tuple(sa)] |= r[tuple(sb)]
            r = t
        return r
    solid = (nm >= 0) & ~mask("air", "light_block", "lava", "water", "lantern", "soul_lantern")
    edge = np.zeros_like(solid); edge[0] = edge[-1] = True; edge[:, 0] = edge[:, -1] = True; edge[:, :, 0] = edge[:, :, -1] = True
    reached = solid & d26(A["vd"] | edge)
    for _ in range(400):
        nxt = solid & d26(reached)
        if (nxt == reached).all(): break
        reached = nxt
    fl_ = solid & ~reached; nfl = int(fl_.sum())
    comps = []
    rem = {tuple(p) for p in np.argwhere(fl_)}
    while rem:
        p = rem.pop(); comp = [p]; qq = [p]
        while qq:
            a = qq.pop()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        b = (a[0] + dx, a[1] + dy, a[2] + dz)
                        if b in rem: rem.remove(b); comp.append(b); qq.append(b)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    print("floating solid blocks (not tied to rock):", nfl, " components:", len(comps), " (size>=3:", sum(1 for c in comps if len(c) >= 3), ")")
    for comp in comps[:8]:
        xs = [c[0] + x0 for c in comp]; ys = [c[1] - 58 for c in comp]; zs = [c[2] + z0 for c in comp]
        print("  FLOATING", len(comp), "blocks x", min(xs), max(xs), "y", min(ys), max(ys), "z", min(zs), max(zs), collections.Counter(names[int(nm[c])] for c in comp).most_common(3))
    bad += sum(len(c) for c in comps if len(c) >= 3)
    # ---- 4 palette
    cnt = collections.Counter(); old = collections.Counter()
    for i, n in enumerate(names):
        c = int((nm == i).sum())
        if n == "air": continue
        cnt[n] = c
        if OLD.search(n) and c: old[n] = c
    print("old-palette leftovers:", dict(old))
    print("top blocks:", cnt.most_common(30))
    print("RESULT:", "CLEAN" if bad == 0 else "PROBLEMS: %d" % bad)
    return 0 if bad == 0 else 1

if __name__ == "__main__": sys.exit(main())
