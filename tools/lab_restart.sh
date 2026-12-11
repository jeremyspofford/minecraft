#!/bin/bash
# Restart the LAB server keeping its current world, but refreshing the add-on from tools/claude-chat-bridge-pack (and lab-extra-packs).
B=/home/jeremy/mc-bedrock; LAB=${LABDIR:-/var/tmp/mc-lab}; SES=${LABSES:-bdstest}; PORT=${LABPORT:-29132}
if screen -ls | grep -q "$SES"; then screen -S "$SES" -X stuff $'stop\r'; for i in $(seq 1 60); do screen -ls | grep -q "$SES" || break; sleep 1; done; fi
rm -rf "$LAB/behavior_packs/claude_chat_BP"; cp -r "$B/tools/claude-chat-bridge-pack" "$LAB/behavior_packs/claude_chat_BP"
for d in "$B"/tools/lab-extra-packs/*/; do n=$(basename "$d"); [ -d "$LAB/behavior_packs/$n" ] && { rm -rf "$LAB/behavior_packs/$n"; cp -r "$d" "$LAB/behavior_packs/$n"; }; done
rm -f "$LAB/console.log"
screen -dmS "$SES" script -qfc "bash -c \"cd '$LAB' && LD_LIBRARY_PATH=. exec ./bedrock_server\"" "$LAB/console.log"
for i in $(seq 1 60); do ss -tln | grep -q ":$PORT " && break; sleep 1; done; sleep 6
sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$LAB/console.log" | tr -d '\r' | grep -a -E 'CLAUDE-BRIDGE|Server started' | cut -c1-100
echo "lab restarted (world kept): $(ss -tln | grep -c ":$PORT ") listener"
