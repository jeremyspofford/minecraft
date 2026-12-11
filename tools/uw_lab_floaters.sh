#!/bin/bash
# floating-block audit of the lab's Underworld in boxes (own lab).  usage: floaters_lab.sh   -> /var/tmp/hell/floaters.txt
L=/var/tmp/mc-lab-hell/console.log
send() { screen -S hellab -X stuff "$1"$'\r'; sleep 1; }
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
: > /var/tmp/hell/floaters.txt
while read -r x1 z1 x2 z2; do
  n0=$(clean | grep -a -c "CLAUDE-FLOAT\] done"); mark=$(clean | wc -l)
  send "tickingarea add $x1 0 $z1 $x2 0 $z2 flt true"; sleep 30
  send "scriptevent claude:floaters $x1 -64 $z1 $x2 53 $z2 3"
  for i in $(seq 1 900); do [ $(clean | grep -a -c "CLAUDE-FLOAT\] done") -gt $n0 ] && break; sleep 1; done
  send "tickingarea remove flt"
  echo "== box $x1 $z1 $x2 $z2" >> /var/tmp/hell/floaters.txt
  clean | tail -n +$mark | grep -a "CLAUDE-FLOAT\]" | sed -E 's/^.*CLAUDE-FLOAT\] //' >> /var/tmp/hell/floaters.txt
done <<'BOXES'
-44 -78 92 -14
-44 -14 92 50
-44 50 92 114
-44 114 92 177
BOXES
