#!/bin/bash
# Rebuild roads+rails v2.  usage: roads2_run.sh <lab|live> <restore|roads|both>
# Per tile: temporary ticking area (+-16 margin) -> scriptevent -> wait for the per-tile 'done' line -> remove the ticking area.
# `restore` (all tiles) must finish BEFORE `roads` starts: new embankments reach across tile borders.
B=/home/jeremy/mc-bedrock; target=$1; phase=${2:-both}
if [ "$target" = lab ]; then L=/var/tmp/mc-lab/console.log; send() { screen -S bdstest -X stuff "$1"$'\r'; sleep 1; }
else L=$B/server/console.log; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }; fi
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
python3 -I $B/tools/roads2_tiles.py $B/tools/roads_old.bin $B/tools/roads2.bin > /var/tmp/roads2_tiles.txt
total=$(wc -l < /var/tmp/roads2_tiles.txt); echo "[$(date +%T)] $target: $total tiles"
for job in restore roads; do
    [ "$phase" = both ] || [ "$phase" = "$job" ] || continue
    TAG=$(echo $job | tr a-z A-Z); n=0; fails=0
    while read -r x1 z1 x2 z2; do
        n=$((n + 1))
        send "tickingarea add $((x1-16)) 0 $((z1-16)) $((x2+16)) 200 $((z2+16)) rr true"; sleep 13
        send "scriptevent claude:$job $x1 $z1 $x2 $z2"
        ok=0; for i in $(seq 1 400); do clean | grep -a -q "$TAG\] done $x1 $z1 $x2 $z2" && { ok=1; break; }; sleep 1; done
        send "tickingarea remove rr"
        [ "$ok" = 1 ] || { fails=$((fails + 1)); echo "[$(date +%T)] $job tile $n/$total ($x1,$z1) NOT FINISHED"; }
    done < /var/tmp/roads2_tiles.txt
    echo "[$(date +%T)] $job pass done: $((total - fails))/$total ok"
done
echo FINISHED
