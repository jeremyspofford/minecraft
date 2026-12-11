#!/bin/bash
# usage: scan_lab.sh <lab|live> x1 y1 z1 x2 y2 z2   -> prints the scan layers (one row per z) and the legend
B=/home/jeremy/mc-bedrock; if [ "$1" = lab ]; then L=/var/tmp/mc-lab/console.log; send() { screen -S bdstest -X stuff "$1"$'\r'; sleep 1; }; else L=$B/server/console.log; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }; fi
shift; clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
send "tickingarea add $(( $1 - 8 )) 0 $(( $3 - 8 )) $(( $4 + 8 )) 300 $(( $6 + 8 )) scl true"; sleep 20
n0=$(clean | grep -a -c "CLAUDE-SCAN\] done"); send "scriptevent claude:scan $*"
for i in $(seq 1 120); do [ $(clean | grep -a -c "CLAUDE-SCAN\] done") -gt $n0 ] && break; sleep 1; done
send "tickingarea remove scl"
clean | grep -a "CLAUDE-SCAN\]" | tail -$(( $5 - $2 + 3 )) | sed -E 's/^.*CLAUDE-SCAN\] //'
