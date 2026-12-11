#!/usr/bin/env python3
"""Walk-test every building of a settlement in a lab server: from the footpath cell outside the door to the floor inside (and the upper floors of tall houses / the hall).
usage: settle_test.py <placed.json> <Settlement> [lab2|lab]      (the settlement pieces must already be placed in that lab)"""
import json, re, subprocess, sys, time

path, name = sys.argv[1], sys.argv[2]; target = sys.argv[3] if len(sys.argv) > 3 else "lab2"
SES, LOG = {"lab2": ("labtwo", "/var/tmp/mc-lab2/console.log"), "lab": ("bdstest", "/var/tmp/mc-lab/console.log"), "live": ("mcbedrock", "/home/jeremy/mc-bedrock/server/console.log")}[target]
def send(c): subprocess.run(["screen", "-S", SES, "-X", "stuff", c + "\r"]); time.sleep(1.2)
def clean(): return re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", open(LOG, errors="replace").read()).replace("\r", "")
def nscan(): return len(re.findall(r"CLAUDE-SCAN\] (?:done|error)", clean()))
def ndone(): return len(re.findall(r"CLAUDE-SCAN\] done", clean()))
d = json.load(open(path))[name]; tx0, tz0, SZ = d["box"]
send(f"tickingarea add {tx0} 0 {tz0} {tx0 + min(SZ, 128)} 300 {tz0 + min(SZ, 128)} stt true"); time.sleep(45)
res = []
for b in d["placed"]:
    btype, x1, z1, x2, z2, dx, dz, gy, ix, iz = b
    if btype in ("field", "well", "stall"): continue
    if btype == "platform":                                                       # walk from the station house door to a platform cell
        sh = [b for b in d["placed"] if b[0] == "station"]
        if not sh: print(["platform", (ix, iz), "no station house"]); res.append(["platform", (ix, iz), "house:FAIL"]); continue
        dx, dz = sh[0][5], sh[0][6]; gy_door = sh[0][7]
        n0 = nscan(); send(f"scriptevent claude:scan {min(dx, ix) - 6} {min(gy_door, gy) - 1} {min(dz, iz) - 6} {max(dx, ix) + 6} {max(gy_door, gy) + 8} {max(dz, iz) + 6}")
        for _ in range(120):
            if nscan() > n0: break
            time.sleep(1)
        idx = ndone() - 1
        out = subprocess.run(f"python3 /home/jeremy/mc-bedrock/tools/walkcheck.py {LOG} --scan {idx} --start {dx},{gy_door},{dz} --goal {ix},{gy},{iz}", shell=True, capture_output=True, text=True).stdout
        ok = "REACHABLE" in out and "NOT reachable" not in out
        row = ["platform", (ix, iz), "from station door:" + ("ok" if ok else "FAIL" + ("" if "standable: False" not in out else "(not standable)"))]; res.append(row); print(row, flush=True); continue
    n0 = nscan(); send(f"scriptevent claude:scan {x1 - 2} {gy - 1} {z1 - 2} {x2 + 2} {gy + 26} {z2 + 2}")
    for _ in range(120):
        if nscan() > n0: break
        time.sleep(1)
    idx = ndone() - 1
    goals = [("floor", f"--goal {ix},{gy},{iz}")]
    if btype in ("tall", "house_tall"): goals.append(("floor2", f"--goal-y {gy + 4}"))
    if btype == "tall3" or btype == "hall": goals += [("floor2", f"--goal-y {gy + 4}"), ("floor3", f"--goal-y {gy + 8}")]
    row = [btype, (ix, iz)]
    for label, g in goals:
        out = subprocess.run(f"python3 /home/jeremy/mc-bedrock/tools/walkcheck.py {LOG} --scan {idx} --start {dx},{gy},{dz} {g}", shell=True, capture_output=True, text=True).stdout
        ok = "REACHABLE" in out and "NOT reachable" not in out
        row.append(f"{label}:{'ok' if ok else 'FAIL'}" + ("" if ok or "standable: False" not in out else "(start/goal not standable)"))
    res.append(row); print(row, flush=True)
send("tickingarea remove stt")
bad = [r for r in res if any("FAIL" in c for c in r[2:])]
print(f"{name}: {len(res) - len(bad)}/{len(res)} buildings fully walkable; failures: {[(r[0], r[1]) for r in bad]}")
