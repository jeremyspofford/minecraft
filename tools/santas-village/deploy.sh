#!/usr/bin/env bash
set -Eeuo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
metro="$(cd "$here/../.." && pwd)"
kid="$(cd "$metro/../mc-kid" && pwd)"
stamp="$(date +%Y%m%d-%H%M%S)"
pre="before-santas-village-and-tnt-$stamp"
post="santas-village-and-tnt-$stamp"

# Confirm both actual console sockets before touching the running worlds.
if ! screen -S mcbedrock -Q windows >/dev/null || ! screen -S mckid -Q windows >/dev/null; then
    echo "Both live Minecraft screen sessions must be reachable from the terminal running this command." >&2
    exit 1
fi
work="$(mktemp -d "$here/deploy.XXXXXXXX")"
for path in "$here"/boom-packs/{boom_tnt_BP,boom_tnt_RP,boom_layer_BP} "$here/santas_village_BP"; do
    test -s "$path/manifest.json"
done

install_world() (
    set -Eeuo pipefail
    root="$1"
    manager="$2"
    level="$3"
    session="$4"
    log="$root/server/console.log"
    world="$root/server/worlds/$level"
    rollback="$work/$level"
    mkdir "$rollback"
    paths=(behavior_packs/boom_tnt_BP resource_packs/boom_tnt_RP)
    if [[ "$level" == KidWorld ]]; then
        paths+=(behavior_packs/boom_layer_BP)
    else
        paths+=(behavior_packs/santas_village_BP)
    fi

    # An error after stopping restores the original packs and the pre-install world.
    armed=0
    on_exit() {
        local status=$?
        if (( status != 0 && armed == 1 )); then
            echo "Deployment failed for $level. Restoring $pre." >&2
            set +e
            if "$manager" stop; then
                local path
                for path in "${paths[@]}"; do
                    rm -rf -- "$root/server/$path"
                    if [[ -d "$rollback/$path" ]]; then
                        cp -a -- "$rollback/$path" "$root/server/$path" || exit 1
                    fi
                done
                "$manager" restore "$pre"
            fi
        fi
        exit "$status"
    }
    trap on_exit EXIT
    for path in "${paths[@]}"; do
        if [[ -d "$root/server/$path" ]]; then
            mkdir -p "$rollback/$(dirname "$path")"
            cp -a -- "$root/server/$path" "$rollback/$path"
        fi
    done
    "$manager" cmd "say Server restarting shortly for a world backup and new TNT blocks."
    "$manager" stop
    "$manager" backup "$pre" "World before Santa's Village and the Boom TNT expansion" || {
        "$manager" start
        exit 1
    }
    armed=1

    python3 - "$here" "$root/server" "$world" "${paths[@]}" <<'PY'
import json
from pathlib import Path
import shutil
import sys

here, server, world = map(Path, sys.argv[1:4])
for path in map(Path, sys.argv[4:]):
    src = (here if path.name == "santas_village_BP" else here / "boom-packs") / path.name
    dest = server / path
    manifest = json.loads((src / "manifest.json").read_text())["header"]
    registration = world / f"world_{'behavior' if path.parts[0] == 'behavior_packs' else 'resource'}_packs.json"
    packs = json.loads(registration.read_text())
    entry = {"pack_id": manifest["uuid"], "version": manifest["version"]}
    for i, pack in enumerate(packs):
        if pack["pack_id"] == entry["pack_id"]:
            packs[i] = entry
            break
    else:
        packs.append(entry)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest)
    tmp = registration.with_suffix(".tmp")
    tmp.write_text(json.dumps(packs, indent=2) + "\n")
    tmp.replace(registration)
PY

    "$manager" start
    grep -aE 'Pack Stack.*Boom TNT.*1\.1\.0' "$log"
    if grep -aiE '\[(Scripting|Blocks|Recipes|Json|Texture)\] (error|\(error\)).*(boom|santas)' "$log"; then
        return 1
    fi

    if [[ "$level" == AtlantisMetro ]]; then
        grep -aE 'Pack Stack.*Santa.s Village' "$log"
        local offset
        offset="$(wc -c < "$log")"
        python3 "$metro/tools/mc_feed.py" "$session" "$here/place.txt" 0.4
        local output
        output="$(tail -c "+$((offset + 1))" "$log")"
        printf '%s\n' "$output"
        [[ "$(grep -aci 'loaded a structure of name santas:' <<<"$output")" -eq 6 ]]
        grep -aiE "\[CLAUDE-SIGN\] done Santa.s Village" <<<"$output"
        grep -ai 'successfully found the block' <<<"$output"
    fi
    "$manager" backup "$post" "Verified deployment of Boom TNT expansion and AtlantisMetro Santa's Village"
    test -s "$root/backups/named/$post/level.dat"
    test -s "$root/backups/named/$post/db/CURRENT"
    armed=0
)

install_world "$metro" "$metro/restore.sh" AtlantisMetro mcbedrock
install_world "$kid" "$kid/kid.sh" KidWorld mckid
printf '\nPost-deployment backup on both servers: %s\n' "$post"
python3 - "$metro/WORLD_ATLAS.md" <<'PYATLAS'
from pathlib import Path
import sys

atlas = Path(sys.argv[1])
text = atlas.read_text()
row = "| Santa's Village | Southwest waterfront, x -384..-289 z 300..395 | `/tp @s -336 64 305` |"
if row not in text:
    text = text.replace("\n## Getting around", "\n" + row + "\n\n## Getting around")
    atlas.write_text(text)
PYATLAS
printf "Santa's Village: /tp @s -336 64 305\n"
