#!/bin/bash
# Live: the Underworld. add-on update (trains + drain + signs) -> build tiles -> refresh pack -> place -> drain water/lava -> cmp fix x2 -> report -> signs.   Log /var/tmp/live_underworld.log
B=/home/jeremy/mc-bedrock; T=$B/tools; export PYTHONPATH=$T/pylibs; say() { echo "[$(date +%T)] $*"; }
cd $T; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }
say "1/7 add-on update (multi-stop trains, drain2, signs)"; bash $T/addon_update_live.sh uw1 2>&1 | tail -3 | tee /dev/stderr | grep -q SUCCESS || { say "addon update FAILED"; exit 4; }
say "2/7 build tiles + refresh pack (restart)"
HB=/var/tmp/underworld_pack; rm -rf $HB; python3 underworld_build.py $HB > /var/tmp/underworld_build.txt 2>&1 || { say "underworld_build FAILED"; exit 5; }
cp $HB/structures/cw/uw_*.mcstructure $T/lab-extra-packs/cw_set/structures/cw/; cp $HB/place_cmds.txt /var/tmp/uw_cmds.txt
bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "3/7 place $(wc -l < /var/tmp/uw_cmds.txt) tiles"; bash $T/place_pieces.sh live /var/tmp/uw_cmds.txt | tail -4
say "4/7 drain water + lava from the void"
send "tickingarea add -26 -64 4 70 100 100 uwd true"; sleep 40
for i in 1 2 3; do send "scriptevent claude:drain2 22 52 44 -55 36 1"; sleep 12; done
send "tickingarea remove uwd"
say "5/7 cmp fix x2"; for i in 1 2; do SETTLE=12 bash $T/pieces_job.sh live /var/tmp/uw_cmds.txt cmp fix | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_uw_fix$i.txt; done
say "6/7 cmp report"; SETTLE=12 bash $T/pieces_job.sh live /var/tmp/uw_cmds.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_uw_final.txt
say "7/7 signs"; bash $T/signs_live.sh $T/uw_signs.txt 2>&1 | tail -8
say "LIVE UNDERWORLD FINISHED"
