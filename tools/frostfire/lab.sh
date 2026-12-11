#!/bin/bash
# Frostfire's own throwaway LAB server: a copy of the live server + a copy of a world backup + the Frostfire pack + the lab-only test pack (simulated players).
#   lab.sh up [world-dir]   (default: backups/named/before-frostfire-20261208)     lab.sh packs  (re-copy both packs and restart)
#   lab.sh cmd "<console command>" [wait-seconds]   (prints the console lines the command produced)       lab.sh log [N]       lab.sh down  (stop AND delete the lab)
# Rule (2026-11-22): one lab at a time, the job that starts it deletes it.  Never leave this running.
B=/home/jeremy/mc-bedrock; H=$B/tools/frostfire; LAB=/var/tmp/mc-lab-ff; SES=fflab; PORT=29172; LOG=$LAB/console.log
running() { screen -ls 2>/dev/null | grep -q "[0-9]\.$SES[[:space:]]"; }
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' | tr -d '\r'; }
stop() { if running; then screen -S "$SES" -p 0 -X stuff $'stop\r'; for i in $(seq 1 40); do running || break; sleep 1; done; running && screen -S "$SES" -X quit; fi; }
start() {
    rm -f "$LOG"; screen -dmS "$SES" script -qfc "bash -c \"cd '$LAB' && LD_LIBRARY_PATH=. exec ./bedrock_server\"" "$LOG"
    for i in $(seq 1 90); do grep -a -q 'Server started' "$LOG" 2>/dev/null && break; sleep 1; done; sleep 3
    clean < "$LOG" | grep -a -E 'Server started|\[FF|ERROR|rror\]' | grep -a -v -E 'Multiple manifests' | sed -E 's/^\[[^]]*\] //' | cut -c1-300 | head -40
}
packs() {
    for p in frostfire_BP:pack fftest_BP:testpack; do n=${p%%:*}; s=${p##*:}; rm -rf "$LAB/behavior_packs/$n"; cp -r "$H/$s" "$LAB/behavior_packs/$n"; done
    python3 - "$LAB/worlds/lab/world_behavior_packs.json" "$H/pack/manifest.json" "$H/testpack/manifest.json" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for mf in sys.argv[2:]:
    h = json.load(open(mf))["header"]; d = [x for x in d if x["pack_id"] != h["uuid"]] + [{"pack_id": h["uuid"], "version": h["version"]}]
json.dump(d, open(p, "w"), indent=1)
PY
}
case "$1" in
up) stop
    if [ ! -x "$LAB/bedrock_server" ]; then mkdir -p "$LAB"; tar -C "$B/server" --exclude=./worlds --exclude='./console*.log' --exclude=./Dedicated_Server.txt -cf - . | tar -C "$LAB" -xf -; mkdir -p "$LAB/worlds"; fi
    python3 - "$LAB/server.properties" "$PORT" <<'PY'
import re, sys
p, port = sys.argv[1], sys.argv[2]; t = open(p).read()
for k, v in {"level-name": "lab", "server-port": port, "server-portv6": str(int(port) + 1), "server-udp-ports": port, "enable-lan-visibility": "false",
             "content-log-console-output-enabled": "true", "allow-list": "false", "server-name": "FROSTFIRE LAB (throwaway)", "online-mode": "true"}.items():
    t = re.sub(r"(?m)^%s=.*$" % re.escape(k), f"{k}={v}", t)
open(p, "w").write(t)
PY
    rm -rf "$LAB/worlds/lab"; cp -a "${2:-$B/backups/named/before-frostfire-20261208}" "$LAB/worlds/lab" || exit 1
    python3 "$H/leveldat.py" "$LAB/worlds/lab/level.dat" || exit 1
    packs; start; echo "lab up: $(ss -tln | grep -c ":$PORT ") listener(s) on $PORT" ;;
packs) stop; packs; start ;;
cmd) n0=$(wc -c < "$LOG"); screen -S "$SES" -p 0 -X stuff "$2"$'\r'; sleep "${3:-1.5}"; tail -c +$((n0 + 1)) "$LOG" | clean | sed -E 's/^\[[^]]*\] //' | cut -c1-${COLS:-600} ;;
scan) shift; send() { screen -S "$SES" -p 0 -X stuff "$1"$'\r'; sleep 1; }
    send "tickingarea add $(( $1 - 8 )) 0 $(( $3 - 8 )) $(( $4 + 8 )) 300 $(( $6 + 8 )) scl true"; sleep ${SCANWAIT:-8}
    n0=$(clean < "$LOG" | grep -a -c "CLAUDE-SCAN\] done"); send "scriptevent claude:scan $*"
    for i in $(seq 1 120); do [ $(clean < "$LOG" | grep -a -c "CLAUDE-SCAN\] done") -gt $n0 ] && break; sleep 1; done
    send "tickingarea remove scl"
    clean < "$LOG" | grep -a "CLAUDE-SCAN\]" | tail -$(( $5 - $2 + 3 )) | sed -E 's/^.*CLAUDE-SCAN\] //' ;;
log) clean < "$LOG" | tail -n "${2:-30}" | cut -c1-400 ;;
down) stop; rm -rf "$LAB"; echo "lab stopped and deleted" ;;
*) echo "usage: lab.sh up|packs|cmd|log|down" ;;
esac
