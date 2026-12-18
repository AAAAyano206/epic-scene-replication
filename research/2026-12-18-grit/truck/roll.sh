#!/bin/bash
set -euo pipefail
test "$1" = 3 || { echo "truck surface tests are assigned only to GPU 3" >&2; exit 4; }
export CUDA_VISIBLE_DEVICES=$1
export LD_LIBRARY_PATH=$PWD/apt/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}
export HARBOR=$PWD/research/2026-12-18-harbor
export SLIP=$PWD/research/2026-12-18-slipway
export T=$PWD/.runtime/slipway
export ROOTPACK=$T/${REPLAY:-work}/research/2026-12-17-switchyard
export POWDER=$PWD/.runtime/switchyard/powder
export DEST=$PWD/.runtime/grit/truck/$2
export PROOF=hero HZ=${DELIVER_RATE:-120} WIDTH=1344 HEIGHT=588 SPP=${SPP:-14} GROUND_CONTACT=1 PINCH=1
export PICKUP=1 SCUFF=1 VERSION=7 CRANE=${LOOK:-boom} ZOUT=1
export OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1
export SLIP_CACHE=${SLIP_CACHE:-$T/mechanics/mechanics-cache.npz}
# Share only with the matching finite arrival pickup on our own work unit.
if [[ "$2" = wide ]] && [[ "$(nvidia-smi -i "$1" --query-gpu=memory.free --format=csv,noheader,nounits)" -gt 22000 ]];then
  for pid in $(nvidia-smi -i "$1" --query-compute-apps=pid --format=csv,noheader);do
    test "$(readlink "/proc/$pid/cwd")" = "$PWD" || exit 4
    tr '\0' '\n' < "/proc/$pid/environ" | grep -Fx "DEST=$T/arrive" >/dev/null || exit 4
  done
else
  test "$(nvidia-smi -i "$1" --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 64 || exit 4
fi
mkdir -p "$DEST"
exec "$PWD/blender" -b --factory-startup -t 7 --python-exit-code 1 -P "$PWD/research/2026-12-18-grit/truck/entry.py" > "$DEST/daily.log" 2>&1
