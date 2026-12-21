#!/bin/bash
# Run from the project root after fetching the original takes and the sound assets.
set -euo pipefail
D=research/2026-12-21-tandem
mkdir -p .runtime/tandem "$D/outputs" "$D/evidence"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
py=${PYTHON:-.runtime/gl/bin/python}
"$py" "$D/edit/sound.py"
"$py" "$D/edit/picture.py" picture mux audit
"$py" "$D/edit/record.py"
"$py" "$D/edit/check.py"
"$py" "$D/edit/motion.py"
