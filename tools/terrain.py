#!/usr/bin/env python3
"""World heightfield.  e(x,z) = surface height relative to the old flat ground (y=63), int8, over x -288..271, z -224..223.
 usage: terrain.py build            -> terrain_e.bin (int8, row-major x then z) + preview PNG + stats
Needs numpy + PIL:  PYTHONPATH=<pylibs>.   Design (all verified on the preview before anything is built):
  rolling countryside (+-6) | East Ridge (jagged, snow) | West Range (rolling, green) | North Hills | South Bay (sea, floor y26)
  River Aln | four lakes | settlement pads (flat, smooth blend to the countryside) | Atlantis causeway strip protecting the subway tunnel."""
import math, sys
import numpy as np
sys.path.insert(0, ".")
import world_plan as W

X0, X1, Z0, Z1 = W.X0, W.X1, W.Z0, W.Z1
NX, NZ = X1 - X0 + 1, Z1 - Z0 + 1
xs = (np.arange(NX) + X0)[:, None] * np.ones((1, NZ))
zs = (np.arange(NZ) + Z0)[None, :] * np.ones((NX, 1))

def vnoise(wave, seed):
    """smooth value noise in [0,1], feature size ~wave blocks"""
    rng = np.random.RandomState(seed)
    gx, gz = int(NX / wave) + 4, int(NZ / wave) + 4
    lat = rng.rand(gx, gz)
    fx, fz = (xs - X0) / wave, (zs - Z0) / wave
    ix, iz = fx.astype(int), fz.astype(int); tx, tz = fx - ix, fz - iz
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    a, b = lat[ix, iz], lat[ix + 1, iz]; c, d = lat[ix, iz + 1], lat[ix + 1, iz + 1]
    return (a * (1 - tx) + b * tx) * (1 - tz) + (c * (1 - tx) + d * tx) * tz

def seg_dist(pts):
    best = np.full((NX, NZ), 1e9)
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        dx, dz = bx - ax, bz - az
        t = np.clip(((xs - ax) * dx + (zs - az) * dz) / (dx * dx + dz * dz), 0, 1)
        best = np.minimum(best, np.hypot(xs - (ax + t * dx), zs - (az + t * dz)))
    return best

