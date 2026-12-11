#!/usr/bin/env python3
"""Render [CLAUDE-SCAN] console output as top-down layer maps (north = up, east = right).
usage: scan_view.py <console.log> [--scan N] [--y 181,184,190-195] [--legend]
Scans are numbered in the order they appear in the log; default is the last one."""
import json, re, sys

args = sys.argv[1:]
path = args.pop(0)
want_scan, ys, show_legend = -1, None, True
while args:
    a = args.pop(0)
    if a == "--scan": want_scan = int(args.pop(0))
    elif a == "--y":
        ys = set()
        for part in args.pop(0).split(","):
            if "-" in part[1:]:
                lo, hi = part.rsplit("-", 1) if part.count("-") == 1 else (part, part)
                ys.update(range(int(lo), int(hi) + 1))
            else: ys.add(int(part))
    elif a == "--no-legend": show_legend = False

text = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", open(path, errors="replace").read()).replace("\r", "")
scans, cur = [], {"layers": {}, "legend": None}
for line in text.split("\n"):
    if "[CLAUDE-SCAN] " not in line: continue
    body = line.split("[CLAUDE-SCAN] ", 1)[1].rstrip()
    m = re.match(r"y=(-?\d+) x1=(-?\d+) z1=(-?\d+) (.*)$", body)
    if m:
        y, x1, z1, rows = int(m[1]), int(m[2]), int(m[3]), m[4].split("|")
        cur["layers"][y] = (x1, z1, rows)
    elif body.startswith("legend "):
        cur["legend"] = json.loads(body[7:])
    elif body.startswith("done"):
        cur["done"] = body; scans.append(cur); cur = {"layers": {}, "legend": None}
    elif body.startswith("error"):
        print("SCAN ERROR:", body)
if not scans: print("no completed scans in log"); sys.exit(1)
sc = scans[want_scan]
print(f"scan #{want_scan if want_scan >= 0 else len(scans)-1} of {len(scans)}: {sc['done']}")
if show_legend and sc["legend"]:
    print("legend: " + "  ".join(f"{k}={v.replace('minecraft:', '')}" for k, v in sc["legend"].items()))
for y in sorted(sc["layers"]):
    if ys is not None and y not in ys: continue
    x1, z1, rows = sc["layers"][y]
    w = len(rows[0])
    print(f"\n=== y={y} ===")
    print("      " + "".join(str((abs(x1 + i) // 10) % 10) if (x1 + i) % 10 == 0 else " " for i in range(w)))
    print("  x   " + "".join(str(abs(x1 + i) % 10) for i in range(w)))
    for j, r in enumerate(rows):
        print(f"{z1 + j:5d} {r}")
