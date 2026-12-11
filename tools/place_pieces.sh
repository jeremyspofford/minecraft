#!/bin/bash
# Place structure pieces one by one with a temporary ticking area. usage: place_pieces.sh <lab|lab2|live> <place_cmds.txt> [grep-filter]
# Each line: "structure load cw:<name> x y z" (a piece is at most 64x64 in x/z).
B=/home/jeremy/mc-bedrock; target=$1; cmds=$2; filt=${3:-.}
case $target in
  lab)  L=/var/tmp/mc-lab/console.log;  send() { screen -S bdstest  -X stuff "$1"$'\r'; sleep 1; } ;;
  lab2) L=/var/tmp/mc-lab2/console.log; send() { screen -S labtwo -X stuff "$1"$'\r'; sleep 1; } ;;
  ff)   L=/var/tmp/mc-lab-ff/console.log; send() { screen -S fflab -X stuff "$1"$'\r'; sleep 1; } ;;     # Frostfire lab (tools/frostfire/lab.sh)
  live) L=$B/server/console.log; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; } ;;
esac
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
n=0; fails=0
while read -r a b name x y z; do
    echo "$name" | grep -q -E "$filt" || continue
    n=$((n + 1)); before=$(clean | grep -a -c "Loaded a structure of name $name")
    send "tickingarea add $((x - 8)) 0 $((z - 8)) $((x + 72)) 300 $((z + 72)) pp true"; sleep 8
    # wait until chunks across the whole piece answer a block test (a fixed sleep silently skipped parts of some pieces on the live world)
    for pt in "$((x + 1)) $((z + 1))" "$((x + 62)) $((z + 1))" "$((x + 1)) $((z + 62))" "$((x + 62)) $((z + 62))" "$((x + 32)) $((z + 32))"; do
        set -- $pt; ok=0
        for i in $(seq 1 90); do
            send "testforblock $1 64 $2 air"
            clean | tail -6 | grep -a -q -E "block at $1,64,$2|found the block at $1,64,$2" && { ok=1; break; }
        done
        [ "$ok" = 1 ] || echo "WARNING: chunk at $1,$2 never answered for $name"
    done
    sleep 4
    send "structure load $name $x $y $z"; sleep 4
    after=$(clean | grep -a -c "Loaded a structure of name $name")
    send "tickingarea remove pp"
    [ "$after" -gt "$before" ] || { fails=$((fails + 1)); echo "NOT LOADED: $name at $x $y $z"; }
done < "$cmds"
echo "placed $((n - fails))/$n pieces"
