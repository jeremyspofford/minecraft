#!/usr/bin/env python3
"""Walk-test the live Harbor City: scan regions with claude:scan and run walkcheck routes (support-block coordinates).  usage: harbor_walk.py"""
import re, subprocess, sys, time
SES, LOG = "mcbedrock", "/home/jeremy/mc-bedrock/server/console.log"
def send(c): subprocess.run(["screen", "-S", SES, "-X", "stuff", c + "\r"]); time.sleep(1.2)
def clean(): return re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", open(LOG, errors="replace").read()).replace("\r", "")
def ndone(): return len(re.findall(r"CLAUDE-SCAN\] done", clean()))
def scan(box):
    x1, y1, z1, x2, y2, z2 = box
    send(f"tickingarea add {x1 - 4} 0 {z1 - 4} {x2 + 4} 300 {z2 + 4} hw true"); time.sleep(40)
    n0 = ndone(); send(f"scriptevent claude:scan {x1} {y1} {z1} {x2} {y2} {z2}")
    for _ in range(180):
        if ndone() > n0: break
        time.sleep(1)
    idx = ndone() - 1; send("tickingarea remove hw"); return idx
def walk(idx, a, b):
    out = subprocess.run(f"python3 /home/jeremy/mc-bedrock/tools/walkcheck.py {LOG} --scan {idx} --start {a} --goal {b}", shell=True, capture_output=True, text=True).stdout
    ok = "REACHABLE" in out and "NOT reachable" not in out
    return ("ok  " if ok else "FAIL") + f" {a} -> {b}" + ("" if ok else "   " + out.strip().replace("\n", " | ")[:200])
ROUTES = [
  ((-156, 61, 102, -118, 74, 142), [("street (-148,64,106 road end area)", "-140,63,108", "-128,63,122"),
                                    ("forecourt -> north platform via the hall", "-128,63,122", "-152,64,118"),
                                    ("forecourt -> south platform via the hall", "-128,63,122", "-152,64,126"),
                                    ("north platform -> south platform (through the hall)", "-152,64,118", "-152,64,126")]),
  ((-132, 60, 138, -94, 67, 148), [("quay -> end of pier 1", "-127,63,142", "-100,63,142")]),
]
fails = 0
for box, routes in ROUTES:
    idx = scan(box)
    for label, a, b in routes:
        r = walk(idx, a, b); print(label.ljust(52), r, flush=True); fails += r.startswith("FAIL")
print("harbor walk: %d failures" % fails)
