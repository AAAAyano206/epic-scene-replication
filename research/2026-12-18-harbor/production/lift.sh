#!/bin/bash
set -eu
export PICKUP=1 SCUFF=1 VERSION=7 SPP=12 DRY_WAKE=1 PLANT_LIFT=1
export FRAMES=$(python3 -c 'print(",".join(map(str,range(876,886))))')
bash research/2026-12-18-harbor/production/render.sh "$1" plate-lift works
