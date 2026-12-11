#!/bin/bash
# Apply a small live fix list (console commands) with the right chunks loaded.  Takes the live lock.  usage: apply_fix.sh <fixfile> [delay-seconds-between-commands, default 0.6]
# fixfile lines:   AREA x1 z1 x2 z2   -> add a ticking area (<= 160 x 160) and wait 25 s
#                  ENDAREA            -> remove it
#                  # ...              -> comment
#                  anything else      -> a console command (no leading slash): setblock / fill / clone / structure load cw:<name> x y z / loot insert ... / item replace ...
# Every command is echoed with the console's answer so you can see failures ("Could not ...", "Cannot place").  Write what you changed to fixes/<area>/APPLIED.md (coords + what it replaced).
exec 9>/var/tmp/mc_live.lock; flock -w 10800 9 || { echo "could not get the live lock"; exit 9; }
B=/home/jeremy/mc-bedrock; L=$B/server/console.log; f=${1:?fixfile}; d=${2:-0.6}; n=0
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
while IFS= read -r line || [ -n "$line" ]; do
  line=${line%%$'\r'}; [ -z "${line// }" ] && continue; case "$line" in \#*) continue;; esac
  case "$line" in
    AREA\ *) set -- $line; $B/restore.sh cmd "tickingarea add $2 0 $3 $4 0 $5 fixarea true" >/dev/null; echo ">> area $2,$3 .. $4,$5"; sleep 25;;
    ENDAREA) $B/restore.sh cmd "tickingarea remove fixarea" >/dev/null; sleep 1;;
    *) m=$(clean | wc -l); $B/restore.sh cmd "$line" >/dev/null; sleep $d; n=$((n+1)); echo "> $line"; clean | tail -n +$((m+1)) | grep -a -v "^\[.*INFO\] Script event\|^$" | grep -a -i "could not\|cannot\|error\|fail\|unknown\|no targets\|successfully\|filled\|changed" | head -2 | sed 's/^/    /';;
  esac
done < "$f"
$B/restore.sh cmd "tickingarea remove fixarea" >/dev/null 2>&1; echo "applied $n commands"
