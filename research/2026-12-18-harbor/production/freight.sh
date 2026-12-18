#!/bin/bash
set -eu
export PICKUP=1 SCUFF=0 VERSION=7 SPP=12 DRY_WAKE=1
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([4,48,78,123,164,203,242,265,329,364,396,629,691,748,*range(4,124),*range(161,245),*range(264,408),*range(626,746)]))))')
bash research/2026-12-18-harbor/production/render.sh "$1" plate-freight freight
