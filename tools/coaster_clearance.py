#!/usr/bin/env python3
"""Clearance checker for the Leviathan coaster (Pier 63).  Rebuilds the generated pier scene (boardwalk_build.build, nothing is written to the world) and, for every STEP blocks of path
and for each of the NCARS cars of the train, builds the ORIENTED car (the real cubes of geometry.cw_coaster_car from cw_trains_RP/models/entity/cw_coaster_car.geo.json, posed exactly like
scripts/coaster.js pose(): position, yaw, pitch, roll) and counts every non-air block whose cell box intersects a car cube (separating-axis test, oriented box vs. block AABB; slabs are half cells).
A second test uses a rider envelope (head/torso of the two seated players).  Offenders are classified by the generator function that placed the block (track / support / station / ride / booth / deck rail / lamp ...).
usage: coaster_clearance.py [--old] [--step 0.25] [--margin 0.03] [--nopitch] [--noroll] [--first 12] [--json out.json]
  --old     check the ORIGINAL (pre-redesign) build kept in tools/coaster_orig (for the before/after numbers)
  --nopitch the renderer ignores entity pitch (the old pack): the car stays level, only yaw is applied
Exit code 0 only if there are 0 conflicts."""
import sys, os, math, json, re, argparse, importlib, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ORIG = os.path.join(HERE, "coaster_orig")

# ------------------------------------------------------------------------------------------------ scene build with role tagging
def build_scene(old=False, out="/var/tmp/coaster/_chk_out"):
    for p in (HERE, os.path.join(HERE, "pylibs")): sys.path.insert(0, p)
    import scene as S                                                       # (scene.py puts tools/ at sys.path[0] on first import, so the ORIG override must come after it)
    while ORIG in sys.path: sys.path.remove(ORIG)
    if old: sys.path.insert(0, ORIG)
    ROLE = {}
    orig_set, orig_fill = S.Scene.set, S.Scene.fill
    def role_of():
        f = sys._getframe(2)
        while f is not None:
            if f.f_globals.get("__name__") == "boardwalk_build": return f.f_code.co_name
            f = f.f_back
        return "other"
    def tset(self, x, y, z, b):
        if b not in ("air", "void"): ROLE[(x, y, z)] = role_of()
        orig_set(self, x, y, z, b)
    def tfill(self, x1, y1, z1, x2, y2, z2, b):
        if b not in ("air", "void"):
            r = role_of()
            for x in range(min(x1, x2), max(x1, x2) + 1):
                for y in range(min(y1, y2), max(y1, y2) + 1):
                    for z in range(min(z1, z2), max(z1, z2) + 1): ROLE[(x, y, z)] = r
        orig_fill(self, x1, y1, z1, x2, y2, z2, b)
    S.Scene.set, S.Scene.fill = tset, tfill
    for m in ("boardwalk_build", "coaster_path", "bldg"):
        sys.modules.pop(m, None)
    BB = importlib.import_module("boardwalk_build")
    os.makedirs(out, exist_ok=True)
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): sc = BB.build(out)
    S.Scene.set, S.Scene.fill = orig_set, orig_fill
    data = json.loads(open(os.path.join(out, "coaster_data.js")).read().split("=", 1)[1].rstrip().rstrip(";"))
    return sc, ROLE, data, BB

