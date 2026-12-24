#!/bin/bash
# Start one G49 H3 server in the private scratch dir: start49.sh GPU PORT
set -eu
export H3_BASE="${H3_BASE:?set H3_BASE to the MiniMax-H3 installation directory}"
export RESIDENT_VAE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=1
source "$H3_BASE/env.sh"
gpu="${1:?gpu}"; port="${2:?port}"
test ! -e "$port.own"
test ! -e "logs/start-$gpu.fail"
test "$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)" -gt 110000
nohup setsid bash worker/launch.sh "$gpu" "$port" "$((port + 31))" </dev/null > "boot-$port.log" 2>&1 &
pid=$!
echo "$gpu $port $pid" > "logs/start-$gpu.txt"
echo "started gpu=$gpu port=$port pid=$pid"
