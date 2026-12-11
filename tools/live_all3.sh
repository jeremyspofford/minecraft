#!/bin/bash
# After live part 2: refresh the settlement pack (final version with stations) and place all settlements.
B=/home/jeremy/mc-bedrock; T=$B/tools
say() { echo "[$(date +%T)] $*"; }
until grep -q "LIVE PART 2 FINISHED" /var/tmp/live_all2.log 2>/dev/null; do sleep 10; done
say "pack refresh"; bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set | tail -3 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 4; }
say "place settlements"; bash $T/place_pieces.sh live $T/lab-extra-packs/cw_set/place_cmds.txt | tail -4
say "LIVE PART 3 FINISHED"
