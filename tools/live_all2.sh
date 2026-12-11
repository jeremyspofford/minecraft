#!/bin/bash
# Continuation of the live rebuild after the skirt pass: old corridors restored + new roads/rails, then skirt trees, then verification of the road data.
B=/home/jeremy/mc-bedrock; T=$B/tools
say() { echo "[$(date +%T)] $*"; }
while pgrep -f "[t]ile_run.sh live .*skirt_tiles.txt skirt 16" >/dev/null; do sleep 5; done
say "skirt pass finished"
say "restore old corridors + new roads/rails"; bash $T/tile_run.sh live $T/roads2_tiles.txt restore,roads 16 | tail -3
say "skirt trees"; bash $T/tile_run.sh live $T/skirt_tiles.txt skirttrees 16 | tail -3
say "verify roads"; bash $T/tile_run.sh live $T/roads2_tiles.txt check,checkold 16 | tail -3
say "LIVE PART 2 FINISHED"
