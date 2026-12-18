#!/bin/bash
set -eu
export PICKUP=1 SCUFF=1 VERSION=7 DRY_WAKE=1 SPP=14 ANGLE=bleed
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([798,813,831,846,869,*range(798,870)]))))')
bash research/2026-12-18-harbor/production/render.sh "$1" plate-bleed speed
