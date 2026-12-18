#!/bin/bash
set -euo pipefail
gpu=${1:?GPU index required}
project=${PROJECT_ROOT:-$PWD}
export CUDA_VISIBLE_DEVICES=$gpu
export LD_LIBRARY_PATH=$project/apt/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}
export SLIP=$project/research/2026-12-18-slipway
export ROOTPACK=$project/.runtime/slipway/work/research/2026-12-17-switchyard
export STATIC_CAMERA=$project/.runtime/slipway/block/complete/camera.npz
export DEST=$project/.runtime/slipway/block/complete/survey
export PROOF=hero HZ=120 WIDTH=1344 HEIGHT=588 SPP=${SPP:-8}
export ZOUT=1 MB=0 FX=0 TRAFFIC=0 OVERWRITE=1
unset RAW
export OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1
export FRAMES=$(python3 - <<'PY'
frames=set(range(6120,7680,24))
frames.update(range(6650,7161,12))
frames.update(range(7370,7541,12))
frames.update((6785,7069,7446,7470,7500,7679))
print(','.join(map(str,sorted(frames))))
PY
)
mkdir -p "$DEST"
exec "$project/blender" -b --factory-startup -t 7 --python-exit-code 1 \
  -P "$SLIP/block/static_entry.py" > "$DEST/static.log" 2>&1
