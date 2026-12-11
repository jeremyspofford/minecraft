#!/usr/bin/env python3
"""LAB test 1: easy run in lane A: start button, ice slide along the centre line, skip to the TNT room, one deliberate bomb, then the safe path, finish."""
import math, sys, time, re
from simlib import *
N = "Kid"; FFd = layout(); A = FFd["lanes"]["A"]
cmd(f"scriptevent fft:bye {N}", 0.5); mark(); print(spawn(N, -236.5, 64, 298.5)[-1][:60]); press(N, -241, 65, 303); time.sleep(0.5)
w = where(N); print("after start:", w["gm"], logs("FF\\] start"))
for (x, z) in [(-237.5, 301.5), (-237.5, 305.0), (-236.5, 308.0)]: goto(N, x, z)
def c(v): return 4.5 + 2.0 * math.sin(2 * math.pi * (v - 2) / 15.0)
for v in range(4, 33, 3): goto(N, -241 + c(v + 0.5), 307 + v + 0.5, tol=1.0)
goto(N, -236.0, 341.5); w = goto(N, -236.0, 343.5, timeout=6)
time.sleep(1.0); w = where(N); print("after slide:", w); print("\n".join(logs("FF\\] (go|arrive|fail|finish|end)")))
# TNT room: read the pattern
pat = [l for l in cmd("scriptevent ff:hop A", 0.6) if "rows(" in l][-1]; rows = re.search(r"far\) ((?:[Sx]{5} ?){8})", pat).group(1).split(); print("pattern", rows)
tiles = A["rooms"]["hop"]["tiles"]
def mid(r, k): t = tiles[r][k]; return ((t[0] + t[2] + 1) / 2, (t[1] + t[3] + 1) / 2)
goto(N, -179.0, 351.0)
cmd("scriptevent ff:status", 0.3)
bomb = rows[0].index("x"); mark(); x, z = mid(0, bomb); goto(N, x, z, timeout=5, tol=0.5); time.sleep(1.6); print("bomb:", logs("FF\\] fail"), where(N))
mark(); cur = None
for r in range(8):
    ks = [k for k in range(5) if rows[r][k] == "S"]; k = min(ks, key=lambda k: abs(k - (cur if cur is not None else 2))); cur = k
    x, z = mid(r, k); w = goto(N, x, z, tol=0.3, timeout=8)
goto(N, -179.0, 332.5); goto(N, -179.0, 329.5, timeout=6); time.sleep(4)
print("\n".join(logs("FF\\] (arrive|fail|finish|end)"))); print("end:", where(N)); print(cmd("scriptevent ff:status", 0.6)[-1])
