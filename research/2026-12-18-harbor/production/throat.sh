#!/bin/bash
set -eu
export PICKUP=1 SCUFF=0 VERSION=7 SPP=13 DRY_WAKE=1 OPEN_SPAN=1
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([8,52,90,102,128,134,138,141,146,150,154,165,174,181,189,204,248,269,277,337,*range(8,92),*range(102,270),*range(275,347)]))))')
bash research/2026-12-18-harbor/production/render.sh "$1" plate-throat patrol
