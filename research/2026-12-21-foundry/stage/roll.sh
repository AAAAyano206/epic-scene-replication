#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES=$1
export LD_LIBRARY_PATH=$PWD/apt/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}
export HARBOR=$PWD/research/2026-12-18-harbor
export SLIP=$PWD/research/2026-12-18-slipway
export T=$PWD/.runtime/slipway
export ROOTPACK=$T/${REPLAY:-work}/research/2026-12-17-switchyard
export POWDER=$PWD/.runtime/switchyard/powder
export GRIT_ROOT=$PWD/.runtime/grit
export STORY=story
if [[ -n "${STORY:-}" ]]; then
  export ROOTPACK="$GRIT_ROOT/$STORY/research/2026-12-17-switchyard"
  export SLIP_CACHE="$GRIT_ROOT/multi/mechanics-cache.npz"
fi
export FORGE=$PWD/.runtime/forge
export FOUNDRY=$PWD/.runtime/foundry
export NEW_STATE=$PWD/research/2026-12-21-foundry/solve/state.npz
export DEST=$FOUNDRY/$2
export PROOF=hero HZ=${DELIVER_RATE:-120} WIDTH=1344 HEIGHT=588 SPP=${SPP:-14} GROUND_CONTACT=1 PINCH=1
export PICKUP=1 SCUFF=1 VERSION=7 CRANE=${LOOK:-boom} ZOUT=1
export OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1
export SLIP_CACHE=${SLIP_CACHE:-$T/mechanics/mechanics-cache.npz}
test "$(nvidia-smi -i "$1" --query-gpu=memory.free --format=csv,noheader,nounits)" -gt 22000 || exit 4
for pid in $(nvidia-smi -i "$1" --query-compute-apps=pid --format=csv,noheader);do
  test "$(readlink "/proc/$pid/cwd")" = "$PWD" || exit 4
  test "$(ps -p "$pid" -o comm=)" = blender || exit 4
  tr '\0' '\n' < "/proc/$pid/environ" | grep -F "DEST=$FOUNDRY/" >/dev/null || exit 4
done
export STAMPED=1 LOADS=1 DRY_WAKE=1 DRESS=1 SKY=${SKY:-.78} EV=${EV:-.63} SUN=${SUN:-2.87} SHUTTER=.76
mkdir -p "$DEST"
exec "$PWD/blender" -b --factory-startup -t 7 --python-exit-code 1 -P "$PWD/research/2026-12-21-foundry/stage/entry.py" > "$DEST/daily.log" 2>&1
