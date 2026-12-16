#!/bin/bash
# Rebuild the locked cut offline using the actual local, verified inputs.
set -euo pipefail
cd "$(dirname "$0")/../.."
b=research/2026-12-15-recast
p=${PYTHON:-.runtime/gl/bin/python}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
"$p" "$b/production.py"
"$p" "$b/mix.py"
"$p" "$b/edit.py"
"$p" "$b/assemble.py" graphics
"$p" "$b/assemble.py" feature
bash "$b/slow.sh"
"$p" "$b/compare.py"
"$p" "$b/picture-compare.py"
"$p" "$b/verify.py"
"$p" "$b/voice-bench/score.py" v5 "$b/outputs/dialogue.wav" "$b/outputs/recast-screen.mp4" "$b/captions.tsv"
bash "$b/film-bench/run.sh" v
"$p" "$b/check-scores.py"
