#!/bin/sh
set -eu
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1
python_bin="${PYTHON_BIN:-.runtime/gl/bin/python}"
"$python_bin" research/2026-12-16-breakwater/sound/build.py
"$python_bin" research/2026-12-16-breakwater/sound/validate.py
