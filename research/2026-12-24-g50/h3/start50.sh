#!/bin/bash
# Start a G50 server: start50.sh GPU PORT. Only invoked inside our own private scratch.
set -eu
: "${H3_BASE:?set H3_BASE to the read-only upstream MiniMax-H3 install}"
: "${H3_HOST:=127.0.0.1}"
export H3_BASE H3_HOST
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=1
gpu="${1:?gpu}"; port="${2:?port}"
test ! -e "$port.own"
test "$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)" -gt 160000
nohup setsid bash worker/launch.sh "$gpu" "$port" "$((port + 31))" </dev/null > "boot-$port.log" 2>&1 &
pid=$!
echo "$gpu $port $pid" >> logs/servers.txt
echo "started gpu=$gpu port=$port pid=$pid"
