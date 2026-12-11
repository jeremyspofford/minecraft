#!/bin/bash
# Live: re-place the Underworld tiles changed by the north-hall fix (lining inside the tile range).  Log /var/tmp/live_uw5.log
B=/home/jeremy/mc-bedrock; T=$B/tools; export PYTHONPATH=$T/pylibs; say() { echo "[$(date +%T)] $*"; }
cd $T; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }
UB=/var/tmp/uw_pack5
say "1/5 swap tiles + refresh pack (restart)"
rm -f $T/lab-extra-packs/cw_set/structures/cw/uw_*.mcstructure; cp $UB/structures/cw/uw_*.mcstructure $T/lab-extra-packs/cw_set/structures/cw/
bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "2/5 place $(wc -l < /var/tmp/uw_cmds5.txt) tiles"; bash $T/place_pieces.sh live /var/tmp/uw_cmds5.txt | tail -3
say "3/5 drain"
send "tickingarea add -40 -64 -84 84 100 48 uwa true"; sleep 50
for i in 1 2; do send "scriptevent claude:drain2 22 52 44 -55 36 1"; sleep 12; done
for b in "-33 -5 -70 77 11 -10" "-33 -53 -70 77 -36 -10"; do send "scriptevent claude:drainbox $b"; sleep 75; done
send "tickingarea remove uwa"
say "4/5 cmp fix x2 + report"
for i in 1 2; do SETTLE=12 bash $T/pieces_job.sh live /var/tmp/uw_cmds5.txt cmp fix | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_uw5_fix$i.txt; done
SETTLE=12 bash $T/pieces_job.sh live /var/tmp/uw_cmds5.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_uw5_final.txt
say "5/5 station signs"; bash $T/signs_live.sh $T/uw_signs.txt "Crystal|Erebus" 2>&1 | tail -3
say "LIVE UW5 FINISHED"
