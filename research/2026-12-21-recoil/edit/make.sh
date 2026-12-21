#!/bin/bash
set -euo pipefail
D=research/2026-12-21-recoil
mkdir -p .runtime/recoil "$D/outputs" "$D/evidence" "$D/radio"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
py=${PYTHON:-.runtime/gl/bin/python}
"$py" "$D/edit/conform.py"
if [[ -z "${USE_RENDER:-}" ]];then "$py" "$D/stage/shoot.py"; "$py" "$D/stage/side.py";fi
"$py" "$D/edit/sound.py"
"$py" "$D/edit/picture.py"
"$py" "$D/edit/record.py"
"$py" "$D/edit/check.py"
"$py" "$D/edit/audit.py"
"$py" "$D/edit/motion.py"
