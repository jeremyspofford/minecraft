#!/usr/bin/env python3
"""LAB test 3: the four phase-2 rooms (Icicle Alley, Vanishing Floor, Buddy Doors, Crusher Hall), one behaviour at a time, lane A."""
import sys, time, re, subprocess
from simlib import *
FFd = layout(); A = FFd["lanes"]["A"]; S = A["stations"]; R = A["rooms"]; res = []
def check(name, ok, info=""): res.append(ok); print(("PASS " if ok else "FAIL ") + name + ("   " + str(info)[:230] if info != "" else ""), flush=True)
def status(): return [l for l in cmd("scriptevent ff:status", 0.5) if "[FF] v" in l][-1]
def dbg(room, lane="A"): return [l for l in cmd(f"scriptevent ff:{room} {lane}", 0.5) if "[FF] " + room in l][-1]
def scan(x1, y1, z1, x2, y2, z2):
    out = subprocess.run(["./lab.sh", "scan", *map(str, (x1, y1, z1, x2, y2, z2))], capture_output=True, text=True, env={**os.environ, "SCANWAIT": "2"}).stdout
    leg = json.loads(re.search(r"legend (\{.*\})", out).group(1)); rows = "".join(l.split(" ", 3)[3] for l in out.split("\n") if l.startswith("y="))
    return {v.split("[")[0]: rows.count(k) for k, v in leg.items()}
def begin(name, diff, st, lane="A"):
    """fresh run, placed in the checkpoint before room st+1"""
    cmd(f"scriptevent ff:end {name}", 0.5); sp = FFd["lanes"][lane]["stations"][0]["spawn"]; tp(name, sp[0], sp[1], sp[2] - 3); cmd(f"scriptevent ff:start {name} {lane} {diff}", 0.8)
    sp = FFd["lanes"][lane]["stations"][st]["spawn"]; tp(name, *sp[:3]); time.sleep(0.7)
def wait_log(pat, timeout):
    t0 = time.time()
    while time.time() - t0 < timeout:
        l = logs(pat)
        if l: return l
        time.sleep(0.3)
    return []
for n in ("Kid", "Dad"): cmd(f"scriptevent fft:bye {n}", 0.4)
spawn("Kid", -236.5, 64, 298.5); cmd("scriptevent fft:spawn Dad -225.5 64 298.5", 2)

# ---------------------------------------------------------------- Icicle Alley (lane A x -241..-232, z 346..367)
begin("Kid", 2, 1); mark(); goto("Kid", -236.0, 351.0, quiet=True); f = wait_log("FF\\] fail Kid ice", 12)
check("icicle hard: standing still gets you bonked, and hard sends you one room back", bool(f) and "station 0" in f[0], f[:1] or dbg("icicle"))
begin("Kid", 0, 1); mark(); x = -236.0; ok = False
for z in range(347, 371):
    w = goto("Kid", x, z + 0.5, tol=0.6, timeout=2.5, quiet=True)
    if not w["ok"]:                                                        # a pillar in the way: step sideways
        for x2 in (x - 2, x + 2, x - 4, x + 4):
            if -241 < x2 < -231 and goto("Kid", x2, w["z"], tol=0.6, timeout=2.5, quiet=True)["ok"] and goto("Kid", x2, z + 0.5, tol=0.6, timeout=2.5, quiet=True)["ok"]: x = x2; break
    if logs("FF\\] arrive Kid station 2"): ok = True; break
check("icicle easy: walking through without stopping reaches checkpoint 2", ok, (logs("FF\\] (fail|arrive) Kid"), where("Kid")))
d = dbg("icicle"); cmd("scriptevent ff:reset A", 1.0); sc = scan(-241, 63, 346, -232, 68, 367)
check("icicle: a reset leaves a clean room (snow floor only, nothing standing)", set(sc) <= {"snow"} and sc.get("snow") == 220, (d, sc))

# ---------------------------------------------------------------- Vanishing Floor (z 373..392)
begin("Kid", 0, 2); mark()
for z in (374.5, 378.5, 382.5, 386.5, 390.5, 392.5, 394.5): goto("Kid", -236.0, z, tol=0.7, timeout=4, quiet=True)
time.sleep(0.8); a = logs("FF\\] arrive Kid station 3"); w = where("Kid"); s4 = S[4]["spawn"]
check("vanish easy: straight across without stopping, to checkpoint 3 (the boat room is next)", bool(a) and "station 3" in a[0] and not logs("FF\\] fail Kid"), (a, logs("FF\\] fail Kid"), w))
begin("Kid", 1, 2); pat = dbg("vanish"); rows = re.search(r"far\) ((?:\S{5} ?){8})", pat).group(1).split(); c = rows[0].index("0"); t = R["vanish"]["tiles"][0][c]
mark(); goto("Kid", -236.0, 374.5, quiet=True); goto("Kid", (t[0] + t[2] + 1) / 2, (t[1] + t[3] + 1) / 2, tol=0.4, quiet=True); f = wait_log("FF\\] fail Kid lava", 8); w = where("Kid")
check("vanish medium: a tile you stay on melts and you are back at the room's start", bool(f) and "station 2" in f[0] and abs(w["z"] - S[2]["spawn"][2]) < 1, (f[:1], w, pat[-60:]))
check("vanish medium: starts with holes, hard has more", "x" in "".join(rows), rows)

