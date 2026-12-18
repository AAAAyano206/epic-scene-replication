#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES=$1
export LD_LIBRARY_PATH=$PWD/apt/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}
export HARBOR=$PWD/research/2026-12-18-harbor
export SLIP=$PWD/research/2026-12-18-slipway
export T=$PWD/.runtime/slipway
export ROOTPACK=$T/${REPLAY:-work}/research/2026-12-17-switchyard
export POWDER=$PWD/.runtime/switchyard/powder
export DEST=$T/$2
export PROOF=hero HZ=${DELIVER_RATE:-120} WIDTH=1344 HEIGHT=588 SPP=${SPP:-14} GROUND_CONTACT=1 PINCH=1
export PICKUP=1 SCUFF=1 VERSION=7 CRANE=boom ZOUT=1
export OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1
export SLIP_CACHE=${SLIP_CACHE:-$T/mechanics/mechanics-cache.npz}
test "$(nvidia-smi -i "$1" --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 64 || exit 4
mkdir -p "$DEST"
exec "$PWD/blender" -b --factory-startup -t 7 --python-exit-code 1 -P "$SLIP/stage/entry.py" > "$DEST/daily.log" 2>&1
