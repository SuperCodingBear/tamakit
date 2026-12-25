#!/bin/bash
# Research pipeline for one base ROM: coverage scenarios -> trace -> labels transferred from the Japanese original -> ROM model
# usage: tools/research_base.sh ID ROM P1J|P2J      (output: build/research/ID/{cov,trace.json,ann.py,map.json})
set -e; HERE=$(cd "$(dirname "$0")/.." && pwd); ID=$1; ROM=$2; FAM=$3; D=$HERE/build/research/$ID; mkdir -p $D
SRC=$HERE/roms/${FAM}.orig.bin; ANN=$HERE/legacy/ann_${FAM}.py
python3 $HERE/legacy/covsuite.py $ROM $D/cov > $D/cov.log 2>&1
python3 $HERE/legacy/trace_rom.py $ROM $D/cov $D/trace.json > $D/trace.log 2>&1
python3 $HERE/legacy/xfer_labels.py $SRC $ROM $ANN $D/ann.py > $D/xfer.log 2>&1
python3 $HERE/legacy/build_map.py $ROM $D/trace.json $D/ann.py $D/map.json $FAM > $D/map.log 2>&1
echo "$ID done: $(tail -1 $D/map.log)"
