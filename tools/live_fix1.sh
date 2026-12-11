#!/bin/bash
# Follow-up: coaster rails at the right height (pier_*), cruise terminal approach trench (hterm_*), temple gate (vrd_1_1 + secrets).  Log /var/tmp/live_fix1.log
B=/home/jeremy/mc-bedrock; T=$B/tools; say() { echo "[$(date +%T)] $*"; }
cd $T; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }
C=$T/lab-extra-packs/cw_set/structures/cw
bash -c "rm -f $C/pier_*.mcstructure $C/hterm_*.mcstructure $C/vrd_1_1.mcstructure; cp /var/tmp/pier_fix/structures/cw/pier_*.mcstructure $C/; cp /var/tmp/ports_fix/structures/cw/hterm_*.mcstructure $C/; cp /var/tmp/vrd_fix/structures/cw/vrd_1_1.mcstructure $C/"
cat /var/tmp/pier_fix/place_cmds.txt > /var/tmp/fix1_cmds.txt; grep hterm /var/tmp/ports_fix/place_cmds.txt >> /var/tmp/fix1_cmds.txt; grep "vrd_1_1" /var/tmp/vrd_fix/place_cmds.txt >> /var/tmp/fix1_cmds.txt
say "1/6 add-on update (secret door data)"; bash $T/addon_update_live.sh fix1 2>&1 | tail -3 | tee /dev/stderr | grep -q SUCCESS || { say "addon update FAILED"; exit 4; }
say "2/6 refresh pack (restart)"; bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "3/6 clear the old coaster/ride blocks above the pier deck"
send "tickingarea add -112 0 98 -16 120 172 pc true"; sleep 50
for xs in "-110 -80" "-79 -49" "-48 -18"; do set -- $xs; for zs in "100 135" "136 170"; do set -- $xs $zs; for y in 66 73 80 87 94 101; do send "fill $1 $y $3 $2 $((y + 6)) $4 air"; done; done; done
send "tickingarea remove pc"
say "4/6 place pier, terminal, temple piece"; bash $T/place_pieces.sh live /var/tmp/fix1_cmds.txt | tail -3
say "5/6 audit"; SETTLE=12 bash $T/pieces_job.sh live /var/tmp/fix1_cmds.txt cmp fix | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_fix1_a.txt
SETTLE=12 bash $T/pieces_job.sh live /var/tmp/fix1_cmds.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_fix1_final.txt
say "6/6 status"; send "scriptevent claude:secret status"; send "scriptevent claude:ship status"; send "scriptevent claude:coaster status"
say "FIX1 FINISHED"
