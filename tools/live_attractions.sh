#!/bin/bash
# Live: Sunscar Island (rebuilt), Verdant Isle, Pier 63 + Leviathan coaster, cruise channel/terminal/gangways, ship + add-on + resource pack.  Log /var/tmp/live_attr.log
B=/home/jeremy/mc-bedrock; T=$B/tools; say() { echo "[$(date +%T)] $*"; }
cd $T; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }
CM=/var/tmp/attr_cmds_all.txt
say "1/10 add-on + resource pack (coaster car, new scripts)"; bash $T/rp_install_live.sh attr1 $T/cw_trains_RP 2>&1 | tail -3 | tee /dev/stderr | grep -q SUCCESS || { say "RP/addon install FAILED"; exit 4; }
say "2/10 refresh structure pack (restart)"; bash $T/pack_refresh_live.sh $T/lab-extra-packs/cw_set 2>&1 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack refresh FAILED"; exit 6; }
say "3/10 clear the old Sandport north cluster + old west sign"
send "tickingarea add 316 0 396 400 120 470 clr true"; sleep 40
for z in 396 408 420; do send "fill 322 64 $z 395 90 $((z + 11)) air"; done
send "fill 316 64 452 332 72 468 air replace acacia_standing_sign"; send "fill 316 64 452 332 72 468 air replace acacia_fence"; send "fill 316 64 452 332 72 468 air replace lantern"
send "tickingarea remove clr"
say "4/10 place channel, terminal, gangways"; bash $T/place_pieces.sh live $CM "chan_|hterm_|gang" | tail -3
say "5/10 place Sunscar, Verdant, Pier 63"; bash $T/place_pieces.sh live $CM "sun_|vrd_|pier_" | tail -3
say "6/10 audit (cmp fix, then report)"
SETTLE=12 bash $T/pieces_job.sh live $CM cmp fix "sun_|vrd_|pier_|hterm_|gang" | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_attr_fix1.txt
SETTLE=12 bash $T/pieces_job.sh live $CM cmp report "sun_|vrd_|pier_|hterm_|gang" | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_attr_final.txt
say "7/10 chest loot"
for f in /var/tmp/sun_pack2/chests.txt /var/tmp/vrd_pack/chests.txt; do
  while read -r x y z t; do [ -n "$x" ] || continue; send "tickingarea add $((x - 8)) 0 $((z - 8)) $((x + 8)) 120 $((z + 8)) lt true"; sleep 7; send "loot insert $x $y $z loot \"$t\""; send "tickingarea remove lt"; done < $f
done
say "8/10 signs"; bash $T/signs_live.sh $T/isle_signs.txt "Sandport|Port Liana|Jungle|Pier|Leviathan|Cruise" 2>&1 | tail -8
say "9/10 ship"
send "tickingarea add -190 0 196 -80 100 316 shipp true"; sleep 45; send "scriptevent claude:ship place harbor"; sleep 5; send "scriptevent claude:ship status"; send "tickingarea remove shipp"
send "scriptevent claude:coaster status"; send "scriptevent claude:secret status"
say "10/10 verify ship blocks"; python3 - <<'PY' > /var/tmp/ship_cmp_live.txt
import json
m=json.load(open("/var/tmp/ship_pack/ship_meta.json")); cx,cz=-134,256
for p in m["ship_full_1"]: print("structure load cw:%s %d %d %d" % (p["name"], cx+p["off"][0], m["yw"]+p["off"][1], cz+p["off"][2]))
PY
SETTLE=12 bash $T/pieces_job.sh live /var/tmp/ship_cmp_live.txt cmp report | tail -1; cp /var/tmp/cmp_live.txt /var/tmp/cmp_ship_live.txt
say "LIVE ATTRACTIONS FINISHED"
