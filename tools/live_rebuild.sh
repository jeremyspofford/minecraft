#!/bin/bash
# LIVE rebuild: border skirt -> old roads restored + new roads/rails -> skirt trees -> verification of the road data.  (settlements are placed by a separate step)
# Prerequisites: add-on updated (addon_update_live.sh), world backup taken.  Logs to /var/tmp/live_rebuild.log.  usage: live_rebuild.sh
B=/home/jeremy/mc-bedrock; T=$B/tools; R=$B/restore.sh
say() { echo "[$(date +%T)] $*"; }
$R status | grep -q '^running' || { say "server not running"; exit 1; }
say "== skirt (72 tiles) =="; bash $T/tile_run.sh live $T/skirt_tiles.txt skirt 16 | tail -3
say "== restore old corridors + place new roads/rails (31 tiles) =="; bash $T/tile_run.sh live $T/roads2_tiles.txt restore,roads 16 | tail -4
say "== skirt trees (72 tiles) =="; bash $T/tile_run.sh live $T/skirt_tiles.txt skirttrees 16 | tail -3
say "== verification =="; bash $T/tile_run.sh live $T/roads2_tiles.txt check,checkold 16 | tail -4
say "LIVE REBUILD FINISHED"
