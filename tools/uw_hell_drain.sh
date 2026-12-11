#!/bin/bash
# Water-only drain of the Underworld (the old S1 pond + ceiling waterfall and the Erebus lake + waterfall, incl. the waterlogged water that structure loads leave in the liquid layer).
# usage: uw_hell_drain.sh <lab|live>      RUN IT BEFORE placing the hell pieces (the new lava turns into obsidian wherever old water touches it: seen in the lab) and once more after placing.
# It NEVER drains lava (the 5-number form of claude:drain2).  lab = my own lab hellab (tested there); live = through restore.sh (same commands, same waits, not run live by me).
B=/home/jeremy/mc-bedrock
case $1 in
  lab)  L=/var/tmp/mc-lab-hell/console.log; send() { screen -S hellab -X stuff "$1"$'\r'; sleep 1; } ;;
  live) L=$B/server/console.log; send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; } ;;
  *) echo "usage: uw_hell_drain.sh <lab|live>"; exit 2 ;;
esac
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
send "tickingarea add -40 0 108 84 0 146 hdr1 true"; send "tickingarea add -26 0 4 70 0 100 hdr2 true"; sleep 45
m=$(clean | wc -l)
send "scriptevent claude:drain2 22 52 46 -57 40"; sleep 25                      # the void cylinder (Erebus lake + its waterfall), water only
send "scriptevent claude:drainbox -33 19 113 77 34 141"; sleep 40                # the S1 hall (pond + ceiling waterfall)
clean | tail -n +$((m+1)) | grep -a -E "CLAUDE-DRAIN" | sed -E 's/^.*CLAUDE-DRAIN\] /  /' | cut -c1-200
send "tickingarea remove hdr1"; send "tickingarea remove hdr2"
echo "drain finished (water only)"
