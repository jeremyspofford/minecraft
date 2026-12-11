#!/bin/bash
# Place the entrance signs on the live server.  usage: signs_live.sh <signs.txt> [grep-filter]     (needs the add-on with signs.js)   log /var/tmp/signs_live.log
B=/home/jeremy/mc-bedrock; L=$B/server/console.log; list=$1; filt=${2:-.}
send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
n=0
while IFS='|' read -r name x y z d mat l1 l2 l3 l4; do
    echo "$name" | grep -q -E "$filt" || continue
    n=$((n + 1)); cx=$x; cz=$z
    send "tickingarea add $((cx - 12)) 0 $((cz - 12)) $((cx + 12)) 300 $((cz + 12)) sg true"; sleep 9
    b4=$(clean | grep -a -c "CLAUDE-SIGN\] \(done\|FAILED\|ERROR\)")
    send "scriptevent claude:sign $x $y $z $d $mat $l1|$l2|$l3|$l4"
    for i in $(seq 1 40); do [ "$(clean | grep -a -c 'CLAUDE-SIGN\] \(done\|FAILED\|ERROR\)')" -gt "$b4" ] && break; sleep 1; done
    clean | grep -a "CLAUDE-SIGN\]" | tail -1 | sed -E 's/^.*CLAUDE-SIGN\] /  /'
    send "tickingarea remove sg"
done < "$list"
echo "signs processed: $n"
