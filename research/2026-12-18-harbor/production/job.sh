#!/bin/bash
set -euo pipefail
mode=$1; gpu=$2; port=$3; shift 3
mkdir -p logs stills takes
export RESIDENT_VAE=1
setsid bash worker/launch.sh "$mode" "$gpu" "$port" "$((port+40))" &
pid=$!
finish_job(){ kill -TERM -- "-$pid" 2>/dev/null || true;wait "$pid" || true; }
trap finish_job EXIT
trap 'exit 2' TERM INT
bash worker/take.sh "$mode" "$port" "$@"
