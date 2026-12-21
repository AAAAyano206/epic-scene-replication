#!/bin/bash
set -euo pipefail
D=research/2026-12-21-emulsion
mkdir -p .runtime/emulsion "$D/outputs" "$D/evidence"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
py=${PYTHON:-.runtime/gl/bin/python}
if [[ -z "${USE_RENDER:-}" ]];then
 "$py" "$D/stage/plates.py"
 "$py" "$D/stage/clearance.py"
 "$py" "$D/stage/shoot.py"
 "$py" "$D/stage/side.py"
fi
for action in picture record check audit motion;do "$py" "$D/edit/$action.py";done
"$py" "$D/edit/compare.py"
