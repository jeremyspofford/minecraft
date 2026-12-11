#!/usr/bin/env python3
"""Analyse a surface survey (hmap_lab.sh output): picture + comparison with the intended terrain.
usage: hmap_analyze.py <hmap.txt> <out.png>      (PYTHONPATH=<pylibs>)"""
import re, sys
import numpy as np
from PIL import Image

rows = {}; step = None
for line in open(sys.argv[1], errors="replace"):
    m = re.search(r"z=(-?\d+) x1=(-?\d+) step=(\d+) ([-0-9,]+)\|(\S+)", line)
    if not m: continue
    z, x1, st = int(m.group(1)), int(m.group(2)), int(m.group(3)); step = st
    ys = [int(v) for v in m.group(4).split(",")]; cs = m.group(5)
    for k, (y, c) in enumerate(zip(ys, cs)): rows[(x1 + k * st, z)] = (y, c)
xs = sorted({k[0] for k in rows}); zs = sorted({k[1] for k in rows})
X0, X1, Z0, Z1 = xs[0], xs[-1], zs[0], zs[-1]
NX, NZ = (X1 - X0) // step + 1, (Z1 - Z0) // step + 1
Y = np.full((NX, NZ), -999); C = np.full((NX, NZ), "?", dtype="<U1")
for (x, z), (y, c) in rows.items(): Y[(x - X0) // step, (z - Z0) // step] = y; C[(x - X0) // step, (z - Z0) // step] = c
print(f"samples {len(rows)} | grid {NX}x{NZ} step {step} | unloaded/unknown: {(Y == -999).sum()}")
v = Y[Y > -999]; print("surface y: min", v.min(), "max", v.max(), "| share at exactly y63/64:", round(float(((v == 63) | (v == 64)).mean()), 3))
# intended terrain
raw = np.frombuffer(open("terrain_e.bin", "rb").read(), dtype=np.int8).reshape(560, 448).astype(int)
def inside(x, z): return -288 <= x < 272 and -224 <= z < 224
mis = 0; tot = 0; big = []
for ix in range(NX):
    for iz in range(NZ):
        x, z = X0 + ix * step, Z0 + iz * step
        if Y[ix, iz] == -999 or not inside(x, z): continue
        exp = 63 + raw[x + 288, z + 224]; got = Y[ix, iz]; tot += 1
        if abs(exp - got) > 1:
            mis += 1
            if len(big) < 4000: big.append((x, z, exp, got))
print(f"inside the build area: {tot} samples, {mis} differ from the intended heightfield by >1 ({100*mis/max(tot,1):.1f}%)")
# what is outside?
out = [(Y[ix, iz], C[ix, iz]) for ix in range(NX) for iz in range(NZ) if not inside(X0 + ix * step, Z0 + iz * step) and Y[ix, iz] > -999]
if out:
    oy = np.array([a for a, b in out]); print(f"OUTSIDE the build area: {len(out)} samples, y min {oy.min()} max {oy.max()} mean {oy.mean():.1f}; share y63..64: {((oy>=63)&(oy<=64)).mean():.2f}")
    from collections import Counter
    print("  surface classes outside:", dict(Counter(b for a, b in out).most_common(8)))
# cliffs: neighbour steps in the survey grid
dx = np.abs(np.diff(Y, axis=0)); dz = np.abs(np.diff(Y, axis=1))
ok = (Y[:-1] > -999) & (Y[1:] > -999); big_x = int(((dx >= 8) & ok).sum())
ok2 = (Y[:, :-1] > -999) & (Y[:, 1:] > -999); big_z = int(((dz >= 8) & ok2).sum())
print(f"neighbouring samples (step {step}) that differ by >=8 blocks: x-dir {big_x}, z-dir {big_z}")
# the strongest cliffs outside/at the border
cl = []
for ix in range(NX - 1):
    for iz in range(NZ):
        if ok[ix, iz] and dx[ix, iz] >= 8: cl.append((int(dx[ix, iz]), X0 + ix * step, Z0 + iz * step, "x"))
for ix in range(NX):
    for iz in range(NZ - 1):
        if ok2[ix, iz] and dz[ix, iz] >= 8: cl.append((int(dz[ix, iz]), X0 + ix * step, Z0 + iz * step, "z"))
cl.sort(reverse=True); print("largest cliffs (height, x, z, axis):", cl[:12])
# picture: hillshaded height + class colours + build-area outline
Yf = np.where(Y > -999, Y, 63).astype(float)
gx, gz = np.gradient(Yf); shade = np.clip(0.75 + (-gx * 0.6 - gz * 0.6) / 12.0, 0.35, 1.25)
img = np.zeros((NZ, NX, 3), np.uint8)
col = {"g": (110, 170, 90), "d": (140, 105, 70), "s": (140, 140, 145), "n": (225, 210, 150), "v": (130, 130, 130), "w": (50, 100, 200), "i": (240, 240, 250), "c": (160, 150, 170), "o": (200, 100, 200), "?": (0, 0, 0)}
for ix in range(NX):
    for iz in range(NZ):
        c = np.array(col[C[ix, iz]], float) * shade[ix, iz] * (0.8 + 0.2 * min(1, max(0, (Yf[ix, iz] - 40) / 80)))
        img[iz, ix] = np.clip(c, 0, 255)
im = Image.fromarray(img).resize((NX * 4, NZ * 4), Image.NEAREST)
from PIL import ImageDraw
d = ImageDraw.Draw(im)
T = lambda x, z: ((x - X0) / step * 4, (z - Z0) / step * 4)
d.rectangle([T(-288, -224), T(272, 224)], outline=(255, 255, 0), width=2)
im.save(sys.argv[2]); print("picture", im.size, "->", sys.argv[2])
