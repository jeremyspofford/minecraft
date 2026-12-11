#!/bin/bash
# Everything for the live world in one chain (logs to /var/tmp/live_all.log):
#  1 world backup  2 add-on update (restart)  3 settlement pack install (restart)  4 border skirt  5 old roads restored + new roads/rails  6 skirt trees
#  7 settlements placed  8 road verification.   Stops at the first hard failure.
B=/home/jeremy/mc-bedrock; T=$B/tools; R=$B/restore.sh
say() { echo "[$(date +%T)] $*"; }
ts=$(date +%Y%m%d-%H%M%S)
say "1/8 backup"; $R backup >/dev/null 2>&1 && tar czf "$B/backups/world-before-skirt-roads-settle-$ts.tar.gz" -C "$B/backups" golden-city && say "backup ok: world-before-skirt-roads-settle-$ts.tar.gz" || { say "backup FAILED"; exit 2; }
say "2/8 add-on update"; bash $T/addon_update_live.sh skirt-roads2 | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "add-on update FAILED"; exit 3; }
say "3/8 settlement pack"; bash $T/pack_live.sh add $T/lab-extra-packs/cw_set | tail -2 | tee /dev/stderr | grep -q SUCCESS || { say "pack install FAILED"; exit 4; }
say "4/8 skirt (72 tiles)"; bash $T/tile_run.sh live $T/skirt_tiles.txt skirt 16 | tail -2
say "5/8 restore old corridors + new roads/rails (31 tiles x2)"; bash $T/tile_run.sh live $T/roads2_tiles.txt restore,roads 16 | tail -3
say "6/8 skirt trees (72 tiles)"; bash $T/tile_run.sh live $T/skirt_tiles.txt skirttrees 16 | tail -2
say "7/8 settlements"; bash $T/place_pieces.sh live $T/lab-extra-packs/cw_set/place_cmds.txt | tail -3
say "8/8 verify roads"; bash $T/tile_run.sh live $T/roads2_tiles.txt check,checkold 16 | tail -3
say "LIVE ALL FINISHED"
