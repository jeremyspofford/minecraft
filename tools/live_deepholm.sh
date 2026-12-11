#!/bin/bash
# Live: Deepholm. (1) add-on update (new road data for the re-routed East/Fair lines + train stops); (2) restore+roads on the 5 affected road tiles + verify;
# (3) build the Deepholm tiles into the cw_set pack, refresh (restart), place; (4) cmp fix + report; (5) road check again.   Log /var/tmp/live_deepholm.log
B=/home/jeremy/mc-bedrock; T=$B/tools; export PYTHONPATH=$T/pylibs; say() { echo "[$(date +%T)] $*"; }
cd $T
say "1/6 add-on update (roads v3d + trains)"; bash $T/addon_update_live.sh deep1 2>&1 | tail -3 | tee /dev/stderr | grep -q SUCCESS || { say "addon update FAILED"; exit 4; }
say "2/6 restore + roads on the Deepholm tiles"; bash $T/tile_run.sh live /var/tmp/deepholm_tiles.txt restore,roads 16 | tail -3
n0=$(wc -l < $B/server/console.log); bash $T/tile_run.sh live /var/tmp/deepholm_tiles.txt check,checkold 16 | tail -2
tail -n +$n0 $B/server/console.log | sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' | tr -d '\r' | grep -a -E "CLAUDE-CHECK(OLD)?\] done" > /var/tmp/check_deepholm_1.txt
say "3/6 build Deepholm tiles + refresh pack (restart)"
HB=/var/tmp/deepholm_pack; rm -rf $HB; python3 deepholm_build.py $HB > /var/tmp/deepholm_build.txt 2>&1 || { say "deepholm_build FAILED"; exit 5; }
cp $HB/structures/cw/deep_*.mcstructure $T/lab-extra-packs/cw_set/structures/cw/; cp $HB/place_cmds.txt /var/tmp/deepholm_cmds.txt
bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "4/6 place Deepholm tiles"; bash $T/place_pieces.sh live /var/tmp/deepholm_cmds.txt | tail -4
say "5/6 cmp fix + report"; SETTLE=12 bash $T/pieces_job.sh live /var/tmp/deepholm_cmds.txt cmp fix | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_deepholm_fix.txt
SETTLE=12 bash $T/pieces_job.sh live /var/tmp/deepholm_cmds.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_deepholm_final.txt
say "6/6 road check"; n0=$(wc -l < $B/server/console.log); bash $T/tile_run.sh live /var/tmp/deepholm_tiles.txt check 16 | tail -2
tail -n +$n0 $B/server/console.log | sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' | tr -d '\r' | grep -a "CLAUDE-CHECK\] done" > /var/tmp/check_deepholm_2.txt
say "LIVE DEEPHOLM FINISHED"
