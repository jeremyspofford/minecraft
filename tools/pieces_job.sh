#!/bin/bash
# Run a per-piece add-on job over placed pack structures.   usage: pieces_job.sh <lab|lab2|live> <place_cmds.txt> <cmp|wipe> [report|fix] [grep-filter]
# Per piece: temporary ticking area -> wait until chunks answer -> scriptevent claude:cmp -> record the [CLAUDE-CMP] line in /var/tmp/cmp_<target>.txt.
B=/home/jeremy/mc-bedrock; target=$1; cmds=$2; JOB=$3; mode=${4:-report}; filt=${5:-.}; TAG=$(echo $JOB | tr a-z A-Z); [ "$mode" = fix ] && F=fix || F=""
case $target in
  lab)  L=/var/tmp/mc-lab/console.log;  send() { screen -S bdstest  -X stuff "$1"$'\r'; sleep 1; } ;;
  lab2) L=/var/tmp/mc-lab2/console.log; send() { screen -S labtwo -X stuff "$1"$'\r'; sleep 1; } ;;
  ff)   L=/var/tmp/mc-lab-ff/console.log; send() { screen -S fflab -X stuff "$1"$'\r'; sleep 1; } ;;     # Frostfire lab (tools/frostfire/lab.sh)
  live) L=$B/server/console.log; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; } ;;
esac
OUT=/var/tmp/${JOB}_$target.txt; : > "$OUT"
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
n=0
while read -r a b name x y z; do
    echo "$name" | grep -q -E "$filt" || continue
    n=$((n + 1))
    for attempt in 1 2 3 4 5; do
        send "tickingarea add $((x - 8)) 0 $((z - 8)) $((x + 72)) 300 $((z + 72)) cc true"; sleep ${SETTLE:-6}
        for pt in "$((x + 1)) $((z + 1))" "$((x + 62)) $((z + 1))" "$((x + 1)) $((z + 62))" "$((x + 62)) $((z + 62))" "$((x + 32)) $((z + 32))"; do
            set -- $pt; ok=0
            for i in $(seq 1 90); do
                send "testforblock $1 64 $2 air"
                clean | tail -6 | grep -a -q -E "block at $1,64,$2|found the block at $1,64,$2" && { ok=1; break; }
            done
            [ "$ok" = 1 ] || echo "WARNING: chunk at $1,$2 never answered for $name"
        done
        sleep 3
        b4=$(clean | grep -a -c "CLAUDE-$TAG\] \(done\|error\)[^|]* $name $x $y $z")       # count existing result lines so an old one is never mistaken for this run
        send "scriptevent claude:$JOB $name $x $y $z $F"
        ok=0; for i in $(seq 1 400); do [ "$(clean | grep -a -c "CLAUDE-$TAG\] \(done\|error\)[^|]* $name $x $y $z")" -gt "$b4" ] && { ok=1; break; }; sleep 1; done
        send "tickingarea remove cc"
        if [ "$ok" = 1 ]; then clean | grep -a "CLAUDE-$TAG\] done $name $x $y $z" | tail -1 | sed -E "s/^.*CLAUDE-$TAG\\] done //" >> "$OUT"; else echo "NOT FINISHED: $name" | tee -a "$OUT"; fi
        [ "$JOB" = cmp ] || break
        clean | grep -a "CLAUDE-$TAG\] done $name $x $y $z" | tail -1 | grep -q 'unloaded=0 ' && break
        echo "retry $attempt: $name had unloaded cells"; sed -i '$ d' "$OUT"
    done
done < "$cmds"
echo "compared $n pieces -> $OUT"
