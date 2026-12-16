#!/bin/bash
# Use a dedicated scratch mirror with the SDK and packages in skills/splat-dlss/SKILL.md.
set -eu
p=research/2026-12-16-impact
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/pkg/usr/lib/x86_64-linux-gnu:$PWD${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PYTHONPATH="$PWD/deps${PYTHONPATH:+:$PYTHONPATH}"
export XDG_RUNTIME_DIR="$PWD/.run"
python3 "$p/dlaa.py" paint
./ngx run "$1" 1920 1080 1920 1080 full >dlaa-result.log
grep '^frame=' dlaa-result.log > dlaa-ngx.log
test "$(grep -c ' ngx=0x1 ' dlaa-ngx.log)" -eq 144
python3 "$p/dlaa.py" encode
