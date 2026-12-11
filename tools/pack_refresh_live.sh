#!/bin/bash
# Replace the contents of an ALREADY registered data pack on the live server (same uuid), e.g. a regenerated cw_set. usage: pack_refresh_live.sh <pack-dir>   (folder name = installed folder name)
B=/home/jeremy/mc-bedrock; R="$B/restore.sh"; SRV="$B/server"; LOG="$SRV/console.log"; H=/var/tmp/live-console.txt
say() { echo "[$(date +%T)] $*"; }
running() { "$R" status | grep -q '^running'; }
trap 'running || { say "[safety] server was not running - starting it"; "$R" start; }' EXIT
arg="$1"; name=$(basename "$arg"); [ -f "$arg/manifest.json" ] && [ -d "$SRV/behavior_packs/$name" ] || { echo "usage: pack_refresh_live.sh <dir of an installed pack>"; exit 1; }
"$R" cmd list >/dev/null 2>&1; sleep 3; screen -S mcbedrock -X hardcopy -h "$H" 2>/dev/null
n=$(grep -a -E 'There are [0-9]+/[0-9]+ players online' "$H" | tail -1 | sed -E 's/.*There are ([0-9]+)\/.*/\1/'); say "players online: ${n:-unknown}"
if [ "${n:-0}" != "0" ]; then "$R" cmd "say Restarting in 20 seconds (updating the settlements pack). Rejoin in about a minute." >/dev/null; sleep 20; fi
"$R" stop || { say "ERROR: stop failed; nothing changed"; exit 3; }
rm -rf "$B/backups/$name.before-refresh"; mv "$SRV/behavior_packs/$name" "$B/backups/$name.before-refresh"; cp -r "$arg" "$SRV/behavior_packs/$name"
say "starting server"; "$R" start; rc=$?; sleep 6
clean=$(sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$LOG" | tr -d '\r')
okb=$(echo "$clean" | grep -a -c 'CLAUDE-BRIDGE\] ready'); okp=$(echo "$clean" | grep -a 'Pack Stack' | grep -a -c "behavior_packs/$name")
say "verify: start_rc=$rc bridge=$okb pack_listed=$okp"
if [ "$rc" -ne 0 ] || [ "$okb" -lt 1 ] || [ "$okp" -lt 1 ]; then
    say "VERIFY FAILED -> rolling back"; "$R" stop; rm -rf "$SRV/behavior_packs/$name"; mv "$B/backups/$name.before-refresh" "$SRV/behavior_packs/$name"; "$R" start; say "ROLLED BACK"; exit 8
fi
say "SUCCESS: $name refreshed"
