#!/usr/bin/env bash
# Run in a dedicated working directory with the pinned SGLang environment active.
set -eo pipefail
umask 077
: "${COSMOS_MODEL:?local NVIDIA Cosmos3-Nano-Sim-Transfer snapshot required}"
pair=${1:?two idle GPU indices, comma separated}
port=${2:?local port}
[[ "$pair" =~ ^[0-9]+,[0-9]+$ && "$port" =~ ^[0-9]+$ ]]
for idx in ${pair/,/ };do
  used=$(nvidia-smi -i "$idx" --query-gpu=memory.used --format=csv,noheader,nounits)
  [[ "$used" -lt 64 ]] || { echo "GPU busy";exit 4; }
done
python - "$port" <<'PY'
import sys,socket
for p in range(int(sys.argv[1]), int(sys.argv[1])+4):
    with socket.socket() as s:s.bind(('127.0.0.1',p))
PY
export CUDA_VISIBLE_DEVICES="$pair" SGLANG_AUTO_NUMA_BIND=0 OMP_NUM_THREADS=3
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export TOKENIZERS_PARALLELISM=false
exec timeout --kill-after=30s 1750s sglang serve --model-type diffusion \
  --model-path "$COSMOS_MODEL" --backend sglang --host 127.0.0.1 --port "$port" \
  --master-port "$((port+3))" --scheduler-port "$((port+2))" --warmup-mode off \
  --num-gpus 2 --tp-size 2 --sp-degree 1 --ulysses-degree 1 \
  --attention-backend torch_sdpa --component-residency all=resident --enable-torch-compile false
