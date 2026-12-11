#!/bin/bash
# Build roads + rails on the LIVE server tile by tile (only tiles that contain road columns).
S=/tmp/claude-1000/-home-jeremy/8b9da823-e357-4526-96e8-3f699da6e378/scratchpad
R=/home/jeremy/mc-bedrock/restore.sh; LOG=/home/jeremy/mc-bedrock/server/console.log
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$LOG" | tr -d '\r'; }
python3 -I "$S/roads_tiles.py" "$S/roads.bin" > "$S/roads_tiles.txt"
total=$(wc -l < "$S/roads_tiles.txt"); n=0; fails=0
echo "[$(date +%T)] $total tiles to build"
while read -r x1 z1 x2 z2; do
    n=$((n + 1))
    "$R" cmd "tickingarea add $((x1-16)) 0 $((z1-16)) $((x2+16)) 200 $((z2+16)) tt true" >/dev/null; sleep 14
    t0=$(date +%s)
    "$R" cmd "scriptevent claude:roads $x1 $z1 $x2 $z2" >/dev/null
    ok=0
    for i in $(seq 1 400); do clean | grep -a -q "ROADS\] done $x1 $z1 $x2 $z2" && { ok=1; break; }; sleep 1; done
    "$R" cmd "tickingarea remove tt" >/dev/null; sleep 1
    if [ "$ok" = 1 ]; then echo "[$(date +%T)] tile $n/$total ($x1,$z1..$x2,$z2) ok in $(( $(date +%s) - t0 ))s"
    else fails=$((fails + 1)); echo "[$(date +%T)] tile $n/$total ($x1,$z1..$x2,$z2) NOT FINISHED"; fi
done < "$S/roads_tiles.txt"
echo "[$(date +%T)] DONE: $((total - fails))/$total tiles built, $fails failed"
