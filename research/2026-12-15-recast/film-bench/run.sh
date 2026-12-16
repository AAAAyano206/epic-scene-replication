#!/bin/bash
# Local scene-level quality evaluation, all film data stays on this machine.
set -euo pipefail
cd "$(dirname "$0")/../../.."
b=research/2026-12-15-recast/film-bench
u=.runtime/recast-film-bench
v4=research/2026-12-15-blackbox
v5=research/2026-12-15-recast
py=${PYTHON:-.runtime/gl/bin/python}
if [[ -d "$u/fastlib" ]];then export PYTHONPATH="$PWD/$u/fastlib";fi
export VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
case "$1" in
  validate) "$py" "$b/fetch.py" models kadid; "$py" "$b/measure.py" validate ;;
  iv|v)
    if [[ "$1" == iv ]];then film="$v4/outputs/second-track-screen.mp4";edit="$v4/edit.json"
    else film="$v5/outputs/recast-screen.mp4";edit="$v5/edit.json";fi
    film=${2:-$film}; edit=${3:-$edit}
    "$py" "$b/measure.py" "$1" "$film" "$edit"
    "$py" "$b/evidence.py" "$1" "$film"
    "$py" "$b/examples.py" "$1" "$film"
    "$py" "$b/inspect-cut.py" "$1" "$film" "$edit"
    ;;
  *) exit 2;;
esac
