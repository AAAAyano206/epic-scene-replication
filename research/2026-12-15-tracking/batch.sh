#!/usr/bin/env bash
# Run in the isolated work directory containing app, local dependencies, and the packed scene.
set -euo pipefail
export LD_LIBRARY_PATH="$PWD/local/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"
export OPENBLAS_NUM_THREADS=1
gpus=("$@")
count=${#gpus[@]}
(( count > 0 ))
for gpu in "${gpus[@]}"; do
    mem=$(nvidia-smi -i "$gpu" --query-gpu=memory.used --format=csv,noheader,nounits)
    busy=$(nvidia-smi -i "$gpu" --query-gpu=utilization.gpu --format=csv,noheader,nounits)
    if (( mem > 64 || busy > 1 )); then echo "busy GPU $gpu"; exit 1; fi
done
start=$(date +%s)
pids=()
for (( j=0; j<count; j++ )); do
    gpu=${gpus[j]}
    CUDA_VISIBLE_DEVICES="$gpu" app/blender -b tracking.blend -t 8 --python-exit-code 1 -P render.py -- master 1920 56 "$j" 479 "$count" > "worker-$j.log" 2>&1 &
    pids+=("$!")
done
fail=0
for id in "${pids[@]}"; do wait "$id" || fail=1; done
echo "elapsed=$(($(date +%s) - start))s" | tee elapsed.txt
test "$fail" -eq 0
test "$(find master -name '*.png' | wc -l)" -eq 480

