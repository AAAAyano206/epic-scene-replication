#!/usr/bin/env bash
set -eo pipefail
umask 077
pair=${1:?GPU pair required}
port=${2:?port required}
model=${3:?model path required}
source ../minimax-h3/env.sh
export CUDA_VISIBLE_DEVICES="$pair" SGLANG_AUTO_NUMA_BIND=0 OMP_NUM_THREADS=3
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
exec timeout --kill-after=30s 1750s sglang serve --model-type diffusion \
  --model-path "$model" --backend sglang --host 127.0.0.1 --port "$port" \
  --master-port "$((port+3))" --scheduler-port "$((port+2))" --warmup-mode off \
  --num-gpus 2 --tp-size 2 --sp-degree 1 --ulysses-degree 1 \
  --attention-backend torch_sdpa --component-residency all=resident --enable-torch-compile false
