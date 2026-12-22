#!/bin/bash
set -euo pipefail
gpu=$1; shift
export NUMPY_MADVISE_HUGEPAGE=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=1
source ../minimax-h3/env.sh
exec 7>"logs/eval-$gpu.lock"
flock 7
test "$(nvidia-smi -i "$gpu" --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 128
CUDA_VISIBLE_DEVICES="$gpu" numactl --cpunodebind=2 --membind=2 python worker/flow.py "$@"