def occupancy(sc):
    """-> kind[x,y,z] int8 (0 none, 1 full cell, 2 bottom half, 3 top half), name table, origin"""
    nx, ny, nz = sc.x2 - sc.x1 + 1, sc.H, sc.z2 - sc.z1 + 1
    kind = np.zeros((nx, ny, nz), np.int8); nid = np.zeros((nx, ny, nz), np.int16); names = [""]
    for (i, j), s in sc.t.items():
        pal = []
        for (n, st) in s.palette:
            n = n.replace("minecraft:", "")
            if n in ("air", "water", "flowing_water"): k = 0
            elif n.endswith("_slab") and "double" not in n: k = 3 if st.get("minecraft:vertical_half", "bottom") == "top" else 2
            else: k = 1
            if n not in names: names.append(n)
            pal.append((k, names.index(n)))
        arr = np.array(s.cells, np.int64).reshape(s.sx, s.sy, s.sz)
        kk = np.zeros(arr.shape, np.int8); nn = np.zeros(arr.shape, np.int16)
        for pi, (k, ni) in enumerate(pal):
            m = arr == pi
            kk[m] = k; nn[m] = ni
        ox, oz = i * sc.P, j * sc.P
        x0, z0 = ox, oz
        xs, zs = min(s.sx, nx - x0), min(s.sz, nz - z0)
        sub = kk[:xs, :, :zs]; subn = nn[:xs, :, :zs]
        # later pieces never overlap (60-col pieces), but write only non-air so neighbours are kept
        view = kind[x0:x0 + xs, :, z0:z0 + zs]; vn = nid[x0:x0 + xs, :, z0:z0 + zs]
        m = sub > 0
        view[m] = sub[m]; vn[m] = subn[m]
    return kind, nid, names, (sc.x1, sc.y0, sc.z1)

# ------------------------------------------------------------------------------------------------ car geometry (real cubes)
def car_cubes():
    g = json.load(open(os.path.join(HERE, "cw_trains_RP/models/entity/cw_coaster_car.geo.json")))["minecraft:geometry"][0]
    out = []
    for b in g["bones"]:
        for c in b.get("cubes", []):
            o, s = c["origin"], c["size"]
            out.append(((o[0] / 16, o[1] / 16, o[2] / 16), (s[0] / 16, s[1] / 16, s[2] / 16)))
    return out

# ------------------------------------------------------------------------------------------------ pose (same maths as scripts/coaster.js)
class OldTrack:
    """pose of the ORIGINAL build (pre-redesign): path data every 0.5, entity y = p.y - 0.05, chord +-1.2, pitch applied (or not: --nopitch), no roll"""
    def __init__(self, data):
        self.pts = np.array(data["pts"], float); self.N = len(self.pts); self.step = 0.5; self.L = self.N * self.step
    def pt(self, s):
        s = s % self.L; f = s / self.step; i = int(math.floor(f)) % self.N; j = (i + 1) % self.N; u = f - math.floor(f)
        return self.pts[i] + (self.pts[j] - self.pts[i]) * u
    def basis(self, s, nopitch=False, noroll=False):
        p = self.pt(s); a = self.pt(s - 1.2); b = self.pt(s + 1.2); dx, dy, dz = b - a; h = math.hypot(dx, dz) or 1.0
        yaw = math.atan2(-dx, dz); pr = 0.0 if nopitch else math.radians(max(-75.0, min(75.0, math.degrees(math.atan2(-dy, h)))))
        hx, hz = -math.sin(yaw), math.cos(yaw)
        F = (hx * math.cos(pr), -math.sin(pr), hz * math.cos(pr)); U = (hx * math.sin(pr), math.cos(pr), hz * math.sin(pr))
        R = (F[1] * U[2] - F[2] * U[1], F[2] * U[0] - F[0] * U[2], F[0] * U[1] - F[1] * U[0])
        return (p[0], p[1] - 0.05, p[2]), R, U, F

def make_track(data, mode):
    if mode == "old": return OldTrack(data)
    import coaster_path as CP
    return CP.Track(data)

