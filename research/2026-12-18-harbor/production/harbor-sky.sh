#!/bin/bash
set -eu
export PICKUP=1 SCUFF=1 VERSION=7 DRY_WAKE=1 PACK=$PWD/.runtime/harbor/outbound BODY=$PWD/.runtime/harbor/outbound/no-crashes
if [ "$2" = plate-sky ];then
    export SPP=14 START=168 END=252 PLATE_START=168 PLATE_LENGTH=84 DISTRICT=$PWD/.runtime/harbor/seafield/gs24
else
    export SPP=16 WHEEL_DOCK=1 NGX=1 HZ=24 WIDTH=1280 HEIGHT=560 START=432 END=504
fi
bash research/2026-12-18-harbor/production/render.sh "$1" "$2" dock
