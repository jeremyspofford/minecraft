#!/bin/bash
# Live pipeline v3 (after the old settlements were wiped): restore old v2 corridors + place v3 roads/rails/tunnels -> re-place Metro Central tiles -> refresh + place the v3 settlements
# -> verify roads (check/checkold) -> block-by-block audit of every placed structure.   Logs to /var/tmp/live_v3.log
B=/home/jeremy/mc-bedrock; T=$B/tools
say() { echo "[$(date +%T)] $*"; }
while pgrep -f "[p]ieces_job.sh live /var/tmp/v2_place_cmds.txt wipe" >/dev/null; do sleep 10; done
say "wipe finished: $(wc -l < /var/tmp/wipe_live.txt) pieces"
say "1/6 restore v2 corridors + place v3 roads/rails/tunnels"; bash $T/tile_run.sh live /var/tmp/roads3_tiles.txt restore,roads 16 | tail -4
say "2/6 Metro Central tiles"; bash $T/place_pieces.sh live $T/lab-extra-packs/cw_city/place_cmds.txt | tail -3
say "3/6 refresh settlements pack"; bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 4; }
say "4/6 place v3 settlements"; bash $T/place_pieces.sh live $T/lab-extra-packs/cw_set/place_cmds.txt | tail -4
say "5/6 verify roads (new data / old corridors gone)"; bash $T/tile_run.sh live /var/tmp/roads3_tiles.txt check,checkold 16 | tail -4
say "6/6 audit all structures"
cat $T/lab-extra-packs/cw_set/place_cmds.txt $T/lab-extra-packs/cw_city/place_cmds.txt > /var/tmp/all_cmds_v3.txt
bash $T/pieces_job.sh live /var/tmp/all_cmds_v3.txt cmp report | tail -2
say "LIVE V3 FINISHED"
