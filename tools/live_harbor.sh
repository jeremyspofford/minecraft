#!/bin/bash
# Live: Harbor City. (1) road data v3c2 (line ends at x=-142) -> add-on update; (2) restore+roads on the end tile + verify; (3) build the Harbor tiles into the cw_set pack, refresh, place;
# (4) cmp fix + report; (5) road check around the city.   Log /var/tmp/live_harbor.log
B=/home/jeremy/mc-bedrock; T=$B/tools; export PYTHONPATH=$T/pylibs; say() { echo "[$(date +%T)] $*"; }
cd $T
say "1/7 add-on road data (v3c2 + old=v3c) and update"
mkdir -p /var/tmp/addon_data_v3c; cp claude-chat-bridge-pack/scripts/roads_data.js claude-chat-bridge-pack/scripts/roads_old_data.js /var/tmp/addon_data_v3c/
python3 gen_road_js.py roads3.bin claude-chat-bridge-pack/scripts/roads_data.js ROADS_B64; python3 gen_road_js.py roads3_v3c.bin claude-chat-bridge-pack/scripts/roads_old_data.js ROADS_OLD_B64
bash $T/addon_update_live.sh harbor1 2>&1 | tail -3 | tee /dev/stderr | grep -q SUCCESS || { say "addon update FAILED"; exit 4; }
say "2/7 restore + roads on the end tile"; bash $T/tile_run.sh live /var/tmp/harbor_end_tile.txt restore,roads 16 | tail -3
n0=$(wc -l < $B/server/console.log); bash $T/tile_run.sh live /var/tmp/harbor_end_tile.txt check,checkold 16 | tail -2
tail -n +$n0 $B/server/console.log | sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' | tr -d '\r' | grep -a -E "CLAUDE-CHECK(OLD)?\] done" > /var/tmp/check_harbor_end.txt
say "3/7 build the Harbor tiles into the cw_set pack"
HB=/var/tmp/harbor_pack; rm -rf $HB; python3 harbor_build.py $HB > /var/tmp/harbor_build.txt 2>&1 || { say "harbor_build FAILED"; exit 5; }
cp $HB/structures/cw/harbor_*.mcstructure $T/lab-extra-packs/cw_set/structures/cw/; cp $HB/place_cmds.txt /var/tmp/harbor_cmds.txt; cp $HB/harbor_plan.json $T/lab-extra-packs/cw_set/harbor_plan.json
say "4/7 refresh pack (restart)"; bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "5/7 place Harbor tiles"; bash $T/place_pieces.sh live /var/tmp/harbor_cmds.txt | tail -4
say "6/7 cmp fix + report"; SETTLE=12 bash $T/pieces_job.sh live /var/tmp/harbor_cmds.txt cmp fix | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_harbor_fix.txt
SETTLE=12 bash $T/pieces_job.sh live /var/tmp/harbor_cmds.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_harbor_final.txt
say "7/7 road check around the city"; n0=$(wc -l < $B/server/console.log); bash $T/tile_run.sh live /var/tmp/harbor_check_tiles.txt check 16 | tail -2
tail -n +$n0 $B/server/console.log | sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' | tr -d '\r' | grep -a "CLAUDE-CHECK\] done" > /var/tmp/check_harbor_after.txt
say "LIVE HARBOR FINISHED"
