#!/bin/bash
set -eu
export PICKUP=1 SCUFF=1 VERSION=7 SPP=15 DRY_WAKE=1 ANGLE=$2
case "$2" in
  chase) export OPEN_SPAN=1 SCUFF=0 FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([32,48,67,96,112,*range(32,116)]))))');rig=patrol;;
  turn|round) export ANGLE=turn FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([815,827,850,861,876,891,902,922,945,959,*range(815,960)]))))');rig=pursuit;;
  wire) export RAIL_MARK=1 FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([12,26,45,52,80,84,88,90,94,98,103,110,648,680,*range(12,48),*range(52,112),*range(648,696)]))))');rig=unit;;
  *)exit 2;;
esac
bash research/2026-12-18-harbor/production/render.sh "$1" plate-"$2" "$rig"
