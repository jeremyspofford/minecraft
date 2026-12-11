#!/bin/bash
# Build world/<World>.mcworld for the public repo from a fresh backup of the live world.
# Removes player records (Xbox IDs, inventories), replaces the names in local.env's MC_PUBLISH_RENAMES,
# bundles our own packs inside the world and leaves third-party packs out.
# usage: tools/publish/publish_world.sh [atlantis|kid]   (default atlantis; needs docker; does not touch the live world)
set -euo pipefail
B=$HOME/mc-bedrock; T=$B/tools/publish; [ -f "$B/local.env" ] && . "$B/local.env"
case "${1:-atlantis}" in
    atlantis) SRV_ROOT=$B; CTL=$B/restore.sh; WORLD=AtlantisMetro ;;
    kid)      SRV_ROOT=$HOME/mc-kid; CTL=$SRV_ROOT/kid.sh; WORLD=KidWorld ;;
    *) echo "usage: $0 [atlantis|kid]" >&2; exit 2 ;;
esac
NAME=publish-$(date +%F-%H%M); WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
"$CTL" backup "$NAME" "snapshot for the public world download" >/dev/null
cp -a "$SRV_ROOT/backups/named/$NAME" "$WORK/world"
renames=(); IFS=';' read -ra renames <<< "${MC_PUBLISH_RENAMES:-}"
docker run --rm -v "$WORK/world:/w" -v "$T/scrub.py:/scrub.py:ro" python:3.11 sh -c \
  "pip install -q 'cython<3' versioneer setuptools wheel 2>/dev/null && pip install -q --no-build-isolation 'amulet-leveldb==1.0.7' 2>/dev/null && python /scrub.py /w/db \"\$@\"" sh "${renames[@]}"
python3 - "$WORK/world" "$SRV_ROOT/server" <<'PY'
import json, glob, os, re, shutil, sys
W, SRV = sys.argv[1], sys.argv[2]
SKIP = ("TNT Destructive", "MoreTnt", "Immersive Aircraft", "CW city structures", "CW settlements", "Kid structures")  # third-party, or placement-only
for kind in ("behavior", "resource"):
    found = {}
    for m in glob.glob(f"{SRV}/{kind}_packs/*/manifest.json"):
        h = json.load(open(m))["header"]; found[(h["uuid"], tuple(h["version"]))] = (os.path.dirname(m), re.sub("§.", "", h["name"]))
    keep = []
    for e in json.load(open(f"{W}/world_{kind}_packs.json")):
        d, name = found.get((e["pack_id"], tuple(e["version"])), (None, "?"))
        if d and not any(s in name for s in SKIP):
            shutil.copytree(d, f"{W}/{kind}_packs/{os.path.basename(d)}"); keep.append(e); print("bundled", name)
    json.dump(keep, open(f"{W}/world_{kind}_packs.json", "w"), indent=2)
for f in glob.glob(W + "/*.before-*"): os.remove(f)
PY
mkdir -p "$B/world"; rm -f "$B/world/$WORLD.mcworld"
(cd "$WORK/world" && zip -qr -X "$B/world/$WORLD.mcworld" .)
echo "wrote world/$WORLD.mcworld ($(du -h "$B/world/$WORLD.mcworld" | cut -f1)) from backup $NAME"
