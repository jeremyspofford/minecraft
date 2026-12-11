#!/bin/bash
# Walk-test every building of every settlement on the live world (sequential; one ticking area 'stt' at a time). Log /var/tmp/walk_live.txt
T=/home/jeremy/mc-bedrock/tools; P=$T/lab-extra-packs/cw_set/placed.json
for s in "Westfield" "Northgate" "Fairground" "Skyport" "Southbridge" "Highmoor" "Ashford" "Millbrook" "Stonecross" "Eastvale" "Lowmarsh" "Fernhollow" "Cairn" "Oakhurst" "Windle" "Rushby" "Tarn End"; do
  echo "[$(date +%T)] == $s"; python3 $T/settle_test.py $P "$s" live 2>&1 | tail -40
done
echo "[$(date +%T)] WALK ALL FINISHED"
