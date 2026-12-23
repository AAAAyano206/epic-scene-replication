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
python request.py "$port" base-1 base.mp4 9653901
python request.py "$port" local-1 local.mp4 9653901
python request.py "$port" base-2 base.mp4 9653902
python request.py "$port" local-2 local.mp4 9653902
