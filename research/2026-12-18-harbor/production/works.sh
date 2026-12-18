#!/bin/bash
set -eu
export PICKUP=1 SCUFF=0 VERSION=7 SPP=12 DRY_WAKE=1
case "$2" in
  plate-mill-a) export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([120,190,239,253,304,348,388,415,442,475,491,*range(120,240),*range(252,324),*range(348,492)]))))');;
  plate-mill-b) export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([504,542,560,595,631,653,684,697,*range(504,552),*range(560,632),*range(638,698)]))))');;
  plate-mill-c) export SCUFF=1;export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([702,744,785,798,833,869,876,905,930,962,1001,1019,1056,1104,1127,*range(702,786),*range(798,870),*range(876,1020),*range(1056,1128)]))))');;
  *)exit 3;;
esac
bash research/2026-12-18-harbor/production/render.sh "$1" "$2" works
