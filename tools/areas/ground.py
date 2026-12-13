"""Natural ground of a building site, from a step-1 survey (tools/hmap_live.sh): tree tops and spikes are filtered out."""
import os, re
import numpy as np
class Ground:
    def __init__(self, fn, spike=5):
        rows = {}
        for l in open(fn):
            m = re.search(r"z=(-?\d+) x1=(-?\d+) step=1 ([-0-9,]+)\|(\S+)", l)
            if m: rows.setdefault(int(m[1]), {})[int(m[2])] = (list(map(int, m[3].split(","))), m[4])
        zs = sorted(rows); x0 = min(min(r) for r in rows.values()); x1 = max(k + len(v[0]) - 1 for r in rows.values() for k, v in r.items())
        self.x0, self.x1, self.z0, self.z1 = x0, x1, zs[0], zs[-1]; H = np.full((x1 - x0 + 1, zs[-1] - zs[0] + 1), -999); C = np.full(H.shape, "?")
        for z, r in rows.items():
            for a, (v, c) in r.items(): H[a - x0:a - x0 + len(v), z - zs[0]] = v; C[a - x0:a - x0 + len(v), z - zs[0]] = list(c)
        self.raw, self.c = H, C; P = np.pad(H.astype(float), 4, mode="edge"); W = np.lib.stride_tricks.sliding_window_view(P, (9, 9)); med = np.median(W.reshape(*H.shape, 81), axis=2)
        self.h = np.where((np.abs(H - med) > spike) | (C == "o") | (C == "?"), np.round(med), H).astype(int)
        q = np.load(os.path.dirname(os.path.abspath(__file__)) + "/data/liquid.npz"); s = tuple(q["shape"]); self.liq = np.unpackbits(q["wet"])[:s[0] * s[1]].reshape(s).astype(bool)      # natural water and lava, with a rim of 2 blocks
    def wet(self, x, z): return bool(self.liq[(z + 896) // 2, (x + 896) // 2])
    def ins(self, x, z): return self.x0 <= x <= self.x1 and self.z0 <= z <= self.z1
    def nat(self, x, z): x = min(max(x, self.x0), self.x1); z = min(max(z, self.z0), self.z1); return int(self.h[x - self.x0, z - self.z0])
    def rawtop(self, x, z): return int(max(self.raw[min(max(x, self.x0), self.x1) - self.x0, min(max(z, self.z0), self.z1) - self.z0], self.nat(x, z)))
    def water(self, x, z): return self.ins(x, z) and self.c[x - self.x0, z - self.z0] == "w"
