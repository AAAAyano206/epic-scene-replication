#!/bin/bash
# Reassemble existing local plates and mix. Deliberately does not contact the render server.
set -euo pipefail
cd "$(dirname "$0")/../.."
b=research/2026-12-15-blackbox
py=${PYTHON:-.runtime/gl/bin/python}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
test -s "$b/outputs/mix.wav"
"$py" "$b/direct.py"
"$py" "$b/audit.py" conform
"$py" "$b/graphics.py"
bash "$b/finish-inserts.sh"
"$py" "$b/finish.py" --dialogue "$b/captions.tsv"
bash "$b/slow.sh"
"$py" "$b/reel.py" 1 24 prologue
"$py" "$b/reel.py" 65 84 tunnel
"$py" "$b/reel.py" 93 103 impact-scene
"$py" "$b/reel.py" 112 125 exit
"$py" "$b/audit.py" old new
"$py" "$b/compare-motion.py"
"$py" "$b/verify-release.py"
