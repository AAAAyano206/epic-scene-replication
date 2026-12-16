#!/bin/sh
set -eu
export OMP_NUM_THREADS=2
export OPENBLAS_NUM_THREADS=2
export VEHICLE_NPZ="${VEHICLE_NPZ:-.runtime/contact10/gs/vehicles.npz}"
python_bin="${PYTHON_BIN:-.runtime/splats/env/bin/python}"
"$python_bin" research/2026-12-16-apex/splats/convert-trajectory.py
"$python_bin" research/2026-12-16-apex/splats/render.py
"$python_bin" research/2026-12-16-apex/splats/measure.py
"$python_bin" research/2026-12-16-apex/splats/compose.py
"$python_bin" research/2026-12-16-apex/splats/validate.py
