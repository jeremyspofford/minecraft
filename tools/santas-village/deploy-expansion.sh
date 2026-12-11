#!/usr/bin/env bash
set -Eeuo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
metro="$(cd "$here/../.." && pwd)"
manager="$metro/restore.sh"
srv="$metro/server"
world="$srv/worlds/AtlantisMetro"
log="$srv/console.log"
stamp="$(date +%Y%m%d-%H%M%S)"
pre="before-santas-island-$stamp"
post="santas-island-$stamp"
staged_bp="$here/santas_village_BP"
staged_rp="$here/santas_village_RP"
old="$srv/behavior_packs/santas_village_BP"
retired="$srv/behavior_packs/santas_village_BP_v1.0.0"
new="$srv/behavior_packs/santas_village_BP"
rp="$srv/resource_packs/santas_village_RP"
test ! -e "$retired"
test ! -e "$rp"
screen -S mcbedrock -Q windows >/dev/null
work="$(mktemp -d)"
python3 "$here/place-expansion.py" > "$work/commands.txt"

armed=0
on_exit() {
    local status=$?
    if (( status != 0 && armed )); then
        echo "Expansion failed. Restoring AtlantisMetro from $pre." >&2
        set +e
        if "$manager" stop; then
            if [[ -d "$retired" ]]; then
                rm -rf -- "$new"
                mv -- "$retired" "$old"
            fi
            rm -rf -- "$rp"
            "$manager" restore "$pre"
        fi
    fi
    rm -rf -- "$work"
    exit "$status"
}
trap on_exit EXIT

"$manager" cmd "say AtlantisMetro will restart briefly to build the Northern Lights Bridge and expand Santa's Village."
"$manager" stop
"$manager" backup "$pre" "Before reshaping Santa's Village and adding the Northern Lights Bridge" || {
    "$manager" start
    exit 1
}
armed=1
mv "$old" "$retired"
cp -a "$staged_bp" "$new"
cp -a "$staged_rp" "$rp"
python3 - "$world" "$new" "$rp" <<'PY'
import json
from pathlib import Path
import sys
world, bp, rp = map(Path, sys.argv[1:])
for kind, pack in (("behavior", bp), ("resource", rp)):
    header = json.loads((pack/"manifest.json").read_text())["header"]
    registry = world / f"world_{kind}_packs.json"
    packs = json.loads(registry.read_text())
    updated = {"pack_id": header["uuid"], "version": header["version"]}
    for i, entry in enumerate(packs):
        if entry["pack_id"] == updated["pack_id"]:
            packs[i] = updated
            break
    else:
        packs.append(updated)
    tmp = registry.with_suffix(".tmp")
    tmp.write_text(json.dumps(packs, indent=2) + "\n")
    tmp.replace(registry)
PY
"$manager" start
grep -aE 'Pack Stack.*Santa.s Village.*version: 1\.1\.0' "$log"
offset="$(wc -c < "$log")"
python3 "$metro/tools/mc_feed.py" mcbedrock "$work/commands.txt" 0.34
tail -c "+$((offset + 1))" "$log" | tr -d '\r' > "$work/placement.log"
grep -aE 'Loaded a structure of name santas:island_|Successfully found the block|Object successfully summoned|Found (Santa|Mrs|Rudolph|Comet|Dasher)|CLAUDE-SIGN.*done' "$work/placement.log"
[[ "$(grep -ac 'Loaded a structure of name santas:island_' "$work/placement.log")" -eq "$(wc -l < "$here/expansion-tiles.txt")" ]]
[[ "$(grep -ac 'Successfully found the block' "$work/placement.log")" -eq 4 ]]
[[ "$(grep -ac 'Object successfully summoned' "$work/placement.log")" -eq 8 ]]
grep -aF 'Found Santa Claus' "$work/placement.log"
grep -aF 'Found Mrs. Claus' "$work/placement.log"
grep -aE 'Found .*Rudolph' "$work/placement.log"
grep -aE 'CLAUDE-SIGN.*done Northern Lights Bridge' "$work/placement.log"
"$manager" backup "$post" "Complete Santa's Village with Northern Lights Bridge, residents and reindeer"
point="$metro/backups/named/$post"
test -s "$point/level.dat"
test -s "$point/db/CURRENT"
test -s "$point/db/$(cat "$point/db/CURRENT")"
armed=0
printf 'Final AtlantisMetro backup: %s\n' "$post"
