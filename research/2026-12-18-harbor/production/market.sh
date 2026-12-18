#!/bin/bash
set -eu
export PICKUP=1 SCUFF=1 VERSION=7 DRY_WAKE=1 SPP=13 PLANT_LIFT=1 ANGLE=market
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([1020,1045,1072,1101,1125,1150,1175,*range(1020,1176)]))))')
bash research/2026-12-18-harbor/production/render.sh "$1" plate-quayline speed
