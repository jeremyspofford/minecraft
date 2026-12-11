#!/usr/bin/env python3
"""Walk-test Atlantis on the live server.  usage: atlantis_walk.py"""
import walk_lib
walk_lib.run([
  ((-22, 62, 128, 4, 70, 180), [("platform end -> lift door (top deck)", "-13,64,140", "-8,63,175"), ("promenade -> platform", "-8,64,170", "-13,64,150")]),
  ((-36, 25, 170, 20, 35, 224), [("lift bottom -> dome plaza", "-8,27,175", "-8,27,191"), ("plaza -> east avenue end", "-8,27,191", "10,27,199"), ("plaza -> west avenue end", "-8,27,191", "-26,27,199"), ("plaza -> south avenue end", "-8,27,191", "-8,27,215")]),
])