# ------------------------------------------------------------------------------------------------ OBB vs cell AABBs (separating axis, vectorised over cells)
def obb_vs_cells(c, axes, he, ca, ea, eps=1e-7):
    """c: obb centre (3,), axes: (3,3) rows = obb axes in world, he: (3,) half sizes, ca: (n,3) AABB centres, ea: (n,3) AABB half sizes -> bool (n,) True if overlapping"""
    n = len(ca); t = c[None, :] - ca                                   # (n,3) world
    R = axes.T                                                         # R[i][j] = obb axis j, world component i
    AR = np.abs(R) + eps
    sep = np.zeros(n, bool)
    # A axes (world)
    for i in range(3):
        sep |= np.abs(t[:, i]) > ea[:, i] + (he * AR[i, :]).sum()
    # B axes
    for j in range(3):
        tj = t @ axes[j]
        sep |= np.abs(tj) > (ea * AR[:, j][None, :]).sum(1) + he[j]
    # cross axes A_i x B_j
    for i in range(3):
        i1, i2 = (i + 1) % 3, (i + 2) % 3
        for j in range(3):
            j1, j2 = (j + 1) % 3, (j + 2) % 3
            ra = ea[:, i1] * AR[i2, j] + ea[:, i2] * AR[i1, j]
            rb = he[j1] * AR[i, j2] + he[j2] * AR[i, j1]
            tt = np.abs(t[:, i2] * R[i1, j] - t[:, i1] * R[i2, j])
            sep |= tt > ra + rb
    return ~sep

