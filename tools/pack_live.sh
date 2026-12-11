#!/bin/bash
# Add or remove a (data-only) behavior pack on the LIVE world, with in-game warning, backup, verification and rollback. Always leaves the server running.
#   pack_live.sh add <pack-dir-containing-manifest.json>      pack_live.sh remove <pack-folder-name-in-server/behavior_packs>
B=/home/jeremy/mc-bedrock; R="$B/restore.sh"; SRV="$B/server"; W="$SRV/worlds/AtlantisMetro"; JSON="$W/world_behavior_packs.json"; LOG="$SRV/console.log"
H=/var/tmp/live-console.txt
say()     { echo "[$(date +%T)] $*"; }
running() { "$R" status | grep -q '^running'; }
trap 'running || { say "[safety] server was not running - starting it"; "$R" start; }' EXIT
mode="$1"; arg="$2"
[ -n "$mode" ] && [ -n "$arg" ] || { echo "usage: pack_live.sh add <dir> | remove <name>"; exit 1; }

"$R" cmd list >/dev/null 2>&1; sleep 3; screen -S mcbedrock -X hardcopy -h "$H" 2>/dev/null
n=$(grep -a -E 'There are [0-9]+/[0-9]+ players online' "$H" | tail -1 | sed -E 's/.*There are ([0-9]+)\/.*/\1/')
say "players online: ${n:-unknown}"
if [ "${n:-0}" != "0" ]; then "$R" cmd "say Restarting in 20 seconds (city construction). Rejoin in about a minute." >/dev/null; sleep 20; fi
"$R" stop || { say "ERROR: stop failed; nothing changed"; exit 3; }
ts=$(date +%Y%m%d-%H%M%S); cp "$JSON" "/var/tmp/world_behavior_packs.$ts.json"
tar czf "$B/backups/pre-pack-$mode-$ts.tar.gz" -C "$SRV" worlds/AtlantisMetro/world_behavior_packs.json 2>/dev/null || { say "ERROR: backup failed"; exit 4; }

if [ "$mode" = add ]; then
    name=$(basename "$arg"); [ -f "$arg/manifest.json" ] || { say "ERROR: no manifest in $arg"; exit 1; }
    [ -e "$SRV/behavior_packs/$name" ] && { say "ERROR: $name already installed"; exit 5; }
    cp -r "$arg" "$SRV/behavior_packs/$name"
    python3 - "$JSON" "$arg/manifest.json" <<'EOF' || { say "ERROR: registration failed"; rm -rf "$SRV/behavior_packs/$name"; exit 6; }
import json, sys
p, m = sys.argv[1], json.load(open(sys.argv[2]))
d = json.load(open(p)); pid = m["header"]["uuid"]
if not any(x.get("pack_id") == pid for x in d): d.append({"pack_id": pid, "version": m["header"]["version"]})
json.dump(d, open(p, "w"), indent=2); open(p, "a").write("\n"); print("registered", pid[:8])
EOF
else
    name="$arg"; mf="$SRV/behavior_packs/$name/manifest.json"; [ -f "$mf" ] || { say "ERROR: $name not installed"; exit 5; }
    python3 - "$JSON" "$mf" <<'EOF'
import json, sys
p, m = sys.argv[1], json.load(open(sys.argv[2])); pid = m["header"]["uuid"]
d = [x for x in json.load(open(p)) if x.get("pack_id") != pid]
json.dump(d, open(p, "w"), indent=2); open(p, "a").write("\n"); print("unregistered", pid[:8])
EOF
    mv "$SRV/behavior_packs/$name" "$B/backups/$name.removed-$ts"
fi
say "starting server"; "$R" start; rc=$?; sleep 5
clean=$(sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$LOG" | tr -d '\r')
okbridge=$(echo "$clean" | grep -a -c 'CLAUDE-BRIDGE\] ready')
if [ "$mode" = add ]; then okpack=$(echo "$clean" | grep -a 'Pack Stack' | grep -a -c "behavior_packs/$name"); else okpack=1; fi
say "verify: start_rc=$rc bridge=$okbridge pack_listed=$okpack"
if [ "$rc" -ne 0 ] || [ "$okbridge" -lt 1 ] || [ "$okpack" -lt 1 ]; then
    say "VERIFY FAILED -> rolling back"; "$R" stop
    cp "/var/tmp/world_behavior_packs.$ts.json" "$JSON"
    if [ "$mode" = add ]; then rm -rf "$SRV/behavior_packs/$name"; else mv "$B/backups/$name.removed-$ts" "$SRV/behavior_packs/$name"; fi
    "$R" start; say "ROLLED BACK"; exit 8
fi
say "SUCCESS: pack $mode $name done"