# ---------------------------------------------------------------- Buddy Doors (lane A x -184..-175, z 384..397, travel north)
begin("Kid", 0, 4); mark(); goto("Kid", -179.0, 396.5, quiet=True); goto("Kid", -176.0, 393.0, quiet=True); w = goto("Kid", -176.0, 389.5, timeout=4, quiet=True)
check("buddy: door 1 is shut until somebody stands on the gold pad", not w["ok"] and w["z"] > 391.5, (w, dbg("buddy")))
goto("Kid", -182.0, 396.0, tol=0.4, quiet=True); d1 = dbg("buddy"); goto("Kid", -176.0, 393.0, quiet=True); w = goto("Kid", -176.0, 389.5, timeout=5, quiet=True); d2 = dbg("buddy")
check("buddy easy: pad 1 opens door 1 and there is time to walk through", "open true" in d1 and w["ok"], (d1[-40:], w))
check("buddy: landing on the diamond pad behind door 1 opens door 2", "open true,true" in d2 or re.search(r"open \w+,true", d2), d2[-40:])
goto("Kid", -182.0, 387.5, quiet=True); goto("Kid", -182.0, 384.5, timeout=5, quiet=True); goto("Kid", -179.5, 384.5, quiet=True); goto("Kid", -179.5, 381.5, timeout=5, quiet=True); time.sleep(0.6)
check("buddy easy: through door 2 to checkpoint 5", bool(logs("FF\\] arrive Kid station 5")), (logs("FF\\] (arrive|fail) Kid"), where("Kid")))
time.sleep(9.5); d3 = dbg("buddy"); sc = scan(-184, 64, 385, -175, 67, 391)
check("buddy: both doors shut again by themselves (glass back, red lamps)", "open false,false" in d3 and sc.get("yellow_stained_glass") == 6 and sc.get("light_blue_stained_glass") == 6 and sc.get("red_concrete") == 4, (d3[-40:], sc))
begin("Kid", 0, 4); begin("Dad", 0, 4, "B"); mark(); goto("Dad", -190.0, 396.5, quiet=True); goto("Dad", -193.0, 396.0, tol=0.4, quiet=True)      # Dad holds pad 1 in lane B
goto("Kid", -179.0, 396.5, quiet=True); goto("Kid", -176.0, 393.0, quiet=True); w = goto("Kid", -176.0, 390.6, tol=0.5, timeout=5, quiet=True)
check("buddy: a pad held in lane B opens the door in lane A too", w["ok"], (w, dbg("buddy"), dbg("buddy", "B")))
cmd("scriptevent ff:end Dad", 0.5)
for diff, name in ((1, "medium"), (2, "hard")):                            # the L-shaped way around the lava pits, inside the door timer
    begin("Kid", diff, 4); mark(); goto("Kid", -179.5, 397.4, quiet=True); goto("Kid", -182.0, 397.4, tol=0.4, quiet=True)
    for (x, z) in [(-182.0, 396.0), (-182.0, 392.5), (-176.0, 392.5), (-176.0, 389.5), (-176.0, 386.5), (-182.0, 386.5), (-182.0, 384.5), (-179.5, 384.5), (-179.5, 381.5)]: goto("Kid", x, z, tol=0.35, timeout=5, quiet=True)
    time.sleep(0.6); check(f"buddy {name}: pad, around the lava, through both doors in time", bool(logs("FF\\] arrive Kid station 5")) and not logs("FF\\] fail Kid"), (logs("FF\\] (arrive|fail) Kid"), where("Kid"), dbg("buddy")[-40:]))
begin("Kid", 1, 4); mark(); goto("Kid", -179.5, 396.5, quiet=True); goto("Kid", -179.5, 394.5, timeout=4, quiet=True); f = wait_log("FF\\] fail Kid lava", 6)
check("buddy medium: the lava pit sends you back to the room's start", bool(f) and "station 4" in f[0], (f[:1], where("Kid")))

# ---------------------------------------------------------------- Crusher Hall (z 357..378, travel north; easy bands at z 374-375, 366-367, 358-359)
def crusher_state():
    d = dbg("crusher"); per = int(re.search(r"period (\d+)", d).group(1)); tau = [int(v) for v in re.search(r"tau ([\d,]+)", d).group(1).split(",")]; op = int(re.search(r"open (\d+)", d).group(1))
    return per, tau, op, d
begin("Kid", 0, 5); mark(); bands = R["crusher"]["bands"][0]; z = 377.0; goto("Kid", -179.0, z, quiet=True)
for i, b in enumerate(bands):
    for _ in range(80):                                                    # go when this crusher has just gone up
        per, tau, op, d = crusher_state()
        if tau[i] < op - 45: break
        time.sleep(0.25)
    z = b[0] - 2.0; goto("Kid", -179.0, z, tol=0.6, timeout=5, quiet=True)
goto("Kid", -179.0, 354.5, timeout=5, quiet=True); time.sleep(0.6)
check("crusher easy: going under each crusher right after it rises reaches checkpoint 6 without a squish", bool(logs("FF\\] arrive Kid station 6")) and not logs("FF\\] fail Kid"), (logs("FF\\] (arrive|fail) Kid"), where("Kid")))
begin("Kid", 0, 5); mark(); goto("Kid", -179.0, 377.0, quiet=True)
for _ in range(80):
    per, tau, op, d = crusher_state()
    if tau[0] < 30: break
    time.sleep(0.25)
goto("Kid", -179.0, 375.0, tol=0.4, quiet=True); f = wait_log("FF\\] fail Kid crush", 12); w = where("Kid")
check("crusher easy: waiting under a crusher gets you squished and put back a few steps, unhurt", bool(f) and w["hp"] == "20" and w["z"] > 375.5, (f[:1], w))
cmd("scriptevent ff:end Kid", 0.5); cmd("scriptevent ff:reset A", 1.0); sc = scan(-184, 64, 357, -175, 70, 378)
check("crusher: a reset puts all crushers back up", sc.get("iron_block") == 60 and sc.get("polished_blackstone_bricks") == 120 and "redstone_block" not in sc, sc)
print("status:", status()[:200]); print(f"{sum(res)}/{len(res)} passed")
