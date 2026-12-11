#!/usr/bin/env python3
"""Walk-test Deepholm on the live server.  usage: deepholm_walk.py"""
import walk_lib
walk_lib.run([
  ((116, 63, 0, 184, 74, 80), [("west tunnel end -> north platform", "124,64,40", "140,64,35"),
                                ("north platform -> south platform (across the tracks)", "140,64,35", "140,64,45"),
                                ("south platform -> plaza", "140,64,45", "160,64,48"),
                                ("platform -> north avenue (z=29)", "140,64,35", "150,64,29"),
                                ("platform -> south avenue (z=51)", "140,64,45", "150,64,51"),
                                ("plaza -> south-west houses", "160,64,48", "135,64,58"),
                                ("north avenue -> east end", "150,64,29", "172,64,29")]),
])
