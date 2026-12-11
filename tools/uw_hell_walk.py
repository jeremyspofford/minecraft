#!/usr/bin/env python3
"""Offline walkability comparison OLD vs HELL (same model as tools/walkcheck.py: no jumping, level moves, down 1, up 1 only onto a stair that ascends in the direction of travel, 2 free cells above the support,
free = air / carpet / light block / rail).  Builds both generators in memory, floods the walkable area from the four platform start cells and from the Erebus floor start, and reports per level the reachable cell
count and every cluster of cells that were reachable in the old build but are not any more.   usage: PYTHONPATH=tools/pylibs python3 tools/uw_hell_walk.py"""
import os, sys, re, collections, importlib.machinery, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "pylibs"))
import numpy as np
import uw_hell as W, harbor_build as H

STARTS = {"S1": (22, 20, 96), "S2": (22, -4, 6), "S3": (22, -28, 96), "S4": (22, -52, 6)}
ASC = {0: (1, 0), 1: (-1, 0), 2: (0, 1), 3: (0, -1)}
def load(path, name):
    ld = importlib.machinery.SourceFileLoader(name, path); spec = importlib.util.spec_from_loader(name, ld); m = importlib.util.module_from_spec(spec); ld.exec_module(m); return m

def grid_of(cv):
    """kind grid: 0 = solid, 1 = free, 2 = stair (+ direction), 3 = slab / other non-support; from the canvas palette"""
    ti = [k[0] for k in cv.t]; tj = [k[1] for k in cv.t]; i0, j0 = min(ti), min(tj); P, HT = H.P, H.HT
    NX, NZ = (max(ti) - i0 + 1) * P, (max(tj) - j0 + 1) * P
    kind = np.zeros((NX, HT, NZ), np.int8); sdir = np.full((NX, HT, NZ), -1, np.int8); known = np.zeros((NX, HT, NZ), bool)
    for (i, j), s in cv.t.items():
        ox, oz = (i - i0) * P, (j - j0) * P; cells = np.array(s.cells, np.int32).reshape(P, HT, P)
        kt = np.zeros(len(s.palette) + 1, np.int8); dt = np.full(len(s.palette) + 1, -1, np.int8)
        for pi, (n, st) in enumerate(s.palette):
            n = n.replace("minecraft:", "")
            if n == "air" or n.endswith("_carpet") or n == "light_block" or n.endswith("rail") or n in ("crimson_roots", "warped_roots", "nether_sprouts", "weeping_vines", "stone_button"): kt[pi] = 1
            elif n.endswith("_stairs"): kt[pi] = 2; dt[pi] = st.get("weirdo_direction", 0)
            elif n.endswith("_slab"): kt[pi] = 3
            elif n in ("lava", "fire", "soul_fire", "water"): kt[pi] = 4
            elif n.endswith(("lantern", "_fungus")): kt[pi] = 5                                   # blocks that are in the cell but are not a floor (the model of walkcheck treats them as solid)
            else: kt[pi] = 0
        kt[len(s.palette)] = 0; c2 = np.where(cells < 0, len(s.palette), cells)
        kind[ox:ox + P, :, oz:oz + P] = kt[c2]; sdir[ox:ox + P, :, oz:oz + P] = dt[c2]; known[ox:ox + P, :, oz:oz + P] = cells >= 0
    return dict(kind=kind, sdir=sdir, known=known, x0=H.tile_origin(i0, j0)[0], z0=H.tile_origin(i0, j0)[1])

def flood(G, start):
    kind, sdir, x0, z0 = G["kind"], G["sdir"], G["x0"], G["z0"]
    NX, HT, NZ = kind.shape
    def free(x, y, z): return 0 <= x < NX and 0 <= y < HT and 0 <= z < NZ and kind[x, y, z] == 1
    def standable(x, y, z): return 0 <= x < NX and 1 <= y < HT - 2 and kind[x, y, z] in (0, 2) and free(x, y + 1, z) and free(x, y + 2, z)
    sx, sy, sz = start[0] - x0, start[1] + 58, start[2] - z0
    seen = {(sx, sy, sz)}; q = collections.deque([(sx, sy, sz)])
    while q:
        x, y, z = q.popleft()
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, nz = x + dx, z + dz
            for ny in (y, y + 1, y - 1):
                if (nx, ny, nz) in seen or not standable(nx, ny, nz): continue
                if ny == y + 1:
                    if kind[nx, ny, nz] != 2: continue
                    ax, az = ASC[int(sdir[nx, ny, nz])]
                    if (dx, dz) == (-ax, -az): continue
                seen.add((nx, ny, nz)); q.append((nx, ny, nz))
    return seen

