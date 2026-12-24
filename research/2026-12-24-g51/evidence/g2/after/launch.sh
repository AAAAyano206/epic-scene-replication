#!/bin/bash
# G50 private worker launcher. Usage: launch.sh GPU PORT MASTER_PORT. No model patches.
set -eo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd)"
base="${H3_BASE:?set H3_BASE}"; source "$base/env.sh"
gpu="${1:?gpu}"; port="${2:?port}"; master="${3:?master}"; host="${H3_HOST:-127.0.0.1}"
[[ "$gpu" =~ ^[0-9]+$ && "$port" =~ ^[0-9]+$ && "$master" =~ ^[0-9]+$ ]] || exit 2
test "$(nvidia-smi -i "$gpu" --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 128 || exit 4
test ! -e "$port.own" || exit 3
export CUDA_VISIBLE_DEVICES="$gpu"
export NUMPY_MADVISE_HUGEPAGE=0
export PYTHONPATH="$PWD/worker:${PYTHONPATH:-}"
# G51 G2 inference guard (unmodified weights/upstream): Reference-First Velocity Winsorization.
export G51_RFVW=1 G51_RFVW_CAP=3.0
export G51_RFVW_LOG="$PWD/logs/rfvw-runtime.jsonl" G51_RFVW_BOOT_LOG="$PWD/logs/rfvw-boot.log"
mkdir -p logs takes clips
echo $$ > "$port.own"
export SGLANG_AUTO_NUMA_BIND=0
# Two native DiTs: transformer=FL2VA, transformer_2=Ref2VA. Layerwise offload to host RAM.
exec numactl --interleave=all timeout --kill-after=40s 5400s sglang serve \
  --model-path "$base/models/MiniMax-H3" --model-variant fl2va+ref2va --num-gpus 1 --tp-size 1 --ulysses-degree 1 \
  --encoder-parallel auto --performance-mode memory --layerwise-offload-components dit,text_encoder,vae \
  --dit-offload-prefetch-size 1 --dit-layerwise-resident-layers 0 --enable-torch-compile false \
  --host "$host" --port "$port" --master-port "$master" > "$port.log" 2>&1
