#!/bin/bash
set -euo pipefail
umask 077
export H3_BASE=$(realpath ../minimax-h3)
export GRIT_BASE="$PWD/.runtime/grit"
D="$PWD/research/2026-12-18-grit"
mkdir -p "$GRIT_BASE"
export PYTHONPATH="$GRIT_BASE:${PYTHONPATH:-}"
cp "$D/worker/runway.py" "$GRIT_BASE/runway.py"
cp research/*crosshaul*/worker/video-defaults.py "$GRIT_BASE/defaults.py"
cp "$D/worker/sitecustomize.py" "$GRIT_BASE/video-defaults.py"
cp research/*crosshaul*/worker/launch.sh "$GRIT_BASE/launch.sh"
export GRIT_PORT="$2" RESIDENT_VAE=1
cd "$GRIT_BASE"
exec bash launch.sh video "$1" "$2" "$3"
