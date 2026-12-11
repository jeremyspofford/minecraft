#!/bin/bash
# Live: Sunscar Island (desert island, Sandport, 4 pyramids + 3 satellites, sphinx, oasis).  Log /var/tmp/live_sun.log
B=/home/jeremy/mc-bedrock; T=$B/tools; export PYTHONPATH=$T/pylibs; say() { echo "[$(date +%T)] $*"; }
cd $T; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }
say "1/7 build"; PK=/var/tmp/sun_pack; rm -rf $PK; python3 desert_build.py $PK > /var/tmp/sun_build.txt 2>&1 || { say "build FAILED"; exit 5; }; grep -E "pieces|walk" /var/tmp/sun_build.txt
python3 gen_secrets_js.py
say "2/7 add-on update (secret doors)"; bash $T/addon_update_live.sh sun1 2>&1 | tail -3 | tee /dev/stderr | grep -q SUCCESS || { say "addon update FAILED"; exit 4; }
rm -f $T/lab-extra-packs/cw_set/structures/cw/sun_*.mcstructure; cp $PK/structures/cw/sun_*.mcstructure $T/lab-extra-packs/cw_set/structures/cw/; cp $PK/place_cmds.txt /var/tmp/sun_cmds.txt
say "3/7 refresh pack (restart)"; bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "4/7 place $(wc -l < /var/tmp/sun_cmds.txt) pieces"; bash $T/place_pieces.sh live /var/tmp/sun_cmds.txt | tail -5
say "5/7 cmp fix + report"
SETTLE=12 bash $T/pieces_job.sh live /var/tmp/sun_cmds.txt cmp fix | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_sun_fix1.txt
SETTLE=12 bash $T/pieces_job.sh live /var/tmp/sun_cmds.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_sun_final.txt
say "6/7 chest loot"
while read -r x y z t; do [ -n "$x" ] || continue; send "tickingarea add $((x - 8)) 0 $((z - 8)) $((x + 8)) 120 $((z + 8)) lt true"; sleep 7; send "loot insert $x $y $z loot \"$t\""; send "tickingarea remove lt"; done < $PK/chests.txt
say "7/7 signs"; bash $T/signs_live.sh $T/isle_signs.txt "Sandport|Pyramid|Sphinx|Oasis" 2>&1 | tail -10
say "LIVE SUN FINISHED"
