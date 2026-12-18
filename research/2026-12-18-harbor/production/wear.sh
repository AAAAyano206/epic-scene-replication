#!/bin/bash
set -eu
export WEAR=1
if [ "$2" = "plate-grit" ] || [ "$2" = "plate-dust" ]; then
    export WHEEL_DOCK=1 START=252 END=312 SPP=18 PICKUP=1 SCUFF=1 VERSION=7 DRY_WAKE=1 PACK=$PWD/.runtime/harbor/outbound BODY=$PWD/.runtime/harbor/outbound/no-crashes
    bash research/2026-12-18-harbor/production/render.sh "$1" "$2" dock
else
    if [ "$2" = "plate-spray" ];then export DISTRICT=$PWD/.runtime/harbor/basin/gs24;fi
    bash research/2026-12-18-harbor/production/basin.sh "$1" "$2"
fi
