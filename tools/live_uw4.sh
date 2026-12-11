#!/bin/bash
# Live: Underworld districts v2 (wide themed halls behind the four stations + denser Erebus).  Log /var/tmp/live_uw4.log
B=/home/jeremy/mc-bedrock; T=$B/tools; export PYTHONPATH=$T/pylibs; say() { echo "[$(date +%T)] $*"; }
cd $T; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }
UB=/var/tmp/uw_pack4; [ -d $UB/structures/cw ] || { say "no build in $UB"; exit 5; }
say "1/6 swap the Underworld tiles in the cw_set pack and refresh (restart)"
rm -f $T/lab-extra-packs/cw_set/structures/cw/uw_*.mcstructure; cp $UB/structures/cw/uw_*.mcstructure $T/lab-extra-packs/cw_set/structures/cw/; cp $UB/place_cmds.txt /var/tmp/uw_cmds4.txt
bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "2/6 place $(wc -l < /var/tmp/uw_cmds4.txt) tiles"; bash $T/place_pieces.sh live /var/tmp/uw_cmds4.txt | tail -3
say "3/6 drain the void and the four halls"
send "tickingarea add -40 -64 -74 84 100 48 uwa true"; send "tickingarea add -40 -64 49 84 100 170 uwb true"; sleep 60
for i in 1 2 3; do send "scriptevent claude:drain2 22 52 44 -55 36 1"; sleep 12; done
for b in "-33 19 113 77 34 141" "-33 -5 -70 77 11 -10" "-33 -29 113 77 -12 165" "-33 -53 -70 77 -36 -10"; do send "scriptevent claude:drainbox $b"; sleep 75; done
send "tickingarea remove uwa"; send "tickingarea remove uwb"
say "4/6 cmp fix x2 + report"
for i in 1 2; do SETTLE=12 bash $T/pieces_job.sh live /var/tmp/uw_cmds4.txt cmp fix | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_uw4_fix$i.txt; done
SETTLE=12 bash $T/pieces_job.sh live /var/tmp/uw_cmds4.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_uw4_final.txt
say "5/6 station signs"; bash $T/signs_live.sh $T/uw_signs.txt "Lumen|Crystal|Forgeheart|Erebus" 2>&1 | tail -5
say "6/6 forced train check"
say "LIVE UW4 FINISHED"
