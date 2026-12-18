#!/bin/bash
set -eu
export PICKUP=1 SCUFF=1 VERSION=7 DRY_WAKE=1 SPP=14 GROUND_CONTACT=1
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([1452,1470,1494,1506,1517,1535,*range(1452,1536)]))))')
bash research/2026-12-18-harbor/production/render.sh "$1" plate-backup unit
