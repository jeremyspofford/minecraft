#!/bin/bash
# Install or refresh behaviour/resource packs on a live server in ONE restart.   usage: install_live.sh <metro|kid> <pack-dir> [<pack-dir> ...]
# Refuses while somebody is online or a backup is running, saves the old pack lists and folders, checks the log afterwards and puts everything back if the server or a pack fails.
set -u; case $1 in metro) B=$HOME/mc-bedrock; R=$B/restore.sh; W=$B/server/worlds/AtlantisMetro ;; kid) B=$HOME/mc-kid; R=$B/kid.sh; W=$B/server/worlds/KidWorld ;; *) sed -n 2,3p "$0"; exit 1 ;; esac
S=$B/server; L=$S/console.log; shift; say() { echo "[$(date +%T)] $*"; }; clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
trap '"$R" status | grep -q "^running" || { say "server was not running - starting it"; "$R" start; }' EXIT
for p in "$@"; do [ -f "$p/manifest.json" ] || { say "no manifest in $p"; exit 1; }; done
n0=$(clean | grep -a -c "players online"); "$R" cmd list >/dev/null; sleep 3; [ "$(clean | grep -a -c "players online")" -gt "$n0" ] || { say "server did not answer"; exit 2; }
clean | grep -a "players online" | tail -1 | grep -q "There are 0/" || { say "somebody is online - nothing changed"; exit 2; }
SAVE=$B/backups/packs-before-$(date +%Y%m%d-%H%M%S); mkdir -p "$SAVE"; cp "$W"/world_*_packs.json "$SAVE/"
"$R" stop || { say "stop failed, nothing changed"; exit 3; }
for p in "$@"; do
    n=$(basename "$p"); k=$(python3 -c "import json,sys;print('resource_packs' if any(m['type']=='resources' for m in json.load(open(sys.argv[1]))['modules']) else 'behavior_packs')" "$p/manifest.json")
    [ -d "$S/$k/$n" ] && mkdir -p "$SAVE/$k" && cp -a "$S/$k/$n" "$SAVE/$k/"
    rm -rf "${S:?}/$k/$n"; cp -r "$p" "$S/$k/$n"
    python3 - "$W/world_${k%s}s.json" "$p/manifest.json" <<'PY'
import json, sys
p, h = sys.argv[1], json.load(open(sys.argv[2]))["header"]; d = json.load(open(p)); hit = [x for x in d if x["pack_id"] == h["uuid"]]
for x in hit: x["version"] = h["version"]
if not hit: d.append({"pack_id": h["uuid"], "version": h["version"]})
json.dump(d, open(p, "w"), indent=2); print("  registered", h["name"], h["version"])
PY
done
"$R" start; rc=$?; sleep 12; bad=$(clean | grep -a -E "\[FUN\]|fun_blocks|castle" | grep -a -i -c "error")
if [ $rc -ne 0 ] || ! "$R" status | grep -q "^running" || [ "$bad" -gt 0 ] || ! clean | grep -a -q "Server started"; then
    clean | grep -a -i error | tail -8; say "FAILED - putting the old packs back"; "$R" stop; cp "$SAVE"/world_*_packs.json "$W/"
    for k in behavior_packs resource_packs; do [ -d "$SAVE/$k" ] && for d in "$SAVE/$k"/*; do rm -rf "${S:?}/$k/$(basename "$d")"; cp -a "$d" "$S/$k/"; done; done; "$R" start; exit 8
fi
clean | grep -a -i -E "\[FUN\]|error" | tail -6; say "OK (old packs: $SAVE)"
