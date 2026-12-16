#!/bin/bash
# Use a dedicated scratch mirror with the SDK and packages in skills/splat-dlss/SKILL.md.
set -eu
p=research/2026-12-16-structure/scene
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/pkg/usr/lib/x86_64-linux-gnu:$PWD${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PYTHONPATH="$PWD/deps${PYTHONPATH:+:$PYTHONPATH}"
export VK_ICD_FILENAMES="$PWD/nvidia_icd.json"
export XDG_RUNTIME_DIR="$PWD/.run"
export SPLAT_LIB="$PWD/.runtime/splats/tight.dylib"
g++ -O3 -march=native -std=c++17 -fPIC -shared -pthread -DSPLAT_FILTER_VARIANCE=0.1333333333f skills/vehicle-splats/splat.cpp -o .runtime/splats/tight.dylib
python3 "$p/render.py" paint
./ngx run "$1" 768 432 1152 648 take > result.log
test "$(grep -c '^frame=.* ngx=0x1 ' result.log)" -eq 144
python3 "$p/render.py" encode
sha256sum bilinear.mp4 dlss.mp4
