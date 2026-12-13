#!/bin/bash
# Build all new areas and join their pieces into ONE pack: out/areas_BP + out/areas_place_cmds.txt, then the Neon add-on, the map, the hub and the Guide.   usage: build_all.sh
cd "$HOME/mc-bedrock" || exit 1; export PYTHONPATH=tools/pylibs; A=tools/areas/out; rm -rf "$A/areas_BP"; mkdir -p "$A/areas_BP/structures/cw"; : > "$A/areas_place_cmds.txt"
for n in wall dungeon outpost vegas neoncity; do
    python3 tools/areas/${n}_build.py > "$A/$n.log" || { tail -5 "$A/$n.log"; exit 1; }
    echo "$n: $(grep -E '^(walk|lift|water|lava|bridge)' "$A/$n.log" | tr '\n' ' ' | cut -c1-260)"; cp "$A/${n}_BP"/structures/cw/* "$A/areas_BP/structures/cw/"; cat "$A/${n}_place_cmds.txt" >> "$A/areas_place_cmds.txt"
done
V=${AREAS_VERSION:-1,0,0}; echo "{\"format_version\":2,\"header\":{\"name\":\"New areas pieces\",\"description\":\"Great Wall, castle dungeon, Galaxy Outpost, Las Vegas and Neon City. Made locally.\",\"uuid\":\"71ce5b90-3a8f-4d26-9b47-e50f82d6c401\",\"version\":[$V],\"min_engine_version\":[1,21,0]},\"modules\":[{\"type\":\"data\",\"uuid\":\"71ce5b90-3a8f-4d26-9b47-e50f82d6c402\",\"version\":[$V]}]}" > "$A/areas_BP/manifest.json"
python3 tools/neon/neon_build.py; python3 tools/guide/world_map.py overlay $A/{wall,outpost,vegas,neoncity}_top.json; python3 tools/guide/world_map.py picture
python3 tools/guide/hub_build.py | grep -E "^walk|^blocks"; python3 tools/guide/guide_build.py; echo "$(wc -l < "$A/areas_place_cmds.txt") pieces, $(du -sh "$A/areas_BP" | cut -f1)"
