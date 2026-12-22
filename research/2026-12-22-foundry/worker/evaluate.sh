#!/bin/bash
set -euo pipefail
gpu=$1; shift
export NUMPY_MADVISE_HUGEPAGE=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=1
source ../minimax-h3/env.sh
exec 7>"logs/eval-$gpu.lock"
flock 7
test "$(nvidia-smi -i "$gpu" --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 128
node=$(numactl --hardware | awk '$1=="node" && $3=="free:" && $4>best {best=$4; n=$2} END{print n}')
[[ "$node" =~ ^[0-9]+$ ]]
CUDA_VISIBLE_DEVICES="$gpu" numactl --cpunodebind="$node" --preferred="$node" python worker/flow.py "$@"
