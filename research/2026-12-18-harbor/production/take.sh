#!/bin/bash
# 51–64s replay. All clocks are indexed from simulation zero.
set -euo pipefail
export PICKUP=1 SCUFF=1 VERSION=7 SPP=${SPP:-14}
export HZ=${HZ:-24}
export START=${START:-$((51*HZ))} END=${END:-$((64*HZ))}
if [ "${3:-hero}" = hero ];then
  export PLATE_START=$((51*HZ)) PLATE_LENGTH=$((13*HZ)) DISTRICT=$PWD/.runtime/harbor/${FIELD:-rejoin}/gs$HZ
fi
bash research/2026-12-18-harbor/production/render.sh "$1" "$2" "${3:-hero}"
