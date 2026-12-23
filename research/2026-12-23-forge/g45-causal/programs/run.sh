#!/usr/bin/env bash
set -euo pipefail
port=${1:?local Cosmos port}
for attempt in $(seq 1 480); do
  if curl -sf --max-time 2 "http://127.0.0.1:${port}/health" >/dev/null; then
    break
  fi
  sleep 4
done
curl -sf --max-time 2 "http://127.0.0.1:${port}/health" >/dev/null
for family in full causal zero; do
  cp inputs/base.mp4 "inputs/${family}-base.mp4"
  cp inputs/local.mp4 "inputs/${family}-local.mp4"
done
python programs/request.py "$port" full-base full-base.mp4 9654501
python programs/request.py "$port" full-local full-local.mp4 9654501
python programs/request.py "$port" causal-base causal-base.mp4 9654501
python programs/request.py "$port" causal-local causal-local.mp4 9654501
python programs/request.py "$port" zero-base zero-base.mp4 9654501
python programs/request.py "$port" zero-local zero-local.mp4 9654501
