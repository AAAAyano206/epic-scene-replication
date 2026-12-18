#!/bin/bash
# Run from checkout root on an idle GPU. START/END use absolute scene frames.
set -euo pipefail
export CUDA_VISIBLE_DEVICES=$1
export LD_LIBRARY_PATH=$PWD/apt/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}
export HARBOR=$PWD/research/2026-12-18-harbor
export ROOTPACK=$PWD/research/2026-12-17-switchyard
export POWDER=$PWD/.runtime/switchyard/powder
export DEST=$PWD/.runtime/harbor/frames/$2
export PROOF=${3:-} HZ=${HZ:-24} WIDTH=${WIDTH:-1344} HEIGHT=${HEIGHT:-588} SPP=${SPP:-18}
export OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1
test "$(nvidia-smi -i "$1" --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 64 || exit 4
mkdir -p "$DEST"
entry="$HARBOR/production/run.py"
if [ "${VERSION:-0}" = 0 ];then entry=$ROOTPACK/stage/capture.py;fi
exec "${B:-$PWD/blender}" -b --factory-startup -t 7 --python-exit-code 1 -P "$entry" > "$DEST/daily.log" 2>&1
