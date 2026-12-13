#!/bin/bash
# Build everything, start a lab with it and place the hub there.   usage: lab_test.sh <world-backup-dir> [<more pack dirs>]
cd "$HOME/mc-bedrock" || exit 1; G=$PWD/tools/guide/out; SRC=$1; shift; export PYTHONPATH=tools/pylibs
python3 tools/guide/hub_build.py | tail -3 && python3 tools/guide/guide_build.py || exit 1
bash tools/guide/lab.sh up "$SRC" "$G/guide_BP" "$G/guide_RP" "$G/hub_BP" "$@" | grep -iE "error|GUIDE|pack:"
bash tools/place_pieces.sh lab "$G/hub_place_cmds.txt"; bash tools/guide/lab.sh cmd "scriptevent guide:signs"; sleep 15; bash tools/guide/lab.sh log | grep -a "\[GUIDE\]" | tail -2
