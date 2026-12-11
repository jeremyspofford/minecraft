#!/bin/bash
# lab ride test of the Underworld Line (service index $1, default 7): ticking area over the whole line, two chickens ride one round trip. Own lab.
L=/var/tmp/mc-lab-hell/console.log; IDX=${1:-7}
send() { screen -S hellab -X stuff "$1"$'\r'; sleep 1; }
clean() { sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' "$L" | tr -d '\r'; }
m=$(clean | wc -l)
send "tickingarea add -40 0 -24 86 0 112 ride true"; sleep 90
send "scriptevent claude:train status"; sleep 3
send "scriptevent claude:train ridetest $IDX 1100"
echo "ridetest started $(date +%T)"
for k in $(seq 1 120); do clean | tail -n +$((m+1)) | grep -a -q "ridetest RESULT" && break; sleep 10; done
clean | tail -n +$((m+1)) | grep -a -E "CLAUDE-TRAIN\]" | grep -a -E "status|ridetest|stops|Underworld" | cut -c1-600 > /var/tmp/hell/ridetest.log
send "tickingarea remove ride"; send "scriptevent claude:train force off"
echo "ride done $(date +%T)"; tail -3 /var/tmp/hell/ridetest.log | cut -c1-500
