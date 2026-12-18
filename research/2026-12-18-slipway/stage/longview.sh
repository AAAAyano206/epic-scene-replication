#!/bin/bash
set -euo pipefail
export LOADS=1 STAMPED=1 DRY_WAKE=1 DRESS=1 SKY=1.45 EV=.90 SUN=3.86 SHUTTER=.7 SPP=16
export LOOK=longview
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([6790,7010,7110,7390,7600,*range(6720,7680,5)]))))')
bash research/2026-12-18-slipway/stage/roll.sh "$1" wide
