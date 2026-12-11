#!/usr/bin/env python3
"""Scan each Underworld hall (platform + arch + hall) on the live server and print the reachable area (walkcheck --extent)."""
import subprocess, walk_lib
HALLS = [("S1 Lumen Terraces", (-34, 19, 92, 78, 24, 142), "22,20,96"), ("S2 Crystal Reach", (-34, -5, -72, 78, 0, 14), "22,-4,6"),
         ("S3 Forgeheart", (-34, -29, 92, 78, -24, 166), "22,-28,96"), ("S4 Erebus Gate", (-34, -53, -72, 78, -48, 14), "22,-52,6")]
for name, box, start in HALLS:
    idx = walk_lib.scan(box)
    out = subprocess.run(f"python3 /home/jeremy/mc-bedrock/tools/walkcheck.py {walk_lib.LOG} --scan {idx} --start {start} --extent", shell=True, capture_output=True, text=True).stdout
    print("==", name, "scan", idx, flush=True); print(out, flush=True)
print("HALLSCAN_DONE")
