#!/bin/bash
# Live: Harbor fixes (hall door stairs, tower door, lighthouse ladder): rebuild the tiles, wipe the 4 affected tiles, refresh the pack, place them, audit. Log /var/tmp/live_harbor_fix.log
B=/home/jeremy/mc-bedrock/tools; export PYTHONPATH=$B/pylibs; say() { echo "[$(date +%T)] $*"; }
cd $B
grep -E "harbor_(0_0|1_0|0_1|0_2) " /var/tmp/harbor_cmds.txt > /var/tmp/harbor_fix_cmds.txt; cat /var/tmp/harbor_fix_cmds.txt
say "1/5 wipe the 4 old tiles"; bash $B/pieces_job.sh live /var/tmp/harbor_fix_cmds.txt wipe | tail -1
say "2/5 rebuild + refresh pack (restart)"
HB=/var/tmp/harbor_pack; rm -rf $HB; python3 harbor_build.py $HB > /var/tmp/harbor_build.txt 2>&1 || { say "harbor_build FAILED"; exit 5; }
cp $HB/structures/cw/harbor_*.mcstructure $B/lab-extra-packs/cw_set/structures/cw/; cp $HB/place_cmds.txt /var/tmp/harbor_cmds.txt
bash $B/pack_refresh_live.sh $B/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "3/5 place"; bash $B/place_pieces.sh live /var/tmp/harbor_fix_cmds.txt | tail -2
say "4/5 cmp fix"; SETTLE=12 bash $B/pieces_job.sh live /var/tmp/harbor_fix_cmds.txt cmp fix | tail -1
say "5/5 cmp report"; SETTLE=12 bash $B/pieces_job.sh live /var/tmp/harbor_fix_cmds.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_harbor_fix2.txt
say "LIVE HARBOR FIX FINISHED"
