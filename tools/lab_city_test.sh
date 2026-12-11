#!/bin/bash
# Full-city lab test: fresh lab from the current live backup, scan rail level before, stamp all tiles, scan after, report diffs. usage: lab_city_test.sh
B=/home/jeremy/mc-bedrock; L=/var/tmp/mc-lab/console.log; OUT=$B/tools/lab-extra-packs/cw_city
lab() { screen -S bdstest -X stuff "$1"$'\r'; sleep 1.5; }
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
nscan() { clean | grep -a -c -E 'CLAUDE-SCAN\] (done|error)'; }
scanz() { d0=$(nscan); lab "scriptevent claude:scan $1"; for i in $(seq 1 300); do [ "$(nscan)" -gt "$d0" ] && break; sleep 1; done; }
bash $B/tools/lab_up.sh 2>&1 | tail -1
lab "tickingarea add -90 0 -82 -8 200 82 w true"; lab "tickingarea add -7 0 -82 74 200 82 e true"; sleep 30
scanz "-85 62 -77 -8 66 77"; scanz "-7 62 -77 68 66 77"; echo "before scans: $(clean | grep -a -c 'CLAUDE-SCAN\] done') done, $(clean | grep -a -c 'CLAUDE-SCAN\] error') errors"
python3 $B/tools/mc_feed.py bdstest $OUT/place_cmds.txt 2 | tail -1; sleep 6
echo "loaded: $(clean | grep -a -c 'Loaded a structure of name cw:metro')/21"
scanz "-85 62 -77 -8 66 77"; scanz "-7 62 -77 68 66 77"
echo "scans total done: $(clean | grep -a -c 'CLAUDE-SCAN\] done')"
for p in "0 2" "1 3"; do set -- $p; echo "== half $1:"; python3 $B/tools/scan_diff.py "$L" --a $1 --b $2 2>&1 | grep -i -E 'changed|rail|gravel' | cut -c1-150; done
echo FINISHED
