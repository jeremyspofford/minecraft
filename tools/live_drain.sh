#!/bin/bash
# Drain residual water out of the pyramid / temple interiors (flowing water left from the placement).  Log /var/tmp/live_drain.log
B=/home/jeremy/mc-bedrock; say() { echo "[$(date +%T)] $*"; }
send() { $B/restore.sh cmd "$1" >/dev/null; sleep 1; }
n=0
drain() {   # name x1 y1 z1 x2 y2 z2
  local nm=$1; shift; n=$((n+1)); say "drain $nm ($*)"
  send "tickingarea add $(( $1 - 8 )) 0 $(( $3 - 8 )) $(( $4 + 8 )) 300 $(( $6 + 8 )) dr$n true"; sleep 25
  send "scriptevent claude:drainbox $*"; sleep 20
  send "tickingarea remove dr$n"
}
drain step   402 50 386 446 66 432
drain great  395 44 437 457 70 499
drain sun    456 44 400 505 70 449
drain moon   466 44 496 502 70 532
drain sat1   466 50 442 486 62 462
drain sat2   466 50 458 486 62 478
drain sat3   466 50 474 486 62 494
drain temple 160 30 404 212 70 456
say "DRAIN FINISHED"
