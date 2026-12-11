#!/usr/bin/env python3
"""LAB-ONLY walk test of the Underworld halls (lab hellab): scans thin slices (tools/walk_lib.py pointed at my lab) and runs walkcheck.  usage: uw_lab_walk.py [routes|extent]"""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import walk_lib
walk_lib.SES, walk_lib.LOG = "hellab", "/var/tmp/mc-lab-hell/console.log"
ROUTES = [
  ((-34, 19, 92, 78, 24, 142), [("S1 Lumen Terraces: platform -> far wall", "22,20,96", "22,20,141"), ("S1: platform -> lava plaza", "22,20,96", "55,20,131"), ("S1: platform -> fungus forest", "22,20,96", "-30,20,125")]),
  ((-34, -5, -72, 78, 0, 14), [("S2 Crystal Reach: platform -> far wall", "22,-4,6", "22,-4,-69"), ("S2: platform -> market plaza", "22,-4,6", "55,-4,-59"), ("S2: platform -> spire garden", "22,-4,6", "-30,-4,-62")]),
  ((-34, -29, 92, 78, -24, 166), [("S3 Forgeheart: platform -> far wall", "22,-28,96", "22,-28,165"), ("S3: platform -> smithy yard", "22,-28,96", "-20,-28,150"), ("S3: platform -> foundry bridge centre", "22,-28,96", "63,-28,155")]),
  ((-34, -53, -72, 78, -48, 14), [("S4 Erebus Gate: platform -> far wall (through the Hellmouth)", "22,-52,6", "22,-52,-69"), ("S4: platform -> black market", "22,-52,6", "60,-52,-60"), ("S4: platform -> ossuary", "22,-52,6", "-12,-52,-60")]),
  ((10, -58, -2, 34, -50, 32), [("S4 Erebus: platform -> city floor (stairs)", "22,-52,10", "22,-56,24")]),
]
HALLS = [("S1 Lumen Terraces", ROUTES[0][0], "22,20,96"), ("S2 Crystal Reach", ROUTES[1][0], "22,-4,6"), ("S3 Forgeheart", ROUTES[2][0], "22,-28,96"), ("S4 Erebus Gate", ROUTES[3][0], "22,-52,6")]
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "extent":
        for name, box, start in HALLS:
            idx = walk_lib.scan(box)
            print("==", name, "scan", idx, flush=True)
            print(subprocess.run(f"python3 {HERE}/walkcheck.py {walk_lib.LOG} --scan {idx} --start {start} --extent", shell=True, capture_output=True, text=True).stdout, flush=True)
    else: walk_lib.run(ROUTES)
