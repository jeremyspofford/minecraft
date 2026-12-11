#!/bin/bash
# Update one Bedrock server in place to the version in the zip, keeping worlds, settings and add-ons. Always leaves the server running.
# usage: bds_update.sh <base-dir> <control-script> <zip>     e.g.  bash tools/live_lock.sh tools/bds_update.sh ~/mc-bedrock ~/mc-bedrock/restore.sh /var/tmp/bds-update/zip/bedrock-server-X.zip ;  tools/bds_update.sh ~/mc-kid ~/mc-kid/kid.sh <zip>
# Zip: official Linux server from the "serverBedrockLinux" link of https://net-secondary.web.minecraft-services.net/api/v1.0/download/links (curl needs a browser User-Agent).
# Refuses with players online; makes a world backup and a rollback copy backups/server-program-<old>-<ts>.tar.gz; keeps server.properties, allowlist.json, permissions.json, worlds and add-ons; rolls back if the new version does not start.
# The version check below is pinned: change 1.26.70.3 to the new version first. Test the zip on a lab copy before the live run.
B=$1; R=$2; Z=$3; S=$B/server; ts=$(date +%Y%m%d-%H%M%S)
say() { echo "[$(date +%T)] $*"; }
running() { "$R" status | grep -q '^running'; }
trap 'running || { say "[safety] server not running - starting it"; "$R" start; }' EXIT
old=$(sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$S/console.log" | grep -a -o 'Version: [0-9.]*' | tail -1 | cut -d' ' -f2)
"$R" cmd list >/dev/null; sleep 2
n=$(sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$S/console.log" | tr -d '\r' | grep -a -E 'There are [0-9]+/[0-9]+ players online' | tail -1 | sed -E 's/.*There are ([0-9]+)\/.*/\1/')
[ "$n" = 0 ] || { say "players online: ${n:-unknown} -> not updating"; exit 2; }
"$R" backup "before-update-to-1.26.70-$ts" "World before the server update $old -> 1.26.70.3" | tail -1
"$R" stop || { say "ERROR: stop failed, nothing changed"; exit 3; }
RB="$B/backups/server-program-$old-$ts.tar.gz"
tar -C "$S" --exclude=./worlds --exclude='./console*.log' -czf "$RB" . || { say "ERROR: rollback copy failed, nothing changed"; exit 4; }
say "rollback copy: $RB ($(du -h "$RB" | cut -f1))"
unzip -o -q "$Z" -x server.properties allowlist.json permissions.json -d "$S" && chmod +x "$S/bedrock_server" || { say "ERROR: unzip failed -> rolling back"; tar -C "$S" -xzf "$RB"; exit 5; }
say "starting"; "$R" start | tail -1; sleep 6
log=$(sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$S/console.log" | tr -d '\r')
new=$(echo "$log" | grep -a -o 'Version: [0-9.]*' | tail -1 | cut -d' ' -f2); started=$(echo "$log" | grep -a -c 'Server started')
say "verify: version=$new started=$started packs=$(echo "$log" | grep -a -c 'Pack Stack') errors=$(echo "$log" | grep -a -c ERROR)"
if [ "$new" != "1.26.70.3" ] || [ "$started" -lt 1 ]; then
    say "VERIFY FAILED -> rolling back to $old"; "$R" stop; tar -C "$S" -xzf "$RB"; "$R" start | tail -1; exit 8
fi
say "SUCCESS: $old -> $new"
