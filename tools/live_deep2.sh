#!/bin/bash
# Live: Underworld rebuild (sealed lining, supported bed) + Atlantis v2 (5 domes, lift buttons, moon pool) in ONE restart cycle.  Log /var/tmp/live_deep2.log
B=/home/jeremy/mc-bedrock; T=$B/tools; export PYTHONPATH=$T/pylibs; say() { echo "[$(date +%T)] $*"; }
cd $T; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }
say "1/9 add-on update"; bash $T/addon_update_live.sh deep2 2>&1 | tail -3 | tee /dev/stderr | grep -q SUCCESS || { say "addon update FAILED"; exit 4; }
say "2/9 build both"
UB=/var/tmp/uw_pack2; AB=/var/tmp/atl2_pack; rm -rf $UB $AB
python3 underworld_build.py $UB > /var/tmp/underworld_build2.txt 2>&1 || { say "underworld_build FAILED"; exit 5; }
python3 atlantis2_build.py $AB > /var/tmp/atlantis2_build.txt 2>&1 || { say "atlantis2_build FAILED"; exit 5; }
rm -f $T/lab-extra-packs/cw_set/structures/cw/uw_*.mcstructure $T/lab-extra-packs/cw_set/structures/cw/atl_*.mcstructure
cp $UB/structures/cw/uw_*.mcstructure $AB/structures/cw/atl_*.mcstructure $T/lab-extra-packs/cw_set/structures/cw/; cp $UB/place_cmds.txt /var/tmp/uw_cmds2.txt; cp $AB/place_cmds.txt /var/tmp/atl2_cmds.txt
say "3/9 refresh pack (restart)"; bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "4/9 place Underworld ($(wc -l < /var/tmp/uw_cmds2.txt) tiles)"; bash $T/place_pieces.sh live /var/tmp/uw_cmds2.txt | tail -3
say "5/9 drain the Underworld void"; send "tickingarea add -26 -64 4 70 100 100 uwd true"; sleep 40
for i in 1 2 3 4; do send "scriptevent claude:drain2 22 52 44 -55 36 1"; sleep 12; done; send "tickingarea remove uwd"
say "6/9 place Atlantis ($(wc -l < /var/tmp/atl2_cmds.txt) tiles)"; bash $T/place_pieces.sh live /var/tmp/atl2_cmds.txt | tail -3
say "7/9 drain domes, tunnels, lift shaft"
for d in "-8 199 23 33" "-53 199 16 26" "-89 199 14 34" "37 199 16 26" "73 199 14 26"; do
  set -- $d; send "tickingarea add $(($1 - $3 - 6)) 0 $(($2 - $3 - 6)) $(($1 + $3 + 6)) 100 $(($2 + $3 + 6)) dd true"; sleep 25
  for i in 1 2 3; do send "scriptevent claude:drain $1 27 $2 $3 $4"; sleep 9; done
  send "tickingarea remove dd"
done
send "tickingarea add -120 0 190 100 100 208 tn true"; sleep 40
for b in "-37 28 197 -31 32 201" "-75 28 197 -69 32 201" "15 28 197 21 32 201" "53 28 197 59 32 201"; do for i in 1 2; do send "scriptevent claude:drainbox $b"; sleep 6; done; done
send "tickingarea remove tn"
send "tickingarea add -20 0 166 4 100 190 sh true"; sleep 25
for i in 1 2; do send "scriptevent claude:drainbox -9 28 174 -7 62 176"; sleep 8; send "scriptevent claude:drainbox -9 28 177 -7 33 183"; sleep 8; done
send "tickingarea remove sh"
say "8/9 cmp fix x2 + report (Underworld, then Atlantis)"
for L in uw_cmds2 atl2_cmds; do
  for i in 1 2; do SETTLE=12 bash $T/pieces_job.sh live /var/tmp/$L.txt cmp fix | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_${L}_fix$i.txt; done
  SETTLE=12 bash $T/pieces_job.sh live /var/tmp/$L.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_${L}_final.txt
done
say "9/9 signs"; bash $T/signs_live.sh $T/atl2_signs.txt 2>&1 | tail -6
say "LIVE DEEP2 FINISHED"
