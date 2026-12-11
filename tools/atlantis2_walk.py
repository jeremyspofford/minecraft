#!/usr/bin/env python3
"""Walk-test the Atlantis domes, tunnels and moon-pool dock on the live server.  usage: atlantis2_walk.py"""
import walk_lib
walk_lib.run([
  ((-60, 26, 190, -18, 34, 208), [("main dome west avenue -> Coral Gardens (tunnel)", "-26,27,199", "-48,27,199")]),
  ((-108, 26, 190, -60, 34, 208), [("Coral Gardens -> Observatory (tunnel)", "-60,27,199", "-84,27,199")]),
  ((14, 26, 190, 56, 34, 208), [("main dome east avenue -> Pearl Market (tunnel)", "16,27,199", "32,27,199")]),
  ((50, 26, 190, 96, 34, 208), [("Pearl Market -> Dive Dock (tunnel)", "52,27,199", "70,27,199"), ("Dive Dock plaza -> beside the moon pool", "70,27,199", "78,27,199")]),
])
