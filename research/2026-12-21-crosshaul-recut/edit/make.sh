#!/bin/bash
# Run at the project root, after obtaining the original H3 takes.
set -eu
d=research/2026-12-21-crosshaul-recut
q=.runtime/recut
py=.runtime/gl/bin/python
mkdir -p "$q" "$d/outputs" "$d/evidence"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
"$py" "$d/edit/score.py" >"$q/score.log"
"$py" "$d/edit/conform.py" picture mux audit
