#!/bin/bash
# Confirm damage continuity across the following two camera moves.
set -euo pipefail
export STAMPED=${STAMPED-1}
T="$PWD/.runtime/slipway"
D="$PWD/research/2026-12-18-slipway"
H="$PWD/research/2026-12-18-harbor"
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([1452,1477,1510,1535,*range(1452,1536)]))))')
export LOADS=1 DRESS=1 DRY_WAKE=1 EV=.90 SKY=1.45 SUN=3.86 SPP=17 MB=0
export SLIP_CACHE="$D/solve/mechanics-cache.npz" DELIVER_RATE=24
for shot in settle brake;do
  if ! test -d "$T/$shot-set";then
    cp -a "$T/replay" "$T/$shot-set"
    python3 "$H/production/endhold.py" "$T/$shot-set"
    if [[ "$shot" = brake ]];then
      python3 "$H/production/backup.py" "$T/$shot-set"
    fi
  fi
  export REPLAY="$shot-set"
  bash "$D/stage/roll.sh" "$1" "${shot}${SUFFIX:-}"
done
