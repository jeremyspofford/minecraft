#!/bin/bash
# Live: Harbor line re-route (straight terminus run) -> wipe old Lowmarsh -> add-on road data update -> restore+roads on the 5 affected tiles -> verify -> pack refresh -> place new Lowmarsh -> audit. Log /var/tmp/live_v3c.log
B=/home/jeremy/mc-bedrock; T=$B/tools; say() { echo "[$(date +%T)] $*"; }
# step 1 (wipe old Lowmarsh) already done: /var/tmp/wipe_live_lowmarsh_v3b.txt
say "2/7 add-on update (road data v3c, restart)"; bash $T/addon_update_live.sh v3e 2>&1 | tail -3 | tee /dev/stderr | grep -q SUCCESS || { say "addon update FAILED"; exit 4; }
say "3/7 restore old corridors + lay new on 5 tiles"; bash $T/tile_run.sh live /var/tmp/harbor_tiles.txt restore,roads 16 | tail -4
say "4/7 verify (check + checkold)"; n0=$(wc -l < $B/server/console.log); bash $T/tile_run.sh live /var/tmp/harbor_tiles.txt check,checkold 16 | tail -3
tail -n +$n0 $B/server/console.log | sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' | tr -d '\r' | grep -a -E "CLAUDE-CHECK(OLD)?\] done" > /var/tmp/check_v3c.txt
say "5/7 refresh settlements pack (restart)"; bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 5; }
say "6/7 place new Lowmarsh"; bash $T/place_pieces.sh live /var/tmp/lowmarsh_cmds.txt | tail -3
say "7/7 audit Lowmarsh"; SETTLE=12 bash $T/pieces_job.sh live /var/tmp/lowmarsh_cmds.txt cmp fix | tail -1; SETTLE=12 bash $T/pieces_job.sh live /var/tmp/lowmarsh_cmds.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_lowmarsh_v3c.txt
say "LIVE V3C FINISHED"
