#!/bin/bash
set -eu
export PICKUP=1 SCUFF=0 VERSION=7 SPP=12 OPEN_CROSS=1 DRY_WAKE=1
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([264,294,321,333,350,368,389,407,*range(264,408)]))))')
bash research/2026-12-18-harbor/production/render.sh "$1" plate-quay-turn freight
