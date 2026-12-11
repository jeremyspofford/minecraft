#!/usr/bin/env python3
"""Island terrain on top of the natural sea floor.  Island(bbox, centre, radii, seed) computes a coast mask, distance-to-coast, a height field (beach ramp + dunes / hills, flat pads for buildings)
and writes it into a Scene column by column: solid fill from the surveyed sea floor (-2) up to the surface (so nothing floats, water is displaced), surface materials by callback.
Everything stays in world coordinates (land surface block y63 = 'G')."""
import math, sys, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import scene as S

def vnoise(nx, nz, wave, seed):
    rng = np.random.RandomState(seed)
    gx, gz = int(nx / wave) + 4, int(nz / wave) + 4; lat = rng.rand(gx, gz)
    fx = np.arange(nx)[:, None] / wave * np.ones((1, nz)); fz = np.arange(nz)[None, :] / wave * np.ones((nx, 1))
    ix, iz = fx.astype(int), fz.astype(int); tx, tz = fx - ix, fz - iz
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    a, b, c, d = lat[ix, iz], lat[ix + 1, iz], lat[ix, iz + 1], lat[ix + 1, iz + 1]
    return (a * (1 - tx) + b * tx) * (1 - tz) + (c * (1 - tx) + d * tx) * tz

def dist_to(mask_false):
    """chamfer distance (blocks) from every cell to the nearest True cell of mask_false (here: water cells)"""
    nx, nz = mask_false.shape; INF = 1e6; d = np.where(mask_false, 0.0, INF)
    for x in range(nx):
        for z in range(nz):
            v = d[x, z]
            if x > 0: v = min(v, d[x - 1, z] + 1)
            if z > 0: v = min(v, d[x, z - 1] + 1)
            if x > 0 and z > 0: v = min(v, d[x - 1, z - 1] + 1.414)
            if x > 0 and z < nz - 1: v = min(v, d[x - 1, z + 1] + 1.414)
            d[x, z] = v
    for x in range(nx - 1, -1, -1):
        for z in range(nz - 1, -1, -1):
            v = d[x, z]
            if x < nx - 1: v = min(v, d[x + 1, z] + 1)
            if z < nz - 1: v = min(v, d[x, z + 1] + 1)
            if x < nx - 1 and z < nz - 1: v = min(v, d[x + 1, z + 1] + 1.414)
            if x < nx - 1 and z > 0: v = min(v, d[x + 1, z - 1] + 1.414)
            d[x, z] = v
    return d

def smooth(a):
    return a * a * (3 - 2 * a)

