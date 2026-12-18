#!/bin/bash
set -eu
export PICKUP=1 VERSION=7 SCUFF=1 SPP=12
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([540,565,585,599,618,*range(540,624)]))))')
bash research/2026-12-18-harbor/production/render.sh "$1" plate-fork pursuit
