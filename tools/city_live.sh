#!/bin/bash
# Place the Metro Central tiles on the LIVE world. Needs the cw_city structure pack installed (tools/pack_live.sh add .../cw_city).
# Steps: world backup -> temporary ticking areas over the city -> `structure load` for every tile -> verify each load -> remove the ticking areas.
B=/home/jeremy/mc-bedrock; R="$B/restore.sh"; LOG="$B/server/console.log"; CMDS="$B/tools/lab-extra-packs/cw_city/place_cmds.txt"
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$LOG" | tr -d '\r'; }
say() { echo "[$(date +%T)] $*"; }
$R status | grep -q '^running' || { say "server not running"; exit 1; }
ts=$(date +%Y%m%d-%H%M%S)
$R backup >/dev/null 2>&1 && tar czf "$B/backups/world-before-city-$ts.tar.gz" -C "$B/backups" golden-city && say "backup: backups/world-before-city-$ts.tar.gz ($(du -h "$B/backups/world-before-city-$ts.tar.gz" | cut -f1))" || { say "backup FAILED - nothing placed"; exit 2; }
before=$(clean | grep -a -c 'Loaded a structure of name cw:metro')
$R cmd "tickingarea add -90 0 -82 -8 200 82 cityw true" >/dev/null; $R cmd "tickingarea add -7 0 -82 74 200 82 citye true" >/dev/null
say "ticking areas added, waiting for chunks"; sleep 35
n=0; total=$(grep -c . "$CMDS")
while read -r line; do
    [ -z "$line" ] && continue
    n=$((n + 1)); $R cmd "$line" >/dev/null; sleep 2
done < "$CMDS"
sleep 5
after=$(clean | grep -a -c 'Loaded a structure of name cw:metro'); loaded=$((after - before))
$R cmd "tickingarea remove cityw" >/dev/null; $R cmd "tickingarea remove citye" >/dev/null
say "tiles loaded: $loaded/$total"
[ "$loaded" -eq "$total" ] && say "CITY PLACED" || say "WARNING: some tiles did not load - check console"
