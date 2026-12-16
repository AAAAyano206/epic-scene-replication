#!/bin/bash
# Use a dedicated scratch mirror with the SDK and packages in skills/splat-dlss/SKILL.md.
set -eu
p=research/2026-12-16-impact
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/pkg/usr/lib/x86_64-linux-gnu:$PWD${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PYTHONPATH="$PWD/deps${PYTHONPATH:+:$PYTHONPATH}"
export XDG_RUNTIME_DIR="$PWD/.run"
export SPLAT_LIB="$PWD/.runtime/splats/tight.dylib"
for mode in render tight; do
 extra=()
 if [ "$mode" = tight ];then extra+=(-DSPLAT_FILTER_VARIANCE=0.1333333333f);fi
 g++ -O3 -march=native -std=c++17 -fPIC -shared -pthread "${extra[@]}" skills/vehicle-splats/splat.cpp -o .runtime/splats/$mode.dylib
done
python3 "$p/render.py" paint
./ngx run "$1" 1280 720 1920 1080 take > result.log
test "$(grep -c '^frame=.* ngx=0x1 ' result.log)" -eq 144
python3 "$p/render.py" encode
sha256sum native.mp4 lanczos.mp4 dlss.mp4
