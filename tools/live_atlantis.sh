#!/bin/bash
# Live: Atlantis. (1) resource pack + add-on update (lift cabin entity, lift service, Deepholm stops already in the data); (2) build the Atlantis tiles into the cw_set pack, refresh (restart), place;
# (3) cmp fix + report.   Log /var/tmp/live_atlantis.log
B=/home/jeremy/mc-bedrock; T=$B/tools; export PYTHONPATH=$T/pylibs; say() { echo "[$(date +%T)] $*"; }
cd $T
say "1/5 resource pack + add-on (lift cabin) update"; bash $T/rp_install_live.sh atlantis1 $T/cw_trains_RP 2>&1 | tail -3 | tee /dev/stderr | grep -q SUCCESS || { say "rp install FAILED"; exit 4; }
say "2/5 build Atlantis tiles + refresh pack (restart)"
HB=/var/tmp/atlantis_pack; rm -rf $HB; python3 atlantis_build.py $HB > /var/tmp/atlantis_build.txt 2>&1 || { say "atlantis_build FAILED"; exit 5; }
cp $HB/structures/cw/atl_*.mcstructure $T/lab-extra-packs/cw_set/structures/cw/; cp $HB/place_cmds.txt /var/tmp/atlantis_cmds.txt
DB=/var/tmp/deepholm_pack2; rm -rf $DB; python3 deepholm_build.py $DB > /var/tmp/deepholm_build2.txt 2>&1 || { say "deepholm rebuild FAILED"; exit 7; }
cp $DB/structures/cw/deep_1_1.mcstructure $T/lab-extra-packs/cw_set/structures/cw/; grep 'deep_1_1 ' $DB/place_cmds.txt > /var/tmp/deepholm_fix_cmds.txt; cat /var/tmp/deepholm_fix_cmds.txt >> /var/tmp/atlantis_cmds.txt
bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "3/5 place Atlantis tiles"; bash $T/place_pieces.sh live /var/tmp/atlantis_cmds.txt | tail -4
say "4/5 cmp fix"; SETTLE=12 bash $T/pieces_job.sh live /var/tmp/atlantis_cmds.txt cmp fix | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_atlantis_fix.txt
say "5/5 cmp report"; SETTLE=12 bash $T/pieces_job.sh live /var/tmp/atlantis_cmds.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_atlantis_final.txt
say "LIVE ATLANTIS FINISHED"
