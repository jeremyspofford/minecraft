#!/bin/bash
# Live: Atlantis v2 (5 domes, lift buttons, moon pool).  add-on update -> build -> refresh pack -> place -> drain domes/tunnels/shaft -> cmp fix x2 -> report -> signs.   Log /var/tmp/live_atlantis2.log
B=/home/jeremy/mc-bedrock; T=$B/tools; export PYTHONPATH=$T/pylibs; say() { echo "[$(date +%T)] $*"; }
cd $T; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }
say "1/7 add-on update (manual lift, drainbox)"; bash $T/addon_update_live.sh atl2 2>&1 | tail -3 | tee /dev/stderr | grep -q SUCCESS || { say "addon update FAILED"; exit 4; }
say "2/7 build + refresh pack (restart)"
HB=/var/tmp/atlantis2_pack; rm -rf $HB; python3 atlantis2_build.py $HB > /var/tmp/atlantis2_build.txt 2>&1 || { say "atlantis2_build FAILED"; exit 5; }
rm -f $T/lab-extra-packs/cw_set/structures/cw/atl_*.mcstructure; cp $HB/structures/cw/atl_*.mcstructure $T/lab-extra-packs/cw_set/structures/cw/; cp $HB/place_cmds.txt /var/tmp/atl2_cmds.txt
bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "3/7 place $(wc -l < /var/tmp/atl2_cmds.txt) tiles"; bash $T/place_pieces.sh live /var/tmp/atl2_cmds.txt | tail -4
say "4/7 drain every dome, the tunnels and the lift shaft"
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
say "5/7 cmp fix x2"; for i in 1 2; do SETTLE=12 bash $T/pieces_job.sh live /var/tmp/atl2_cmds.txt cmp fix | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_atl2_fix$i.txt; done
say "6/7 cmp report"; SETTLE=12 bash $T/pieces_job.sh live /var/tmp/atl2_cmds.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_atl2_final.txt
say "7/7 signs"; bash $T/signs_live.sh $T/atl2_signs.txt 2>&1 | tail -6
say "LIVE ATLANTIS2 FINISHED"
