#!/usr/bin/env python3
"""Open the tunnel lining inside the Deepholm cavern: in the cavern footprint every tunnel cell (types 9,10,28-33,34-39) is removed except the rails themselves, which become plain bed (type 8).
Rewrites roads3.bin in place (original saved by the caller as roads3_pre_deepholm.bin).   usage: deepholm_prep.py"""
import struct, os
HERE = os.path.dirname(os.path.abspath(__file__))
CAV = dict(cx=150.0, cz=40.0, rx=31.0, rz=38.0)                           # slightly larger than the carved superellipse (30 x 36) so no lining stub is left inside
def inside(x, z, m=0.0): return (abs(x - CAV["cx"]) / (CAV["rx"] + m)) ** 4 + (abs(z - CAV["cz"]) / (CAV["rz"] + m)) ** 4 <= 1.0
if __name__ == "__main__":
    d = open(HERE + "/roads3.bin", "rb").read(); out = []; removed = fixed = 0
    for i in range(0, len(d), 7):
        x, z, y, t, f = struct.unpack("<hhBBB", d[i:i + 7])
        if inside(x, z, 1.5) and (t in (9, 10) or 28 <= t <= 39):
            if f & 0x3f: t = 8; f &= 0x3f; fixed += 1
            else: removed += 1; continue
        out.append(struct.pack("<hhBBB", x, z, y, t, f))
    open(HERE + "/roads3.bin", "wb").write(b"".join(out)); print("deepholm_prep: removed", removed, "lining cells, converted", fixed, "rail cells to open bed;", len(out), "columns")
