#!/usr/bin/env python3
"""Small railway station for towns: a straight run of the rail line near the town centre gets two platforms (3 wide, with a yellow safety line), outer-edge steps, a canopy
with lanterns and benches; the station house is placed behind one platform by settle_build (type "station").  The rail itself and its bed are never touched.
plan_station(prof, rail_names, cx, cz, R) -> dict(cells, lat, y) or None ; draw_platforms(st, plan, tx0, tz0, G, roads, E)"""
import math

STAIR_DIR = {(1, 0): "E", (-1, 0): "W", (0, 1): "S", (0, -1): "N"}
DIR = {"E": 0, "W": 1, "S": 2, "N": 3}
def stair(mat, asc): return f'{mat}_stairs ["weirdo_direction"={DIR[asc]},"upside_down_bit"=false]'
def slab(mat, top=False): return f'{mat}_slab ["minecraft:vertical_half"="{"top" if top else "bottom"}"]'

def plan_station(prof, rail_names, cx, cz, R, length=28):
    """find the window of `length` path cells nearest the centre that is nearly straight (minor displacement <= 3), level (constant y), dry and not in a tunnel"""
    best = None
    for rn in rail_names:
        p = prof.get(rn)
        if not p: continue
        path = [tuple(c) for c in p["path"]]; ys = p["y"]; tun = p["tun"]; wet = p["wet"]; n = len(path)
        for s in range(0, n - length):
            seg = path[s:s + length]
            if any(tun[s + k] or wet[s + k] for k in range(length)) or len({ys[s + k] for k in range(length)}) > 2: continue
            dx, dz = seg[-1][0] - seg[0][0], seg[-1][1] - seg[0][1]
            if min(abs(dx), abs(dz)) > 14: continue
            mid = seg[length // 2]; dist = math.hypot(mid[0] - cx, mid[1] - cz)
            key = (min(abs(dx), abs(dz)) > 3, dist)
            if dist < R * 1.3 and (best is None or key < best[0]): best = (key, rn, s, dx, dz, ys[s])
    if not best: return None
    key, rn, s, dx, dz, y = best; dist = key[1]
    d = (1 if dx > 0 else -1, 0) if abs(dx) >= abs(dz) else (0, 1 if dz > 0 else -1)
    path = [tuple(c) for c in prof[rn]["path"]]
    ysl = prof[rn]["y"][s:s + length]
    return dict(route=rn, cells=path[s:s + length], axis=d, lat=(-d[1], d[0]), y=y, ys=ysl, dist=dist)

def platform_cells(plan, side, k0=3, k1=6):
    lx, lz = plan["lat"]
    return [((c[0] + lx * side * k, c[1] + lz * side * k), k) for c in plan["cells"] for k in range(k0, k1 + 1)]

def draw_platforms(st, plan, tx0, tz0, G, roads, E, occ):
    """draw both platforms + canopy; returns the set of world cells used. Platform surface block level = the rail bed level of each path cell (stairs where it steps up)."""
    used = set(); by_side = {}; lx, lz = plan["lat"]; ys = plan["ys"]; n = len(plan["cells"])
    for side in (1, -1):
        cells = platform_cells(plan, side, 3, 7)
        def blocked(c):
            r = roads.get(c)
            return E(*c) < 0 or (r is not None and ((r[2] & 0x3f) > 0 or r[1] in (3, 4, 5, 6, 7, 13, 14) or r[1] >= 16))
        if any(blocked(c) for c, k in cells): continue                           # keep clear of road surfaces / rails / water (slopes, shoulders and bed edges may be rebuilt)
        toward = STAIR_DIR[(-lx * side, -lz * side)]                            # the way from the outer edge toward the track
        by_side[side] = set()
        for idx, base in enumerate(plan["cells"]):
            pv = G + ys[idx] - 63
            step = None
            if idx > 0 and ys[idx] != ys[idx - 1]: step = STAIR_DIR[plan["axis"]] if ys[idx] > ys[idx - 1] else STAIR_DIR[(-plan["axis"][0], -plan["axis"][1])]
            c7 = (base[0] + lx * side * 7, base[1] + lz * side * 7); nsteps = max(1, pv - (G + E(*c7)))      # ramp length from the ground up to the platform
            for k in range(3, 7 + nsteps):
                c = (base[0] + lx * side * k, base[1] + lz * side * k); x, z = c[0] - tx0, c[1] - tz0
                if k >= 7:
                    j = k - 7; lvl = pv - j
                    if (c in roads and roads[c][1] != 0) or E(*c) < 0: continue
                    st.fill(x, 0, z, x, lvl - 1, z, "dirt"); st.set(x, lvl, z, stair("stone_brick", toward)); st.fill(x, lvl + 1, z, x, lvl + 7, z, "air")
                    used.add(c); by_side[side].add(c); continue
                st.fill(x, 0, z, x, pv - 1, z, "dirt")
                if False: pass
                elif step and k > 3: st.set(x, pv, z, stair("polished_andesite", step))
                elif k == 3: st.set(x, pv, z, "yellow_concrete")
                else: st.set(x, pv, z, "polished_andesite" if (idx + k) % 5 else "smooth_stone")
                st.fill(x, pv + 1, z, x, pv + 7, z, "air")
                used.add(c); by_side[side].add(c)
        for idx, base in enumerate(plan["cells"]):                              # canopy: posts at k=6 every 6 cells, slab roof over k=3..7, bench + lantern
            pv = G + ys[idx] - 63
            for k in range(3, 8):
                c = (base[0] + lx * side * k, base[1] + lz * side * k); x, z = c[0] - tx0, c[1] - tz0
                if 2 <= idx <= n - 3: st.set(x, pv + 5, z, slab("stone_brick"))
            if idx % 6 == 2 and 2 <= idx <= n - 3:
                px, pz = base[0] + lx * side * 6 - tx0, base[1] + lz * side * 6 - tz0
                st.fill(px, pv + 1, pz, px, pv + 4, pz, "oak_fence"); st.set(px, pv + 4, pz, "dark_oak_log")
                qx, qz = base[0] + lx * side * 5 - tx0, base[1] + lz * side * 5 - tz0
                st.set(qx, pv + 4, qz, 'lantern ["hanging"=true]')
            if idx % 6 == 5 and 3 <= idx <= n - 4 and ys[idx] == ys[idx - 1] == ys[min(idx + 1, n - 1)]:
                bx, bz = base[0] + lx * side * 6 - tx0, base[1] + lz * side * 6 - tz0
                st.set(bx, pv + 1, bz, stair("spruce", toward))
    return used, by_side
