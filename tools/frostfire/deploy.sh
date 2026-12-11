#!/bin/bash
# Put the current tools/frostfire/pack on the LIVE server as frostfire_BP (same uuid and version), restart, and re-initialise the course.
#   usage: bash tools/live_lock.sh tools/frostfire/deploy.sh "<backup note>"
# Refuses with players online. World backup first; the old pack is kept as backups/frostfire_BP.<timestamp>.tar.gz. Always leaves the server running.
# Changed shell pieces (cw:ff_<i>_<j>) are NOT placed by this script: place_pieces.sh + pieces_job.sh ... cmp, then `scriptevent ff:init`.
B=/home/jeremy/mc-bedrock; R="$B/restore.sh"; SRV="$B/server"; LOG="$SRV/console.log"; SRC="$B/tools/frostfire/pack"; DST="$SRV/behavior_packs/frostfire_BP"; ts=$(date +%Y%m%d-%H%M%S)
say() { echo "[$(date +%T)] $*"; }
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$LOG" | tr -d '\r'; }
running() { "$R" status | grep -q '^running'; }
trap 'running || { say "[safety] server not running - starting it"; "$R" start; }' EXIT
[ -f "$SRC/manifest.json" ] && [ -d "$DST" ] || { say "pack source or installed pack missing"; exit 1; }
"$R" cmd list >/dev/null; sleep 2
n=$(clean | grep -a -E 'There are [0-9]+/[0-9]+ players online' | tail -1 | sed -E 's/.*There are ([0-9]+)\/.*/\1/')
[ "$n" = 0 ] || { say "players online: ${n:-unknown} -> not deploying"; exit 2; }
"$R" backup "before-frostfire-deploy-$ts" "${1:-Before a Frostfire pack update}" | tail -1
"$R" stop || { say "ERROR: stop failed, nothing changed"; exit 3; }
tar -C "$SRV/behavior_packs" -czf "$B/backups/frostfire_BP.$ts.tar.gz" frostfire_BP || { say "ERROR: could not save the old pack, nothing changed"; exit 4; }
mv "$DST" "/var/tmp/frostfire_BP.old.$ts" && cp -r "$SRC" "$DST"
say "starting"; "$R" start | tail -1; sleep 6
ready=$(clean | grep -a '\[FF\] ready' | tail -1 | sed -E 's/^.*\[FF\] //'); errs=$(clean | grep -a -c -E '\[Scripting\].*(Error|error)')
say "verify: ${ready:-NOT READY}, script errors: $errs"
if [ -z "$ready" ] || [ "$errs" != 0 ]; then
    say "VERIFY FAILED -> putting the old pack back"; "$R" stop; rm -rf "$DST"; mv "/var/tmp/frostfire_BP.old.$ts" "$DST"; "$R" start | tail -1; exit 8
fi
"$R" cmd "scriptevent ff:init" >/dev/null
for i in $(seq 1 60); do clean | grep -a -q '\[FF\] init done' && break; sleep 1; done
clean | grep -a '\[FF\]' | tail -6 | sed -E 's/^.*\[FF\] /  /'
clean | grep -a -q '\[FF\] init done' && say "SUCCESS" || { say "init did not finish - check the log"; exit 9; }
