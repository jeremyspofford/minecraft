#!/bin/bash
# Build the world heightfield on the LIVE server tile by tile (64x64): load chunks -> place -> wait for the completion marker -> unload.
S=/tmp/claude-1000/-home-jeremy/8b9da823-e357-4526-96e8-3f699da6e378/scratchpad
R=/home/jeremy/mc-bedrock/restore.sh; LOG=/home/jeremy/mc-bedrock/server/console.log
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$LOG" | tr -d '\r'; }
python3 -I - "$S/terrain_e.bin" > "$S/terrain_tiles.txt" <<'EOF'
import sys
raw = open(sys.argv[1], "rb").read()
E = lambda x, z: (raw[(x + 288) * 448 + (z + 224)] + 128) % 256 - 128
for tz in range(-224, 224, 64):
    for tx in range(-288, 272, 64):
        x2, z2 = min(tx + 63, 271), min(tz + 63, 223)
        if any(E(x, z) != 0 for x in range(tx, x2 + 1) for z in range(tz, z2 + 1)):
            print(tx, tz, x2, z2)
EOF
total=$(wc -l < "$S/terrain_tiles.txt"); n=0; fails=0
echo "[$(date +%T)] $total tiles to build"
while read -r x1 z1 x2 z2; do
    n=$((n + 1))
    "$R" cmd "tickingarea add $((x1-16)) 0 $((z1-16)) $((x2+16)) 200 $((z2+16)) tt true" >/dev/null; sleep 14
    t0=$(date +%s)
    "$R" cmd "scriptevent claude:terrain $x1 $z1 $x2 $z2" >/dev/null
    ok=0
    for i in $(seq 1 400); do clean | grep -a -q "TERRAIN\] done $x1 $z1 $x2 $z2" && { ok=1; break; }; sleep 1; done
    "$R" cmd "tickingarea remove tt" >/dev/null; sleep 1
    if [ "$ok" = 1 ]; then echo "[$(date +%T)] tile $n/$total ($x1,$z1..$x2,$z2) ok in $(( $(date +%s) - t0 ))s"
    else fails=$((fails + 1)); echo "[$(date +%T)] tile $n/$total ($x1,$z1..$x2,$z2) NOT FINISHED"; fi
done < "$S/terrain_tiles.txt"
echo "[$(date +%T)] DONE: $((total - fails))/$total tiles built, $fails failed"
