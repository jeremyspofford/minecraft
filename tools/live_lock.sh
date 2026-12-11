#!/bin/bash
# Serialise anything that touches the live server console (ticking areas, scans, placements...).  usage: live_lock.sh <command...>
# Waits up to 3 hours for the lock; only one live command sequence runs at a time.
exec 9>/var/tmp/mc_live.lock; flock -w 10800 9 || { echo "live_lock: could not get the lock"; exit 9; }
"$@"
