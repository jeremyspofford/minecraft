#!/bin/bash
# Live: replace the v3a settlements (overlapping pieces) with the non-overlapping set: wipe old footprints -> refresh pack -> place -> cmp fix -> cmp report.  Log /var/tmp/live_v3b.log
B=/home/jeremy/mc-bedrock; T=$B/tools; say() { echo "[$(date +%T)] $*"; }
say "1/5 wipe the v3a settlement footprints"; cp /var/tmp/wipe_live.txt /var/tmp/wipe_live_v2.txt; bash $T/pieces_job.sh live /var/tmp/settle_cmds_v3a.txt wipe | tail -2; cp /var/tmp/wipe_live.txt /var/tmp/wipe_live_v3a.txt
say "2/5 refresh pack (restart)"; bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 4; }
say "3/5 place v3b settlements"; bash $T/place_pieces.sh live $T/lab-extra-packs/cw_set/place_cmds.txt | tail -4
say "4/5 cmp fix (repairs chunk-race gaps)"; SETTLE=12 bash $T/pieces_job.sh live $T/lab-extra-packs/cw_set/place_cmds.txt cmp fix | tail -2; cp /var/tmp/cmp_live.txt /var/tmp/cmp_settle_fix.txt
say "5/5 cmp report"; SETTLE=12 bash $T/pieces_job.sh live $T/lab-extra-packs/cw_set/place_cmds.txt cmp report | tail -2; cp /var/tmp/cmp_live.txt /var/tmp/cmp_settle_final.txt
say "LIVE V3B FINISHED"
