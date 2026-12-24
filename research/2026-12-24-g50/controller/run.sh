#!/bin/sh
# G50 reproducible decision replay. No network / no submission. Run from anywhere.
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(CDPATH= cd -- "$HERE/../../.." && pwd)
PY=${PYTHON:-python3}
"$PY" "$HERE/loop.py" --selftest
if [ "$#" -gt 0 ]; then set -- "$@"; else set -- g1 g2; fi
for g in "$@"; do
  "$PY" "$HERE/loop.py" --root "$ROOT" --gen "$g"
done
