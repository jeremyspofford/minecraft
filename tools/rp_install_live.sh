#!/bin/bash
# Install (or refresh) a resource pack on the LIVE world and deploy the add-on (behaviour) pack in the same restart, with in-game warning, backups, verification and rollback.
# usage: rp_install_live.sh <label> <rp-dir>      the add-on = tools/claude-chat-bridge-pack (as in addon_update_live.sh); rp-dir must contain manifest.json (folder name = installed folder name)
B=/home/jeremy/mc-bedrock; R="$B/restore.sh"; SRV="$B/server"; W="$SRV/worlds/AtlantisMetro"; JSON="$W/world_resource_packs.json"; LOG="$SRV/console.log"; H=/var/tmp/live-console.txt
label=${1:?label}; rp=${2:?rp dir}; name=$(basename "$rp"); BK="$B/backups/claude_chat_BP.before-$label"
say() { echo "[$(date +%T)] $*"; }
running() { "$R" status | grep -q '^running'; }
trap 'running || { say "[safety] server was not running - starting it"; "$R" start; }' EXIT
[ -f "$rp/manifest.json" ] || { say "no manifest in $rp"; exit 1; }
[ -e "$BK" ] && { say "backup $BK already exists - choose another label"; exit 1; }
"$R" cmd list >/dev/null 2>&1; sleep 3; screen -S mcbedrock -X hardcopy -h "$H" 2>/dev/null
n=$(grep -a -E 'There are [0-9]+/[0-9]+ players online' "$H" | tail -1 | sed -E 's/.*There are ([0-9]+)\/.*/\1/'); say "players online: ${n:-unknown}"
if [ "${n:-0}" != "0" ]; then "$R" cmd "say Restarting in 20 seconds (adding the passenger trains). Rejoin in about a minute - the game will download a small resource pack." >/dev/null; sleep 20; fi
"$R" stop || { say "ERROR: stop failed; nothing changed"; exit 3; }
ts=$(date +%Y%m%d-%H%M%S); cp "$JSON" "/var/tmp/world_resource_packs.$ts.json"
cp -a "$SRV/behavior_packs/claude_chat_BP" "$BK" || { say "ERROR: backup failed"; exit 4; }
rm -rf "$SRV/resource_packs/$name"; cp -r "$rp" "$SRV/resource_packs/$name"
rm -rf "$SRV/behavior_packs/claude_chat_BP"; cp -r "$B/tools/claude-chat-bridge-pack" "$SRV/behavior_packs/claude_chat_BP"
python3 - "$JSON" "$rp/manifest.json" <<'PY' || { say "ERROR: registration failed"; exit 6; }
import json, sys
p, m = sys.argv[1], json.load(open(sys.argv[2])); pid = m["header"]["uuid"]
d = json.load(open(p))
hit = [x for x in d if x.get("pack_id") == pid]
if not hit: d.append({"pack_id": pid, "version": m["header"]["version"]})
else:
    for x in hit: x["version"] = m["header"]["version"]      # a new pack version makes clients re-download the pack
json.dump(d, open(p, "w"), indent=2); open(p, "a").write("\n"); print("registered", pid[:8])
PY
say "starting server"; "$R" start; rc=$?; sleep 8
clean=$(sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$LOG" | tr -d '\r')
okb=$(echo "$clean" | grep -a -c 'CLAUDE-BRIDGE\] ready'); okt=$(echo "$clean" | grep -a -c 'CLAUDE-TRAIN\] ready'); okp=$(grep -c "$(python3 -c "import json;print(json.load(open('$rp/manifest.json'))['header']['uuid'])")" "$JSON")   # resource packs are not listed in the server Pack Stack: check the registration
say "verify: start_rc=$rc bridge=$okb trains=$okt rp_listed=$okp"
echo "$clean" | grep -a -i -E "cw:train|cw_trains|trains.js|Error.*entit|entity.*error" | tail -8
if [ "$rc" -ne 0 ] || [ "$okb" -lt 1 ] || [ "$okt" -lt 1 ] || [ "$okp" -lt 1 ]; then
    say "VERIFY FAILED -> rolling back"; "$R" stop; cp "/var/tmp/world_resource_packs.$ts.json" "$JSON"; rm -rf "$SRV/resource_packs/$name" "$SRV/behavior_packs/claude_chat_BP"; cp -a "$BK" "$SRV/behavior_packs/claude_chat_BP"; "$R" start; say "ROLLED BACK"; exit 8
fi
say "SUCCESS: $name installed + add-on updated (backup: $BK)"
