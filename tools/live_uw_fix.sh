#!/bin/bash
# Live: re-place the 4 Underworld tiles changed after live_deep2 (Erebus stairs + railing gap, lava channel set back from wooden fences). Log /var/tmp/live_uw_fix.log
B=/home/jeremy/mc-bedrock; T=$B/tools; export PYTHONPATH=$T/pylibs; say() { echo "[$(date +%T)] $*"; }
cd $T; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }
for t in uw_1_0 uw_1_4 uw_2_0 uw_2_4; do cp /var/tmp/uw_pack3/structures/cw/$t.mcstructure $T/lab-extra-packs/cw_set/structures/cw/; done
say "1/4 refresh pack (restart)"; bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "2/4 place 4 tiles"; bash $T/place_pieces.sh live /var/tmp/uw_cmds_fix.txt | tail -2
say "3/4 drain"; send "tickingarea add -26 -64 4 70 100 130 uwd true"; sleep 40
for i in 1 2 3; do send "scriptevent claude:drain2 22 52 44 -55 36 1"; sleep 12; done; send "tickingarea remove uwd"
say "4/4 cmp fix x2 + report"
for i in 1 2; do SETTLE=12 bash $T/pieces_job.sh live /var/tmp/uw_cmds_fix.txt cmp fix | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_uwfix_fix$i.txt; done
SETTLE=12 bash $T/pieces_job.sh live /var/tmp/uw_cmds_fix.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_uwfix_final.txt
say "LIVE UWFIX FINISHED"
