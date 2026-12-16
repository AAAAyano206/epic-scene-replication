#!/bin/bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/pkg/usr/lib/x86_64-linux-gnu:$PWD${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" PYTHONPATH="$PWD/deps${PYTHONPATH:+:$PYTHONPATH}" XDG_RUNTIME_DIR="$PWD/.run" SPLAT_LIB="$PWD/.runtime/splats/tight.dylib"
p=research/2026-12-16-impact
python3 "$p/rail-signal.py" render
./ngx run "$1" 1280 720 1920 1080 signal >signal-ngx.log
test "$(grep -c '^frame=.* ngx=0x1 ' signal-ngx.log)" -eq 36
python3 "$p/rail-signal.py" finish
