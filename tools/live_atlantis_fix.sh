#!/bin/bash
# Live: Atlantis re-place with a sealed dome (a tower had cleared a hole in the shell). build -> refresh pack -> place 5 tiles -> cmp fix x3 -> report.  Log /var/tmp/live_atlantis_fix.log
B=/home/jeremy/mc-bedrock/tools; export PYTHONPATH=$B/pylibs; say() { echo "[$(date +%T)] $*"; }
cd $B
say "1/4 build + refresh pack (restart)"
HB=/var/tmp/atlantis_pack; rm -rf $HB; python3 atlantis_build.py $HB > /var/tmp/atlantis_build.txt 2>&1 || { say "atlantis_build FAILED"; exit 5; }
cp $HB/structures/cw/atl_*.mcstructure $B/lab-extra-packs/cw_set/structures/cw/; cp $HB/place_cmds.txt /var/tmp/atlantis_cmds2.txt
bash $B/pack_refresh_live.sh $B/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "2/4 place"; bash $B/place_pieces.sh live /var/tmp/atlantis_cmds2.txt | tail -3
say "3/4 cmp fix x3"; for i in 1 2 3; do SETTLE=12 bash $B/pieces_job.sh live /var/tmp/atlantis_cmds2.txt cmp fix | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_atlantis_fix2_$i.txt; done
say "4/4 cmp report"; SETTLE=12 bash $B/pieces_job.sh live /var/tmp/atlantis_cmds2.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_atlantis_final2.txt
say "LIVE ATLANTIS FIX FINISHED"
