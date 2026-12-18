#!/bin/bash
set -eu
export WHEEL_DOCK=1 PICKUP=1 SCUFF=1 VERSION=7 SPP=14 DRY_WAKE=1 PACK=$PWD/.runtime/harbor/outbound BODY=$PWD/.runtime/harbor/outbound/no-crashes
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([252,253,291,310,432,461,483,503,*range(252,312),*range(432,504)]))))')
bash research/2026-12-18-harbor/production/render.sh "$1" plate-salt dock
