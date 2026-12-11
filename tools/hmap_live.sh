#!/bin/bash
# Survey the real surface in the LAB server in 128x128 tiles. usage: hmap_lab.sh <x1> <z1> <x2> <z2> <step> <outfile>   (region corners multiple of 128 recommended)
# The lab console records [CLAUDE-HMAP] lines; they are copied to <outfile>.
L=/home/jeremy/mc-bedrock/server/console.log; x1=$1; z1=$2; x2=$3; z2=$4; st=$5; out=$6
lab() { /home/jeremy/mc-bedrock/restore.sh cmd "$1" >/dev/null; sleep 1; }
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
: > "$out"
for ((tz=z1; tz<z2; tz+=128)); do for ((tx=x1; tx<x2; tx+=128)); do
    ex=$((tx+127)); ez=$((tz+127))
    lab "tickingarea add $tx 0 $tz $ex 120 $ez hm true"; sleep 12
    lab "scriptevent claude:hmap $tx $tz $ex $ez $st"
    for i in $(seq 1 240); do clean | grep -a -q "HMAP\] done $tx $tz $ex $ez" && break; sleep 1; done
    lab "tickingarea remove hm"
    echo "tile $tx,$tz done $(date +%T)"
done; done
clean | grep -a 'CLAUDE-HMAP\] z=' | sed -E 's/^\[[^]]*\] \[Scripting\] //' > "$out"
echo "FINISHED $(wc -l < "$out") rows -> $out"
