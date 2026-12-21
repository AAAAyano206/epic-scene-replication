#!/bin/bash
# Default = edit from committed renders and generated exposures.
set -euo pipefail
D=research/2026-12-21-parallax
mkdir -p .runtime/parallax "$D/outputs" "$D/evidence"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
py=${PYTHON:-.runtime/gl/bin/python}
if [[ "${BUILD_GUIDE:-}" = 1 ]];then
 "$py" "$D/stage/plates.py"
 "$py" "$D/stage/structure.py"
 "$py" "$D/stage/clearance.py"
 "$py" "$D/stage/shoot.py"
 "$py" "$D/stage/side.py"
 "$py" "$D/stage/high.py"
 "$py" "$D/stage/high.py" --slack
 "$py" "$D/worker/prepare.py"
 exit 0
fi
"$py" "$D/neural/master.py"
for action in picture record check audit motion compare;do "$py" "$D/edit/$action.py";done
if [[ -s "$D/takes/pass5.mp4" ]];then bash "$D/edit/h3.sh";fi
