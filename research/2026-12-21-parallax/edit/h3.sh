#!/bin/bash
set -euo pipefail
D=research/2026-12-21-parallax
py=${PYTHON:-.runtime/gl/bin/python}
export OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for i in 1 2 3 4 5;do test -s "$D/takes/pass$i.mp4";done
"$py" "$D/edit/join.py"
"$py" "$D/edit/handoffs.py"
PYTHONPATH="$D/edit" "$py" -c 'from picture import mix; mix(True)'
"$py" "$D/edit/h3-check.py"
"$py" "$D/edit/sync.py"
