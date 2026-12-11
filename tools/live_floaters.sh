#!/bin/bash
# Floating-block audit of a world box (read-only).  usage: live_floaters.sh x1 y1 z1 x2 y2 z2 [minSize]    (box <= 3M blocks; x/z span <= 160)
# Takes the live lock, loads the chunks with a temporary ticking area, runs claude:floaters, prints the component lines (largest first).
exec 9>/var/tmp/mc_live.lock; flock -w 10800 9 || { echo "could not get the live lock"; exit 9; }
B=/home/jeremy/mc-bedrock; L=$B/server/console.log
send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
x1=$1; y1=$2; z1=$3; x2=$4; y2=$5; z2=$6; ms=${7:-3}
n0=$(clean | grep -a -c "CLAUDE-FLOAT\] done"); mark=$(clean | wc -l)
send "tickingarea add $x1 0 $z1 $x2 0 $z2 flt true"; sleep 25
send "scriptevent claude:floaters $x1 $y1 $z1 $x2 $y2 $z2 $ms"
for i in $(seq 1 600); do [ $(clean | grep -a -c "CLAUDE-FLOAT\] done") -gt $n0 ] && break; sleep 1; done
send "tickingarea remove flt"
clean | tail -n +$mark | grep -a "CLAUDE-FLOAT\]" | sed -E 's/^.*CLAUDE-FLOAT\] //'
