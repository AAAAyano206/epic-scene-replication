#!/bin/bash
# G49 private worker launcher on B. Usage: launch.sh GPU PORT MASTER_PORT
set -eo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd)"
base="${H3_BASE:?set H3_BASE to the H3 installation}"
source "$base/env.sh"
gpu="${1:?gpu}"; port="${2:?port}"; master="${3:?master}"
host="${H3_HOST:?set H3_HOST to the loopback/bind host for the private worker}"
[[ "$gpu" =~ ^[0-9]+$ && "$port" =~ ^[0-9]+$ && "$master" =~ ^[0-9]+$ ]] || exit 2
test "$(nvidia-smi -i "$gpu" --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 64 || exit 4
test ! -e "$port.own" || exit 3
export CUDA_VISIBLE_DEVICES="$gpu"
placement=(--layerwise-offload-components dit,text_encoder,vae)
if [[ "${RESIDENT_VAE:-0}" = 1 ]]; then
    placement=(--layerwise-offload-components dit,text_encoder --vae-cpu-offload false)
fi
mkdir -m 700 "patch-$port"
cp "$here/sitecustomize.py" "patch-$port/sitecustomize.py"
export NUMPY_MADVISE_HUGEPAGE=0
export GUIDE_DEVICE="$gpu"
export PYTHONPATH="$PWD/worker:$PWD/patch-$port:${PYTHONPATH:-}"
args=(--model-path "$base/models/MiniMax-H3" --model-variant fl2va --num-gpus 1 --tp-size 1 --ulysses-degree 1
    --encoder-parallel auto --performance-mode memory "${placement[@]}"
    --dit-offload-prefetch-size 1 --dit-layerwise-resident-layers 0 --enable-torch-compile false)
echo $$ > "$port.own"
export SGLANG_AUTO_NUMA_BIND=0
exec numactl --interleave=all timeout --kill-after=40s 5400s sglang serve "${args[@]}" --host "$host" --port "$port" --master-port "$master" > "$port.log" 2>&1
