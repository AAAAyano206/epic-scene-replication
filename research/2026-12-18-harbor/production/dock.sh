#!/bin/bash
set -eu
export PICKUP=1 SCUFF=1 VERSION=7 SPP=14 DRY_WAKE=1 PACK=$PWD/.runtime/harbor/outbound BODY=$PWD/.runtime/harbor/outbound/no-crashes
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([168,205,251,253,291,310,432,461,483,503,*range(168,312),*range(432,504)]))))')
bash research/2026-12-18-harbor/production/render.sh "$1" plate-dock dock
