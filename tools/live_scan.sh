#!/bin/bash
# Locked block scan (read-only).  usage: live_scan.sh x1 y1 z1 x2 y2 z2   (<= 80000 blocks)  -> layers (one row per z, east = right) + legend, same as scan_lab.sh live
exec 9>/var/tmp/mc_live.lock; flock -w 10800 9 || { echo "could not get the live lock"; exit 9; }
bash /home/jeremy/mc-bedrock/tools/scan_lab.sh live "$@"