def main():
    res = {}
    old = load(os.path.join(HERE, "underworld_build.py.before_hell"), "uw_old"); cv, info, rails = old.build(); res["old"] = grid_of(cv)     # the old one first: the new module patches the shared Canvas class
    new = load(os.path.join(HERE, "underworld_build.py"), "uw_new"); cv, info, rails = new.build(); res["new"] = grid_of(cv)
    # unreachable standable cells on the floor plane of every hall / the city (a closed door or a blocked street leaves a cluster): old vs new
    planes = {"S1": (20, (-33, 113, 77, 141)), "S2": (-4, (-33, -69, 77, -10)), "S3": (-28, (-33, 113, 77, 165)), "S4": (-52, (-33, -69, 77, -10)), "Erebus": (-56, (-24, 8, 68, 96))}
    for tag in ("old", "new"):
        G = res[tag]; reach = set()
        for st in list(STARTS.values()): reach |= flood(G, st)
        kind, x0, z0 = G["kind"], G["x0"], G["z0"]; NX, HT, NZ = kind.shape
        def free(x, y, z): return kind[x, y, z] == 1
        for hall, (fy, (a, b, c, d)) in planes.items():
            cells = set()
            for x in range(a, c + 1):
                for z in range(b, d + 1):
                    ix, iy, iz = x - x0, fy + 58, z - z0
                    if kind[ix, iy, iz] in (0, 2) and free(ix, iy + 1, iz) and free(ix, iy + 2, iz) and (ix, iy, iz) not in reach: cells.add((ix, iy, iz))
            rem = set(cells); big = []
            while rem:
                p0 = rem.pop(); comp = [p0]; qq = [p0]
                while qq:
                    a0 = qq.pop()
                    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        b0 = (a0[0] + dx, a0[1], a0[2] + dz)
                        if b0 in rem: rem.remove(b0); comp.append(b0); qq.append(b0)
                if len(comp) >= 6: big.append(comp)
            big.sort(key=len, reverse=True)
            print(f"[{tag}] {hall}: unreachable standable floor cells {len(cells)}, clusters >= 6 cells: {len(big)}  " + "; ".join(f"{len(cp)}c x{min(q[0] for q in cp) + x0}..{max(q[0] for q in cp) + x0} z{min(q[2] for q in cp) + z0}..{max(q[2] for q in cp) + z0}" for cp in big[:6]))
    out = {}
    for hall, st in STARTS.items():
        so = flood(res["old"], st); sn = flood(res["new"], st); out[hall] = (so, sn)
        lv = lambda s: collections.Counter(p[1] - 58 for p in s)
        print(f"== {hall} start {st}: reachable cells old {len(so)} new {len(sn)}   per level old {dict(sorted(lv(so).items()))} new {dict(sorted(lv(sn).items()))}")
        lost = so - sn; gained = sn - so
        x0, z0 = res["old"]["x0"], res["old"]["z0"]
        print(f"   reachable in the old build only: {len(lost)} cells, in the new build only: {len(gained)}")
        # cluster the lost cells (4-neighbourhood on x,z per level) and print the biggest
        rem = set(lost); clusters = []
        while rem:
            p = rem.pop(); comp = [p]; qq = [p]
            while qq:
                a = qq.pop()
                for d in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0)):
                    b = (a[0] + d[0], a[1] + d[1], a[2] + d[2])
                    if b in rem: rem.remove(b); comp.append(b); qq.append(b)
            clusters.append(comp)
        clusters.sort(key=len, reverse=True)
        for comp in clusters[:6]:
            xs = [c[0] + x0 for c in comp]; ys = [c[1] - 58 for c in comp]; zs = [c[2] + z0 for c in comp]
            print(f"   lost cluster {len(comp):4d} cells  x {min(xs)}..{max(xs)}  y {min(ys)}..{max(ys)}  z {min(zs)}..{max(zs)}")
    return 0
if __name__ == "__main__": sys.exit(main())
