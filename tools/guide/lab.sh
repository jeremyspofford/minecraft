#!/bin/bash
# Lab server with the SAME packs as a live world, plus extra packs.   usage: lab.sh up <world-backup-dir> [<pack-dir> ...] | cmd "<command>" | log | down
# Port 29132, folder /var/tmp/mc-lab (deleted by `down`), screen 'bdstest'.  A pack given here replaces the live pack with the same uuid.
B=$HOME/mc-bedrock; LAB=/var/tmp/mc-lab; SES=bdstest; PORT=29132
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$LAB/console.log" | tr -d '\r'; }
stop() { screen -ls | grep -q "\.$SES" || return 0; screen -S $SES -X stuff $'stop\r'; for _ in $(seq 1 40); do screen -ls | grep -q "\.$SES" || return 0; sleep 1; done; return 1; }
case $1 in
  cmd) screen -S $SES -X stuff "$2"$'\r' ;;
  log) clean ;;
  down) stop && rm -rf "${LAB:?}" && echo "lab stopped and deleted" ;;
  up) shift; SRC=$1; shift; [ -f "$SRC/level.dat" ] || { echo "no world in $SRC"; exit 1; }; stop || exit 2; rm -rf "${LAB:?}"; mkdir -p "$LAB/worlds"
    tar -C "$B/server" --exclude=./worlds --exclude='./console*' --exclude=./Dedicated_Server.txt -cf - . | tar -C "$LAB" -xf -; cp -a "$SRC" "$LAB/worlds/lab"; cp "$B"/server/worlds/AtlantisMetro/world_*_packs.json "$LAB/worlds/lab/"
    python3 - "$LAB" "$PORT" "$@" <<'PY'
import json, os, re, shutil, sys
lab, port, packs = sys.argv[1], sys.argv[2], sys.argv[3:]; p = lab + "/server.properties"; t = open(p).read()
for k, v in {"level-name": "lab", "server-port": port, "server-portv6": str(int(port) + 1), "server-udp-ports": port, "enable-lan-visibility": "false", "content-log-console-output-enabled": "true", "server-name": "LAB"}.items(): t = re.sub(r"(?m)^%s=.*$" % re.escape(k), f"{k}={v}", t)
open(p, "w").write(t)
for d in packs:
    m = json.load(open(d + "/manifest.json")); h = m["header"]; kind = "resource" if any(x["type"] == "resources" for x in m["modules"]) else "behavior"; n = os.path.basename(d.rstrip("/"))
    root = f"{lab}/{kind}_packs"
    for o in os.listdir(root):                                                            # same uuid under another folder name: take it out
        try:
            if json.load(open(f"{root}/{o}/manifest.json"))["header"]["uuid"] == h["uuid"] and json.load(open(f"{root}/{o}/manifest.json"))["header"]["version"] == h["version"]: shutil.rmtree(f"{root}/{o}")
        except Exception: pass
    shutil.rmtree(f"{root}/{n}", ignore_errors=True); shutil.copytree(d, f"{root}/{n}")
    f = f"{lab}/worlds/lab/world_{kind}_packs.json"; L = [x for x in json.load(open(f)) if x["pack_id"] != h["uuid"]] + [{"pack_id": h["uuid"], "version": h["version"]}]; json.dump(L, open(f, "w")); print("  lab pack:", h["name"], h["version"])
PY
    grep -ql gametest "${@/%//manifest.json}" 2>/dev/null && python3 "$B/tools/frostfire/leveldat.py" "$LAB/worlds/lab/level.dat"        # simulated players need the Beta APIs experiment
    screen -dmS $SES script -qfc "bash -c \"cd '$LAB' && LD_LIBRARY_PATH=. exec ./bedrock_server\"" "$LAB/console.log"
    for _ in $(seq 1 60); do clean 2>/dev/null | grep -q "Server started" && break; sleep 1; done; sleep 4; clean | grep -aiE "Server started|error|ready" | cut -c1-160 | tail -25 ;;
  *) sed -n 2,3p "$0" ;;
esac
