#!/bin/bash
# Compare every placed pack structure with the world, block by block.   usage: cmp_all.sh <lab|lab2|live> <place_cmds.txt> [report|fix] [grep-filter]
# Per piece: temporary ticking area -> wait until chunks answer -> scriptevent claude:cmp -> record the [CLAUDE-CMP] line in /var/tmp/cmp_<target>.txt.
B=/home/jeremy/mc-bedrock; target=$1; cmds=$2; mode=${3:-report}; filt=${4:-.}; [ "$mode" = fix ] && F=fix || F=""
case $target in
  lab)  L=/var/tmp/mc-lab/console.log;  send() { screen -S bdstest  -X stuff "$1"$'\r'; sleep 1; } ;;
  lab2) L=/var/tmp/mc-lab2/console.log; send() { screen -S labtwo -X stuff "$1"$'\r'; sleep 1; } ;;
  live) L=$B/server/console.log; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; } ;;
esac
OUT=/var/tmp/cmp_$target.txt; : > "$OUT"
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
n=0
while read -r a b name x y z; do
    echo "$name" | grep -q -E "$filt" || continue
    n=$((n + 1))
    send "tickingarea add $((x - 8)) 0 $((z - 8)) $((x + 72)) 300 $((z + 72)) cc true"; sleep 6
    for pt in "$((x + 1)) $((z + 1))" "$((x + 62)) $((z + 1))" "$((x + 1)) $((z + 62))" "$((x + 62)) $((z + 62))" "$((x + 32)) $((z + 32))"; do
        set -- $pt; ok=0
        for i in $(seq 1 90); do
            send "testforblock $1 64 $2 air"
            clean | tail -6 | grep -a -q -E "block at $1,64,$2|found the block at $1,64,$2" && { ok=1; break; }
        done
        [ "$ok" = 1 ] || echo "WARNING: chunk at $1,$2 never answered for $name"
    done
    sleep 3
    send "scriptevent claude:cmp $name $x $y $z $F"
    ok=0; for i in $(seq 1 400); do clean | grep -a -q "CLAUDE-CMP\] \(done\|error\)[^|]* $name $x $y $z" && { ok=1; break; }; sleep 1; done
    send "tickingarea remove cc"
    if [ "$ok" = 1 ]; then clean | grep -a "CLAUDE-CMP\] done $name $x $y $z" | tail -1 | sed -E 's/^.*CLAUDE-CMP\] done //' >> "$OUT"; else echo "NOT FINISHED: $name" | tee -a "$OUT"; fi
done < "$cmds"
echo "compared $n pieces -> $OUT"
