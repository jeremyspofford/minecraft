#!/usr/bin/env python3
"""Forest layout -> trees.bin (6 bytes/tree: int16 x, int16 z, uint8 species, uint8 height) + preview.  usage: forest.py build
species: 0 oak, 1 birch, 2 spruce, 3 redwood (giant).   Needs numpy+PIL (PYTHONPATH=<pylibs>)."""
import math, sys, struct
import numpy as np
sys.path.insert(0, ".")
import world_plan as W
import terrain as T                      # reuses xs/zs/vnoise/seg_dist and the heightfield E (rebuilds it; deterministic)

E = T.E.astype(int); X0, Z0 = W.X0, W.Z0
NX, NZ = T.NX, T.NZ
rng = np.random.RandomState(7)

def shift_max(mask, r):
    out = mask.copy()
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            out |= np.roll(np.roll(mask, dx, 0), dz, 1)
    return out
water = shift_max(E <= -1, 4)
gx = np.abs(E - np.roll(E, 1, 0)); gz = np.abs(E - np.roll(E, 1, 1)); slope = np.maximum(gx, gz)

blocked = np.zeros((NX, NZ), bool)
for name, x, z, kind, r in W.SETTLEMENTS:
    if kind in ("underground", "undersea"): continue
    blocked |= np.hypot(T.xs - x, T.zs - z) < r * 0.95 + 5                    # keep the town sites clear (parks will be planted by the town builders)
for pts in [p for _, p in W.RAIL] + [p for _, p, c in W.ROADS]:                # keep planned road + rail corridors clear (width ~ +-9)
    blocked |= T.seg_dist(pts) < 9
blocked |= (np.abs(T.xs + 8) < 14) & (T.zs > 85) & (T.zs < 180)               # Atlantis causeway
blocked |= (T.xs > 40) & (T.xs < 270) & (T.zs < -110) & (T.zs > -220) & False  # (sky city footprint is fine: trees may grow under it)
blocked |= np.hypot(T.xs - 116, T.zs + 160) < 16                               # Sky Lift base

F = 0.7 * T.vnoise(70, 61) + 0.3 * T.vnoise(26, 62)
Fn = (F - F.mean()) / F.std()                       # standardised: clear woodlands vs open meadows
nsp = T.vnoise(40, 63); nbi = T.vnoise(33, 64)
eligible = (E >= 1) & (E <= 52) & (slope <= 3) & ~water & ~blocked

# redwood forest: a big ellipse west of the West Range
RW = dict(cx=-222, cz=-98, rx=64, rz=104)
dRW = np.hypot((T.xs - RW["cx"]) / RW["rx"], (T.zs - RW["cz"]) / RW["rz"]) + (T.vnoise(30, 65) - .5) * 0.25

trees = []
def add(x, z, sp, h): trees.append((int(x), int(z), sp, int(h)))
# 1) redwoods: spacing ~8 with jitter, denser toward the middle
for cx in range(X0, W.X1, 8):
    for cz in range(Z0, W.Z1, 8):
        x = cx + rng.randint(-2, 3); z = cz + rng.randint(-2, 3)
        if not (0 <= x - X0 < NX and 0 <= z - Z0 < NZ): continue
        i, j = x - X0, z - Z0
        if dRW[i, j] < 1 and eligible[i, j] and rng.rand() < min(0.97, 1.45 - dRW[i, j] * 0.6):
            add(x, z, 3, rng.randint(38, 72))
# 2) ordinary woods: jittered 5-block grid, probability from the forest noise; spruce on high/cold ground, birch in patches, oak otherwise
for cx in range(X0, W.X1, 3):
    for cz in range(Z0, W.Z1, 3):
        x = cx + rng.randint(-1, 2); z = cz + rng.randint(-1, 2)
        if not (0 <= x - X0 < NX and 0 <= z - Z0 < NZ): continue
        i, j = x - X0, z - Z0
        if not eligible[i, j] or dRW[i, j] < 1.0: continue
        p = np.clip(0.20 + 0.50 * Fn[i, j], 0, 0.85) + 0.01
        if rng.rand() >= p: continue
        e = E[i, j]
        if e > 26 or nsp[i, j] < 0.28: add(x, z, 2, rng.randint(7, 15))
        elif nbi[i, j] > 0.68: add(x, z, 1, rng.randint(6, 9))
        else: add(x, z, 0, rng.randint(4, 7))
# 3) a few spruces among the redwoods' edge and on mountain flanks are already covered; write the file
blob = b"".join(struct.pack("<hhBB", x, z, sp, h) for x, z, sp, h in trees)
open("trees.bin", "wb").write(blob)
cnt = [sum(1 for t in trees if t[2] == k) for k in range(4)]
print(f"trees: {len(trees)}  oak {cnt[0]}  birch {cnt[1]}  spruce {cnt[2]}  redwood {cnt[3]}  ({len(blob)} bytes)")
if len(sys.argv) > 1 and sys.argv[1] == "build":
    from PIL import Image
    img = np.zeros((NZ, NX, 3), np.uint8)
    for ix in range(NX):
        for iz in range(NZ):
            v = E[ix, iz]
            img[iz, ix] = (40, 90, 170) if v < 0 else ((235, 235, 240) if v > 78 else ((140, 135, 130) if v > 45 else (150, 195, 110)))
    col = {0: (30, 120, 30), 1: (200, 220, 120), 2: (10, 70, 50), 3: (150, 30, 30)}
    for x, z, sp, h in trees:
        r = 1 if sp != 3 else 3
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                i, j = x - X0 + dx, z - Z0 + dz
                if 0 <= i < NX and 0 <= j < NZ: img[j, i] = col[sp]
    Image.fromarray(img).resize((NX * 2, NZ * 2), Image.NEAREST).save("forest_preview.png"); print("preview written")
