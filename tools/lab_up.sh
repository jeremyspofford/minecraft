#!/bin/bash
# LAB server: a throwaway second server (default port 29132, screen 'bdstest', dir /var/tmp/mc-lab) running a COPY of a world, for testing builds without touching the live world.
# usage: [LABDIR=.. LABSES=.. LABPORT=..] lab_up.sh [source-world-dir]   (default source: backups/golden-city = the last live backup)
# Packs: the Claude Chat Bridge (tools/claude-chat-bridge-pack) + any pack dirs in tools/lab-extra-packs/*.
# A second lab (e.g. for building tests while the first runs a long job): LABDIR=/var/tmp/mc-lab2 LABSES=labtwo LABPORT=29142 lab_up.sh
B=/home/jeremy/mc-bedrock; LAB=${LABDIR:-/var/tmp/mc-lab}; SES=${LABSES:-bdstest}; PORT=${LABPORT:-29132}; SRC="${1:-$B/backups/golden-city}"
if screen -ls | grep -q "$SES"; then screen -S "$SES" -X stuff $'stop\r'; for i in $(seq 1 30); do screen -ls | grep -q "$SES" || break; sleep 1; done; fi
if [ ! -x "$LAB/bedrock_server" ]; then
    mkdir -p "$LAB"; tar -C "$B/server" --exclude=./worlds --exclude=./console.log --exclude=./console.prev.log --exclude=./Dedicated_Server.txt -cf - . | tar -C "$LAB" -xf -
    mkdir -p "$LAB/worlds"
fi
python3 - "$LAB/server.properties" "$PORT" <<'PYEOF'
import re, sys
p, port = sys.argv[1], sys.argv[2]; t = open(p).read()
for k, v in {"level-name": "lab", "server-port": port, "server-portv6": str(int(port) + 1), "server-udp-ports": port, "enable-lan-visibility": "false",
             "content-log-console-output-enabled": "true", "gamemode": "creative", "difficulty": "peaceful", "allow-list": "false", "server-name": "LAB (throwaway)"}.items():
    t = re.sub(r"(?m)^%s=.*$" % re.escape(k), f"{k}={v}", t)
open(p, "w").write(t)
PYEOF
rm -rf "$LAB/worlds/lab" "$LAB/behavior_packs/claude_chat_BP" "$LAB"/behavior_packs/cw_*
cp -a "$SRC" "$LAB/worlds/lab" || { echo "world copy failed"; exit 1; }
cp -r "$B/tools/claude-chat-bridge-pack" "$LAB/behavior_packs/claude_chat_BP"
printf '[ { "pack_id": "f9700c6e-eede-4438-9a93-b430320dd193", "version": [1, 0, 0] }' > "$LAB/worlds/lab/world_behavior_packs.json"
for d in "$B"/tools/lab-extra-packs/*/; do [ -d "$d" ] || continue
    n=$(basename "$d"); cp -r "$d" "$LAB/behavior_packs/$n"
    id=$(python3 -c "import json;m=json.load(open('$d/manifest.json'));print(m['header']['uuid'])"); ver=$(python3 -c "import json;m=json.load(open('$d/manifest.json'));print(json.dumps(m['header']['version']))")
    printf ', { "pack_id": "%s", "version": %s }' "$id" "$ver" >> "$LAB/worlds/lab/world_behavior_packs.json"
done
echo ' ]' >> "$LAB/worlds/lab/world_behavior_packs.json"
rm -f "$LAB/console.log"
screen -dmS "$SES" script -qfc "bash -c \"cd '$LAB' && LD_LIBRARY_PATH=. exec ./bedrock_server\"" "$LAB/console.log"
for i in $(seq 1 60); do ss -tln | grep -q ":$PORT " && break; sleep 1; done; sleep 6
sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$LAB/console.log" | tr -d '\r' | grep -a -E 'CLAUDE-BRIDGE|Level Name|Pack Stack|Server started' | sed -E 's/^\[[^]]*\] //' | cut -c1-120
echo "lab up: $(ss -tln | grep -c ":$PORT ") listener(s) on $PORT   (console: $LAB/console.log)"
