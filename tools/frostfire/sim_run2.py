#!/usr/bin/env python3
"""LAB test 2: failure and edge cases."""
import math, sys, time, re, subprocess
sys.path.insert(0, "/home/jeremy/mc-bedrock/tools")
from simlib import *
FFd = layout(); A, B = FFd["lanes"]["A"], FFd["lanes"]["B"]; res = []
def check(name, ok, info=""): res.append(ok); print(("PASS " if ok else "FAIL ") + name + ("   " + str(info) if info else ""))
def status(): return [l for l in cmd("scriptevent ff:status", 0.5) if "[FF] v" in l][-1]
def scan_count(x1, y1, z1, x2, y2, z2, name):
    out = subprocess.run(["./lab.sh", "scan", *map(str, (x1, y1, z1, x2, y2, z2))], capture_output=True, text=True, env={**os.environ, "SCANWAIT": "2"}).stdout
    leg = json.loads(re.search(r"legend (\{.*\})", out).group(1)); ch = [k for k, v in leg.items() if v.split("[")[0] == name]
    rows = "".join(l.split(" ", 3)[3] for l in out.split("\n") if l.startswith("y="))
    return sum(rows.count(c) for c in ch)
for n in ("Kid", "Dad"): cmd(f"scriptevent fft:bye {n}", 0.4)
spawn("Kid", -236.5, 64, 298.5); cmd("scriptevent fft:spawn Dad -225.5 64 298.5", 2)
# a) medium: lava sends you to the start of the room
mark(); press("Kid", -237, 65, 303); time.sleep(0.4)
for (x, z) in [(-237.5, 301.5), (-237.5, 305.0), (-236.5, 308.5)]: goto("Kid", x, z, quiet=True)
goto("Kid", -232.5, 309.6, timeout=5, quiet=True); time.sleep(1.2); w = where("Kid"); f = logs("FF\\] fail")
check("medium: lava -> back to the booth, unhurt", len(f) >= 1 and "lava" in f[0] and abs(w["z"] - 304.5) < 1.0 and w["hp"] == "20", (f[:1], w))
# b) easy: lava rewinds a few steps (not all the way to the booth)
mark(); press("Dad", -230, 65, 303); time.sleep(0.4)
for (x, z) in [(-226.5, 301.5), (-226.5, 305.0), (-225.5, 308.5), (-224.0, 312.5), (-224.0, 314.5)]: goto("Dad", x, z, quiet=True)
time.sleep(1.5); goto("Dad", -229.6, 314.5, timeout=5, quiet=True); time.sleep(1.2); w = where("Dad"); f = logs("FF\\] fail Dad")
check("easy: lava -> rewind to a spot inside the room", len(f) >= 1 and w["z"] > 307 and w["hp"] == "20", (f[:1], w))
# c) TNT cannot break the course (primed TNT next to the ice path, lane B)
n0 = scan_count(-230, 63, 307, -221, 63, 340, "blue_ice"); cmd("summon tnt -224 64 313", 0.3); cmd("summon tnt -226 64 320", 0.3); time.sleep(6)
n1 = scan_count(-230, 63, 307, -221, 63, 340, "blue_ice"); w = where("Dad")
check("primed TNT in the slide breaks nothing, runner unhurt", n0 == n1 and n0 > 100 and w["hp"] == "20", (n0, n1, w["hp"]))
# d) the exit button ends the run: lobby + creative
mark(); tp("Kid", -236.0, 64, 343.5); time.sleep(0.8); w = where("Kid"); s6 = A["stations"][6]
check("skip from checkpoint 1 to the TNT room", abs(w["x"] - s6["spawn"][0]) < 0.6 and abs(w["z"] - s6["spawn"][2]) < 0.6, w)
press("Kid", *s6["exit"]); time.sleep(0.8); w = where("Kid")
check("EXIT button: back in the lobby in creative", w["gm"] == "Creative" and abs(w["x"] - FFd["lobby"][0]) < 1 and abs(w["z"] - FFd["lobby"][2]) < 1, (w, logs("FF\\] end")))
# e) changing the game mode by hand ends the run cleanly
press("Kid", -241, 65, 303); time.sleep(0.4); cmd("scriptevent fft:gm Kid Creative", 0.6); time.sleep(0.5); st = status()
check("manual game mode change ends the run", "Kid:" not in st and where("Kid")["gm"] == "Creative", st[:120])
# f) leaving the island ends the run and gives creative back
press("Kid", -241, 65, 303); time.sleep(0.4); g1 = where("Kid")["gm"]; tp("Kid", -100, 80, 300); time.sleep(0.8); w = where("Kid")
check("teleported off the island: run ended, creative back", g1 == "Adventure" and w["gm"] == "Creative" and "Kid:" not in status(), w)
tp("Kid", -236.5, 64, 298.5)
# g) second player joins a lane that is already running: gets that lane's difficulty
tp("Kid", -224.5, 64, 298.5); mark(); press("Kid", -222, 65, 303); time.sleep(0.6); st = status()
check("joining lane B (easy, Dad running) with the hard button keeps it easy", "Kid:B" in st and "B:d0" in st, st[:160])
# h) lane reset button: runners of that lane go back to their checkpoint
press("Kid", *B["reset"]); time.sleep(0.8); w = where("Dad")
check("RESET lane: Dad back at the booth", abs(w["z"] - 304.5) < 1.0, w)
# i) disconnect mid-run
cmd("scriptevent fft:bye Dad", 1.0); cmd("scriptevent ff:end Kid", 0.8); st = status()
check("disconnect + console end: no runs left, gates closed", "runs=[]" in st and "A:d1:gatefalse" in st.replace("d0", "d1").replace("d2", "d1") and "gatetrue" not in st, st[:170])
# j) hard: board dark, flashes for 6 s when the runner steps on the start pad
cmd("scriptevent fft:spawn Dad -225.5 64 298.5", 2); tp("Kid", -236.5, 64, 298.5); press("Kid", -233, 65, 303); time.sleep(0.5); st = status()
h0 = [l for l in cmd("scriptevent ff:hop A", 0.5) if "rows(" in l][-1]
tp("Kid", -236.0, 64, 343.5); time.sleep(0.8); goto("Kid", -179.0, 351.2, quiet=True); time.sleep(0.6)
h1 = [l for l in cmd("scriptevent ff:hop A", 0.5) if "rows(" in l][-1]; time.sleep(7)
h2 = [l for l in cmd("scriptevent ff:hop A", 0.5) if "rows(" in l][-1]
check("hard: board off -> on at the start pad -> off after 6 s", "A:d2" in st and "board=false" in h0 and "board=true" in h1 and "board=false" in h2, (h0[-12:], h1[-12:], h2[-12:]))
rows = re.search(r"far\) ((?:[Sx]{5} ?){8})", h2).group(1).split()
check("hard: one safe tile per row, next one adjacent", all(r.count("S") == 1 for r in rows) and all(abs(rows[i].index("S") - rows[i + 1].index("S")) <= 1 for i in range(7)), rows)
cmd("scriptevent ff:end Kid", 0.6); print("status:", status()[:200]); print(f"{sum(res)}/{len(res)} passed")
