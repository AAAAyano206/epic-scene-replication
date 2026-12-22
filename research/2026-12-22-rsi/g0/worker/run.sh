#!/bin/bash
set -euo pipefail
root=$(cd "$(dirname "$0")/../../../.." && pwd)
python_bin=${PYTHON_BIN:-python3}
cd "$root"
"$python_bin" research/2026-12-22-rsi/g0/worker/calibrate.py
"$python_bin" research/2026-12-22-rsi/g0/worker/review.py
"$python_bin" research/2026-12-22-rsi/g0/worker/audit.py