def smoothstep(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

# ------------------------------------------------------------------ land
roll = np.clip((vnoise(95, 1) - .5) * 11 + (vnoise(38, 2) - .5) * 5 + (vnoise(15, 3) - .5) * 1.8 + 2.5, 0, None)   # rolling countryside: gentle hills 0..+9, never below the old ground (no accidental swamps)
mount = np.zeros((NX, NZ))
for name, pts, w, peak in W.RANGES:
    d = seg_dist(pts)
    k = np.exp(-(d / w) ** 2 * 1.6)
    if name == "East Ridge":                                    # jagged: ridged noise, taller
        r1 = 1 - np.abs(2 * vnoise(46, 11) - 1); r2 = 1 - np.abs(2 * vnoise(21, 12) - 1); r3 = 1 - np.abs(2 * vnoise(9, 13) - 1)
        shape = 0.35 + 0.65 * (0.6 * r1 + 0.3 * r2 + 0.1 * r3)
        m = peak * k * shape * 1.25
    elif name == "West Range":                                  # rolling, lower, green
        m = 66 * k * (0.78 + 0.22 * vnoise(34, 21)) * (0.9 + 0.1 * vnoise(12, 22))
    else:
        m = peak * k * (0.7 + 0.3 * vnoise(30, 23))
    mount = np.maximum(mount, m)
e_land = roll * np.clip(1 - mount / 14.0, 0.3, 1) + mount

# ------------------------------------------------------------------ settlement pads: flat core, smooth blend
pad = np.ones((NX, NZ))                                          # 1 = natural, 0 = flat
for name, x, z, kind, r in W.SETTLEMENTS:
    if kind in ("underground", "undersea"): continue
    d = np.hypot(xs - x, zs - z); core = r * 0.78
    pad = np.minimum(pad, smoothstep(core, core + 26 + r * 0.25, d))
for (x, z, core) in ((116, -160, 12),):                           # Sky Lift base
    pad = np.minimum(pad, smoothstep(core, core + 12, np.hypot(xs - x, zs - z)))
for (x, z) in ((84, -204), (160, -190), (236, -204), (84, -140), (160, -148), (244, -140)):   # Sky City pillars stand on the ground
    pad = np.minimum(pad, smoothstep(9, 22, np.hypot(xs - x, zs - z)))
e = e_land * pad

# ------------------------------------------------------------------ water: sea, river, lakes
wet = np.zeros((NX, NZ))
s = W.SEA
wob = 1 + 0.10 * np.sin(xs * 0.045) + 0.07 * np.sin(zs * 0.06 + 1.3)
dd = np.hypot((xs - s["cx"]) / (s["rx"] * wob), (zs - s["cz"]) / (s["rz"] * wob))
sea = np.where(dd < 1, (63 - s["floor_y"]) * np.minimum(1.0, (1 - dd) * 2.4), 0) + (vnoise(24, 31) - .5) * 3 * (dd < 1)
wet = np.minimum(wet, -sea)
RIVER = [(-110, -224), (-92, -160), (-82, -110), (-100, -60), (-110, -10), (-120, 40), (-124, 100), (-124, 128)]
_xs = xs.copy(); xs = xs + 11 * np.sin(zs * 0.052) + 6 * np.sin(zs * 0.131 + 2)      # meander: bend the coordinates the river is measured in
dr = seg_dist(RIVER) + (vnoise(30, 41) - .5) * 3
xs = _xs
wet = np.minimum(wet, -4.0 * smoothstep(7.5, 3.0, dr))
for (x, z, r, depth) in ((-196, -140, 15, 5), (45, -64, 8, 3), (180, -108, 19, 5), (230, 132, 13, 4)):      # lakes / ponds
    dl = np.hypot(xs - x, zs - z) + (vnoise(14, 51) - .5) * 5
    wet = np.minimum(wet, -depth * smoothstep(r, r * 0.45, dl))
e = np.where(wet < -0.5, wet, e)                                  # where water exists it carves down (hills do not float over it)
# Atlantis causeway: a land strip along x=-8 so the existing subway tunnel is never cut
strip = (np.abs(xs + 8) <= 8) & (zs >= 92) & (zs <= 172)
edge = smoothstep(8, 4, np.abs(xs + 8))
e = np.where(strip, np.maximum(e, 1 + 0 * edge), e)

E = np.clip(np.round(e), -60, 120).astype(np.int8)

if __name__ == "__main__" and sys.argv[1] == "build":
    E.tofile("terrain_e.bin")
    print("range", int(E.min()), int(E.max()), "| columns above ground:", int((E > 0).sum()), "below:", int((E < 0).sum()), "flat:", int((E == 0).sum()))
    from PIL import Image
    gx, gz = np.gradient(E.astype(float)); shade = np.clip(0.55 + (-gx * .5 - gz * .5) * .06, 0.2, 1)
    img = np.zeros((NZ, NX, 3), np.uint8)
    for ix in range(NX):
        col = E[ix].astype(float)
        for iz in range(NZ):
            v = col[iz]
            if v < 0:   c = (int(20 + 30 * max(0, 1 + v / 40)), int(60 + 90 * max(0, 1 + v / 40)), int(140 + 90 * max(0, 1 + v / 40)))
            elif v > 78: c = (245, 245, 250)
            elif v > 40: c = (130, 125, 120)
            elif v > 6:  c = (96, 134, 80)
            else:        c = (122, 176, 98)
            sh = shade[ix, iz]
            img[iz, ix] = tuple(min(255, int(ch * sh * 1.25)) for ch in c) if v >= 0 else c
    im = Image.fromarray(img).resize((NX * 2, NZ * 2), Image.NEAREST)
    from PIL import ImageDraw
    d = ImageDraw.Draw(im)
    for name, x, z, kind, r in W.SETTLEMENTS:
        cx, cz = (x - X0) * 2, (z - Z0) * 2
        d.ellipse([cx - r * 2, cz - r * 2, cx + r * 2, cz + r * 2], outline=(255, 60, 60) if kind in ("city", "town") else (255, 230, 80), width=1)
        d.text((cx + 5, cz - 12), name, fill=(0, 0, 0))
    im.save("terrain_preview.png"); print("preview written")
