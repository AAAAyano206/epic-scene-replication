#!/bin/bash
# Run on the render host with the authorized Linux SDK, existing SFS plate directory and OpenEXR.
set -euo pipefail
gpu=$1
src=$PWD/.runtime/harbor/frames/$2
dl=$PWD/research/2026-12-17-switchyard/dlss
export DLSS_SDK_ROOT=${DLSS_SDK_ROOT:-$PWD/.runtime/dlss/sdk} VULKAN_PREFIX=${VULKAN_PREFIX:-$PWD/apt/usr}
export DLSS_RUNTIME=$PWD/.runtime/harbor/ngx-$2
export LD_LIBRARY_PATH=$VULKAN_PREFIX/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 FPS=${FPS:-120}
out=$PWD/.runtime/harbor/finish-$2
mkdir -p "$out"
test -s "$src/frames.json"
cp "$src/frames.json" "$out/sweep.json"
export PYTHONPATH=$PWD/.runtime/harbor/sdk:${PYTHONPATH:-}
export PYTHON=$(command -v python)
"$PYTHON" -c 'import cv2,OpenEXR'
if ! test -e "$out/linear/frames.txt";then
  bash "$dl/run-stream.sh" "$src" "$out/sweep.json" "$out/linear" "$gpu"
fi
"$PYTHON" "$dl/resolve.py" "$out"
JPEG=1 EV=.78 PYTHONPATH="" "$B" -b --factory-startup -t 4 --python-exit-code 1 -P "$dl/grade_blender.py" -- "$out/resolved" "$out/resolvejpg"
