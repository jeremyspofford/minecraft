#!/usr/bin/env python3
"""Walk-test the Underworld districts on the live server (thin slices: claude:scan is limited to 80000 blocks).  usage: underworld_walk.py"""
import walk_lib
walk_lib.run([
  ((-34, 19, 92, 78, 24, 142), [("S1 Lumen Terraces: platform -> far wall", "22,20,96", "22,20,141"), ("S1: platform -> pond plaza", "22,20,96", "60,20,132")]),
  ((-34, -5, -72, 78, 0, 14), [("S2 Crystal Reach: platform -> far wall", "22,-4,6", "22,-4,-69"), ("S2: platform -> market", "22,-4,6", "60,-4,-60")]),
  ((-34, -29, 92, 78, -24, 166), [("S3 Forgeheart: platform -> far wall", "22,-28,96", "22,-28,165"), ("S3: platform -> smithy yard", "22,-28,96", "-20,-28,150")]),
  ((-34, -53, -72, 78, -48, 14), [("S4 Erebus Gate: platform -> far wall", "22,-52,6", "22,-52,-69"), ("S4: platform -> night market", "22,-52,6", "60,-52,-60")]),
  ((10, -58, -2, 34, -50, 32), [("S4 Erebus: platform -> city floor (stairs)", "22,-52,10", "22,-56,24")]),
])