class Island:
    def __init__(self, x1, z1, x2, z2, cx, cz, rx, rz, seed, wob=0.5, base=0.55, G=63, p=2.0):
        self.x1, self.z1, self.x2, self.z2, self.G = x1, z1, x2, z2, G
        self.nx, self.nz = x2 - x1 + 1, z2 - z1 + 1
        xs = (np.arange(self.nx) + x1)[:, None] * np.ones((1, self.nz)); zs = (np.arange(self.nz) + z1)[None, :] * np.ones((self.nx, 1))
        self.xs, self.zs = xs, zs
        r = (np.abs((xs - cx) / rx) ** p + np.abs((zs - cz) / rz) ** p) ** (1.0 / p)
        n = 0.6 * vnoise(self.nx, self.nz, 42, seed) + 0.3 * vnoise(self.nx, self.nz, 19, seed + 1) + 0.1 * vnoise(self.nx, self.nz, 8, seed + 2)
        self.land = r < base + wob * (n - 0.35)
        self.forced_land = np.zeros_like(self.land); self.forced_water = np.zeros_like(self.land)
        self.pads = []                                              # (x1, z1, x2, z2, y, blend)
        self.noise = n
        self.d = None; self.h = None
    def force_land(self, x1, z1, x2, z2): self.forced_land[x1 - self.x1:x2 - self.x1 + 1, z1 - self.z1:z2 - self.z1 + 1] = True
    def force_water(self, x1, z1, x2, z2): self.forced_water[x1 - self.x1:x2 - self.x1 + 1, z1 - self.z1:z2 - self.z1 + 1] = True
    def pad(self, x1, z1, x2, z2, y=None, blend=9): self.pads.append((x1, z1, x2, z2, self.G if y is None else y, blend))
    def finish(self, amp=8.0, dune_wave=30, hills=None):
        """land mask finalised, distance to coast, height field"""
        self.land = (self.land | self.forced_land) & ~self.forced_water
        self.d = dist_to(~self.land)                                # distance inland (0 on water)
        dune = 0.62 * vnoise(self.nx, self.nz, dune_wave, 101) + 0.28 * vnoise(self.nx, self.nz, dune_wave * 0.45, 102) + 0.10 * vnoise(self.nx, self.nz, 6, 103)
        dune = np.clip((dune - 0.35) * 2.2, 0, 1)
        inland = np.clip((self.d - 2) / 10.0, 0, 1)
        h = self.G + amp * dune * smooth(inland)
        if hills is not None: h = h + hills(self.xs, self.zs, self.d) * smooth(inland)
        # pads: flat to the pad height inside, blending out
        wpad = np.zeros_like(h); ypad = np.zeros_like(h)
        for (px1, pz1, px2, pz2, py, bl) in self.pads:
            dx = np.maximum(np.maximum(px1 - self.xs, self.xs - px2), 0); dz = np.maximum(np.maximum(pz1 - self.zs, self.zs - pz2), 0)
            dd = np.hypot(dx, dz); w = 1 - smooth(np.clip(dd / bl, 0, 1))
            upd = w > wpad; ypad = np.where(upd, py, ypad); wpad = np.where(upd, w, wpad)
        h = h * (1 - wpad) + ypad * wpad
        self.h = np.where(self.land, np.rint(h).astype(int), 0)
        # beach: wet sand at d = 1 (y62), dry from d >= 2; offshore ramp handled in write()
        self.h = np.where(self.land & (self.d < 2), self.G - 1, self.h)
        return self
    def surf_h(self, x, z): return int(self.h[x - self.x1, z - self.z1]) if self.land[x - self.x1, z - self.z1] else None
    def is_land(self, x, z):
        i, j = x - self.x1, z - self.z1
        return 0 <= i < self.nx and 0 <= j < self.nz and bool(self.land[i, j])
    def coast_d(self, x, z): return float(self.d[x - self.x1, z - self.z1])
    def write(self, sc, top="sand", under="sand", deep="sandstone", red=0.0, rng=None, reach=7, deep_boxes=()):
        """fill columns: land columns from floor-2 to the surface; an offshore apron (`reach` blocks) as an underwater slope"""
        import random
        rng = rng or random.Random(5)
        dout = dist_to(self.land)                                    # distance to land for water cells
        n_land = 0
        for ix in range(self.nx):
            for iz in range(self.nz):
                x, z = self.x1 + ix, self.z1 + iz
                fl = S.seafloor(x, z)
                if fl is None: fl = 48
                if self.land[ix, iz]:
                    h = int(self.h[ix, iz]); n_land += 1
                    y0 = min(fl, h) - 5                                   # survey heights can be off by a few blocks: go deeper so nothing floats
                    if any(a <= x <= c and b <= z <= d for (a, b, c, d) in deep_boxes): y0 = min(y0, 44)       # under pyramids / temple: solid down to y44 (chambers go to y54)
                    if h - 3 >= y0: sc.fill(x, y0, z, x, h - 3, z, deep)
                    sc.fill(x, max(y0, h - 2), z, x, h - 1, z, under)
                    sc.set(x, h, z, "red_sand" if (red and rng.random() < red and h >= self.G) else top)
                else:
                    e = dout[ix, iz]
                    if 0 < e <= reach:
                        h = int(round(self.G - 2 - 1.1 * e))
                        if h >= fl - 3: sc.fill(x, fl - 4, z, x, h, z, deep)
        return n_land
    def preview(self, path, pts=()):
        from PIL import Image, ImageDraw
        im = np.zeros((self.nz, self.nx, 3), np.uint8)
        for ix in range(self.nx):
            for iz in range(self.nz):
                if self.land[ix, iz]:
                    v = int(self.h[ix, iz]) - self.G; im[iz, ix] = (min(255, 200 + v * 5), min(255, 180 + v * 4), 100)
                else:
                    fl = S.seafloor(self.x1 + ix, self.z1 + iz) or 48; im[iz, ix] = (60, 120, 200) if fl < 53 else (110, 190, 240)
        img = Image.fromarray(im).resize((self.nx * 4, self.nz * 4), Image.NEAREST); d = ImageDraw.Draw(img)
        for (x, z, label, col) in pts:
            px, pz = (x - self.x1) * 4, (z - self.z1) * 4; d.ellipse([px - 6, pz - 6, px + 6, pz + 6], outline=col); d.text((px + 8, pz - 6), label, fill=col)
        img.save(path)
