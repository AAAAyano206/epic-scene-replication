#!/bin/bash
set -eu
export H3_BASE="$(realpath ../minimax-h3)" RESIDENT_VAE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=1
gpu=$1
p=$((51110+gpu*70))
test ! -f "$p.own"
test "$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)" -gt 110000
nohup setsid bash worker/launch.sh video "$gpu" "$p" "$((p+31))" </dev/null >"boot-$gpu.log" 2>&1 &
echo "$gpu $!"
