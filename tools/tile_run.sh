#!/bin/bash
# Run add-on jobs tile by tile.  usage: tile_run.sh <lab|live> <tilefile: "x1 z1 x2 z2" per line> <job>[,<job>...] [margin]
# For each job (in order) and each tile: temporary ticking area (+-margin) -> scriptevent claude:<job> x1 z1 x2 z2 -> wait for '<JOB>] done x1 z1 x2 z2' -> remove ticking area.
B=/home/jeremy/mc-bedrock; target=$1; tiles=$2; jobs=$3; M=${4:-16}
if [ "$target" = lab ]; then L=/var/tmp/mc-lab/console.log; send() { screen -S bdstest -X stuff "$1"$'\r'; sleep 1; }
else L=$B/server/console.log; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }; fi
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
total=$(wc -l < "$tiles"); echo "[$(date +%T)] $target: $total tiles, jobs: $jobs"
for jobspec in ${jobs//,/ }; do
    job=${jobspec%%:*}; extra=""; [ "$jobspec" != "$job" ] && extra=${jobspec#*:}      # e.g. roads:metro -> scriptevent claude:roads x1 z1 x2 z2 metro
    TAG=$(echo $job | tr a-z A-Z); n=0; fails=0; t0=$(date +%s)
    while read -r x1 z1 x2 z2; do
        n=$((n + 1))
        send "tickingarea add $((x1-M)) 0 $((z1-M)) $((x2+M)) 300 $((z2+M)) tr true"; sleep 13
        b4=$(clean | grep -a -c "$TAG\] done $x1 $z1 $x2 $z2")        # count old result lines so a previous run's line is never mistaken for this one
        send "scriptevent claude:$job $x1 $z1 $x2 $z2 $extra"
        ok=0; for i in $(seq 1 600); do [ "$(clean | grep -a -c "$TAG\] done $x1 $z1 $x2 $z2")" -gt "$b4" ] && { ok=1; break; }; sleep 1; done
        send "tickingarea remove tr"
        [ "$ok" = 1 ] || { fails=$((fails + 1)); echo "[$(date +%T)] $job tile $n/$total ($x1,$z1) NOT FINISHED"; }
        [ $((n % 10)) = 0 ] && echo "[$(date +%T)] $job $n/$total"
    done < "$tiles"
    echo "[$(date +%T)] $job pass done: $((total - fails))/$total ok in $(( $(date +%s) - t0 ))s"
done
echo FINISHED
