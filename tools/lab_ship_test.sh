#!/bin/bash
# Lab test of the ship: place at the harbor berth, sail for $1 seconds (default 40), freeze, compare every block of the ship with its structure at the final pose.
L=/var/tmp/mc-lab/console.log; send() { screen -S bdstest -X stuff "$1"$'\r'; sleep 1; }; clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
T=${1:-40}
send "tickingarea add -190 0 200 -80 100 320 shiplab true"; sleep 45
send "scriptevent claude:ship force on"; send "scriptevent claude:ship place harbor"; sleep 3
send "scriptevent claude:ship go"; sleep $T
send "scriptevent claude:ship speed 100000"; sleep 4; send "scriptevent claude:ship status"; sleep 1
ST=$(clean | grep -a "CLAUDE-SHIP\] ship at" | tail -1); echo "$ST" | cut -c1-220
read X Z O <<< $(echo "$ST" | sed -E 's/.*ship at (-?[0-9]+),(-?[0-9]+) o=([0-9]).*/\1 \2 \3/')
python3 - "$X" "$Z" "$O" <<'PY' > /var/tmp/ship_cmp_cmds.txt
import json, sys
m=json.load(open("/var/tmp/ship_pack/ship_meta.json")); cx,cz,o=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
for p in m["ship_full_"+o]: print("structure load cw:%s %d %d %d" % (p["name"], cx+p["off"][0], m["yw"]+p["off"][1], cz+p["off"][2]))
PY
clean | grep -a "avg load time" | tail -2 | cut -c1-160
send "tickingarea add $((X-60)) 0 $((Z-60)) $((X+60)) 100 $((Z+60)) shipnow true"; sleep 35
while read -r a b name x y z; do send "scriptevent claude:cmp $name $x $y $z"; sleep 9; clean | grep -a "CLAUDE-CMP" | tail -1 | cut -c1-300; done < /var/tmp/ship_cmp_cmds.txt