def check(sc, ROLE, data, mode, step=0.25, margin=0.04, nopitch=False, noroll=False, first=12, ncars=5, spacing=None, rider=True, verbose=True):
    kind, nid, names, org = occupancy(sc)
    tr = make_track(data, mode); cubes = car_cubes()
    spacing = spacing if spacing is not None else (3.4 if mode == "old" else data.get("spacing", 3.95))
    ox, oy, oz = org; nx, ny, nz = kind.shape
    conflicts = {}                                           # cell -> (count, first info)
    npose = 0; t0 = time.time(); bad_s = set()
    s = 0.0
    while s < tr.L:
        for k in range(ncars):
            pos, Rt, U, F = tr.basis(s - k * spacing, nopitch, noroll); npose += 1
            pos = np.array(pos); Rt = np.array(Rt); U = np.array(U); F = np.array(F); pitchd = math.degrees(math.asin(max(-1, min(1, -F[1]))))
            axes_car = np.array([Rt, U, -F])                       # model x=right, y=up, z=back
            boxes = []
            for (o, sz) in cubes:
                ctr_l = np.array([o[0] + sz[0] / 2, o[1] + sz[1] / 2, o[2] + sz[2] / 2])
                cw = pos + ctr_l[0] * Rt + ctr_l[1] * U + ctr_l[2] * (-F)
                boxes.append((cw, axes_car, np.array(sz) / 2 + margin, "cube"))
            if rider:
                for sx_ in (-0.45, 0.45):
                    base = pos + sx_ * Rt + 0.1 * (-F)
                    boxes.append((base + np.array([0, 1.35, 0]), np.eye(3), np.array([0.34, 0.85, 0.34]) + margin, "rider"))   # y from base+0.5 to base+2.2
            # candidate cells: union AABB of all boxes
            lo = np.min([b[0] - np.abs(b[1]).T @ b[2] for b in boxes], axis=0); hi = np.max([b[0] + np.abs(b[1]).T @ b[2] for b in boxes], axis=0)
            x0, y0, z0 = int(math.floor(lo[0])) - ox, int(math.floor(lo[1])) - oy, int(math.floor(lo[2])) - oz
            x1, y1, z1 = int(math.floor(hi[0])) - ox, int(math.floor(hi[1])) - oy, int(math.floor(hi[2])) - oz
            x0, y0, z0 = max(x0, 0), max(y0, 0), max(z0, 0); x1, y1, z1 = min(x1, nx - 1), min(y1, ny - 1), min(z1, nz - 1)
            if x0 > x1 or y0 > y1 or z0 > z1: continue
            sub = kind[x0:x1 + 1, y0:y1 + 1, z0:z1 + 1]
            idx = np.argwhere(sub > 0)
            if not len(idx): continue
            kk = sub[idx[:, 0], idx[:, 1], idx[:, 2]]
            cx = idx[:, 0] + x0 + ox + 0.5; cz = idx[:, 2] + z0 + oz + 0.5; cyb = idx[:, 1] + y0 + oy
            ylo = np.where(kk == 3, cyb + 0.5, cyb); yhi = np.where(kk == 2, cyb + 0.5, cyb + 1.0)
            ca = np.stack([cx, (ylo + yhi) / 2, cz], 1); ea = np.stack([np.full(len(cx), 0.5), (yhi - ylo) / 2, np.full(len(cx), 0.5)], 1)
            for (c, ax, he, what) in boxes:
                hit = obb_vs_cells(c, ax, he, ca, ea)
                for h in np.nonzero(hit)[0]:
                    cell = (int(cx[h] - 0.5), int(cyb[h]), int(cz[h] - 0.5))
                    key = (cell, what)
                    if key not in conflicts: conflicts[key] = [0, (round(s, 2), k, tuple(float(v) for v in np.round(pos, 2)), round(pitchd, 1))]
                    conflicts[key][0] += 1; bad_s.add(round(s, 2))
        s += step
    res = {"path_samples_with_conflict": len(bad_s), "path_samples": int(tr.L / step), "poses": npose, "seconds": round(time.time() - t0, 1), "step": step, "margin": margin, "conflict_blocks": len({c for (c, w) in conflicts}),
           "cells": [], "by_role": {}, "by_what": {}}
    for (cell, what), (cnt, info) in sorted(conflicts.items(), key=lambda kv: kv[1][1][0]):
        x, y, z = cell; nm = names[nid[x - ox, y - oy, z - oz]]; role = ROLE.get(cell, "?")
        res["cells"].append({"cell": cell, "block": nm, "role": role, "what": what, "hits": cnt, "first_s": info[0], "car": info[1], "car_pos": info[2], "pitch": info[3]})
        res["by_role"][role] = res["by_role"].get(role, 0) + 1; res.setdefault("by_block", {})[nm] = res.setdefault("by_block", {}).get(nm, 0) + 1; res["by_what"][what] = res["by_what"].get(what, 0) + 1
    if verbose:
        print(f"poses {npose} (step {step} blocks, {ncars} cars, spacing {spacing}) in {res['seconds']} s | margin {margin} | pitch {'ignored (level car)' if nopitch else 'applied'} roll {'off' if (noroll or mode == 'old') else 'on'}")
        print(f"path samples with a conflict: {res['path_samples_with_conflict']} of {res['path_samples']}")
        print(f"by block type {res.get('by_block', {})}")
        print(f"CONFLICTS: {res['conflict_blocks']} distinct blocks  ({len(res['cells'])} block/part pairs) | by role {res['by_role']} | by part {res['by_what']}")
        for c in res["cells"][:first]:
            print("  %-22s %-18s role %-18s %-5s first at s=%.2f car %d pos %s pitch %.1f hits %d" % (c["cell"], c["block"], c["role"], c["what"], c["first_s"], c["car"], c["car_pos"], c["pitch"], c["hits"]))
    return res

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", action="store_true"); ap.add_argument("--step", type=float, default=0.25); ap.add_argument("--margin", type=float, default=0.03)
    ap.add_argument("--nopitch", action="store_true"); ap.add_argument("--noroll", action="store_true"); ap.add_argument("--first", type=int, default=12)
    ap.add_argument("--json", default=None); ap.add_argument("--norider", action="store_true")
    a = ap.parse_args()
    sc, ROLE, data, BB = build_scene(old=a.old)
    res = check(sc, ROLE, data, "old" if a.old else "new", a.step, a.margin, a.nopitch, a.noroll, a.first, rider=not a.norider)
    if a.json: json.dump(res, open(a.json, "w"), indent=1, default=str)
    sys.exit(0 if res["conflict_blocks"] == 0 else 1)

if __name__ == "__main__":
    main()
