#!/usr/bin/env python3
"""LAB test 5: one complete easy run in lane B, on foot through all nine rooms, from the start button to the victory terrace."""
import math, sys, time, re
from simlib import *
N = "Dad"; FFd = layout(); B = FFd["lanes"]["B"]; R = B["rooms"]
def dbg(room): return [l for l in cmd(f"scriptevent ff:{room} B", 0.5) if "[FF] " + room in l][-1]
for n in ("Kid", "Dad"): cmd(f"scriptevent ff:end {n}", 0.3); cmd(f"scriptevent fft:bye {n}", 0.4)
mark(); spawn(N, -225.5, 64, 298.5); press(N, -230, 65, 303); time.sleep(0.5); print("start:", where(N)["gm"], logs("FF\\] start"))
for (x, z) in [(-226.5, 301.5), (-226.5, 305.0), (-225.5, 308.0)]: goto(N, x, z, quiet=True)
def c(v): return 4.5 + 2.0 * math.sin(2 * math.pi * (v - 2) / 15.0)
for v in range(4, 33, 3): goto(N, -230 + c(v + 0.5), 307 + v + 0.5, tol=1.0, quiet=True)
goto(N, -225.0, 341.5, quiet=True); goto(N, -225.0, 344.0, quiet=True)
x = -225.0                                                                 # Icicle Alley
for z in range(346, 371):
    w = goto(N, x, z + 0.5, tol=0.6, timeout=2.5, quiet=True)
    if not w["ok"]:
        for x2 in (x - 2, x + 2, x - 4, x + 4):
            if -230 < x2 < -220 and goto(N, x2, w["z"], tol=0.6, timeout=2.5, quiet=True)["ok"] and goto(N, x2, z + 0.5, tol=0.6, timeout=2.5, quiet=True)["ok"]: x = x2; break
goto(N, -225.0, 370.5, quiet=True)
for z in (374.5, 378.5, 382.5, 386.5, 390.5, 392.5, 394.5): goto(N, -225.0, z, tol=0.7, timeout=4, quiet=True)      # Vanishing Floor
time.sleep(1.0); print("after the ice row:", where(N))
g = R["boat"]["legs"]; xs, xn, ze = g[0][0] + 2.5, g[2][0] + 2.5, g[1][1] + 2.5                                        # Ice Boat Run, on foot
for (x, z) in [(xs, 396.5), (xs, 399.5), (xs, ze), (xn, ze), (xn, 404.5), (-190.5, 400.5)]: goto(N, x, z, tol=0.6, timeout=25, quiet=True)
print("boat room:", dbg("boat")[-45:], where(N))
for (x, z) in [(-193.0, 396.0), (-187.0, 393.0), (-187.0, 389.5), (-193.0, 387.5), (-193.0, 384.5), (-190.5, 384.5), (-190.5, 381.5)]: goto(N, x, z, tol=0.4, timeout=6, quiet=True)   # Buddy Doors
z = 377.0; goto(N, -190.5, z, quiet=True)                                 # Crusher Hall
for i, b in enumerate(R["crusher"]["bands"][0]):
    for _ in range(80):
        d = dbg("crusher"); tau = [int(v) for v in re.search(r"tau ([\d,]+)", d).group(1).split(",")]; op = int(re.search(r"open (\d+)", d).group(1))
        if tau[i] < op - 45: break
        time.sleep(0.25)
    goto(N, -190.5, b[0] - 2.0, tol=0.6, timeout=5, quiet=True)
goto(N, -190.5, 354.5, timeout=5, quiet=True); time.sleep(0.5)
rows = re.search(r"far\) ((?:[Sx]{5} ?){8})", dbg("hop")).group(1).split(); tiles = R["hop"]["tiles"]; cur = None    # TNT Hopscotch
goto(N, -190.0, 351.0, quiet=True)
for r in range(8):
    ks = [k for k in range(5) if rows[r][k] == "S"]; k = min(ks, key=lambda k: abs(k - (cur if cur is not None else 2))); cur = k; t = tiles[r][k]
    goto(N, (t[0] + t[2] + 1) / 2, (t[1] + t[3] + 1) / 2, tol=0.3, timeout=8, quiet=True)
goto(N, -190.0, 332.5, quiet=True); goto(N, -190.0, 329.5, timeout=6, quiet=True); time.sleep(1)
goto(N, -190.0, 326.5, tol=0.3, quiet=True); goto(N, -190.0, 310.8, tol=0.5, timeout=12, quiet=True); print("top ledge:", where(N))   # Geyser Jump
gs = R["escape"]["groups"]; pts = [(sum(c[0] for c in q) / len(q) + 0.5, sum(c[1] for c in q) / len(q) + 0.5) for q in gs]        # Volcano Escape
for (x, z) in pts[1::2] + [pts[-1]]: goto(N, x, z, y=74, tol=0.7, timeout=6, quiet=True)
print("escape:", dbg("escape")[-45:]); goto(N, -204.0, 291.0, y=74, tol=1.0, timeout=8, quiet=True); time.sleep(4)
L = logs("FF\\] (go|arrive|fail|finish|end)"); print("\n".join(L)); w = where(N); print("end:", w)
ok = any("finish Dad lane B diff 0" in l for l in L) and w["gm"] == "Creative" and sum("] arrive " in l for l in L) == 9
print("PASS full easy run" if ok else "FAIL full easy run", "- slips:", sum("] fail " in l for l in L)); print(cmd("scriptevent ff:status", 0.6)[-1][:200])
