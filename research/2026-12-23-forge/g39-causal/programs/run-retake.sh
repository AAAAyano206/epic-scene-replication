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
python request.py "$port" strict-base base.mp4 9653901
python request.py "$port" strict-local local.mp4 9653901
python request.py "$port" pinned-base base.mp4 9653903
python request.py "$port" pinned-local local.mp4 9653903
