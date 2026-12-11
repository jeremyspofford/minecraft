#!/bin/bash
# Replace the live "Claude Chat Bridge" add-on (server/behavior_packs/claude_chat_BP) with tools/claude-chat-bridge-pack, with in-game warning, backup, verification and rollback.
# usage: addon_update_live.sh <label>      (label names the backup dir: backups/claude_chat_BP.before-<label>)
B=/home/jeremy/mc-bedrock; R="$B/restore.sh"; SRV="$B/server"; LOG="$SRV/console.log"; H=/var/tmp/live-console.txt
label=${1:?label}; BK="$B/backups/claude_chat_BP.before-$label"
say() { echo "[$(date +%T)] $*"; }
running() { "$R" status | grep -q '^running'; }
trap 'running || { say "[safety] server was not running - starting it"; "$R" start; }' EXIT
[ -e "$BK" ] && { say "backup $BK already exists - choose another label"; exit 1; }
"$R" cmd list >/dev/null 2>&1; sleep 3; screen -S mcbedrock -X hardcopy -h "$H" 2>/dev/null
n=$(grep -a -E 'There are [0-9]+/[0-9]+ players online' "$H" | tail -1 | sed -E 's/.*There are ([0-9]+)\/.*/\1/')
say "players online: ${n:-unknown}"
if [ "${n:-0}" != "0" ]; then "$R" cmd "say Restarting in 20 seconds (add-on update). Rejoin in about a minute." >/dev/null; sleep 20; fi
"$R" stop || { say "ERROR: stop failed; nothing changed"; exit 3; }
cp -a "$SRV/behavior_packs/claude_chat_BP" "$BK" || { say "ERROR: backup failed"; exit 4; }
rm -rf "$SRV/behavior_packs/claude_chat_BP"; cp -r "$B/tools/claude-chat-bridge-pack" "$SRV/behavior_packs/claude_chat_BP"
say "starting server"; "$R" start; rc=$?; sleep 6
"$R" cmd "scriptevent claude:hmap 0 0 8 8 4" >/dev/null; sleep 4
clean=$(sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$LOG" | tr -d '\r')
okbridge=$(echo "$clean" | grep -a -c 'CLAUDE-BRIDGE\] ready'); okhmap=$(echo "$clean" | grep -a -c 'CLAUDE-HMAP\] done 0 0 8 8')
say "verify: start_rc=$rc bridge=$okbridge hmap(new job)=$okhmap"
if [ "$rc" -ne 0 ] || [ "$okbridge" -lt 1 ] || [ "$okhmap" -lt 1 ]; then
    say "VERIFY FAILED -> rolling back"; "$R" stop; rm -rf "$SRV/behavior_packs/claude_chat_BP"; cp -a "$BK" "$SRV/behavior_packs/claude_chat_BP"; "$R" start; say "ROLLED BACK"; exit 8
fi
say "SUCCESS: add-on updated (backup: $BK)"
