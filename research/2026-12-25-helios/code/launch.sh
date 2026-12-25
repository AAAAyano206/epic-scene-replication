#!/bin/bash
# Invoke in staging directory, with a single available CUDA device and no server.
set -euo pipefail
: "${KREA_HOME:?provide existing Krea runtime root}"
g=$1;shift
exec 9>"$KREA_HOME/logs/gpu-$g.lock"
flock -n 9 || exit 40
uuid=$(nvidia-smi -i "$g" --query-gpu=uuid --format=csv,noheader)
if nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -Fxq "$uuid";then exit 41;fi
export CUDA_VISIBLE_DEVICES="$uuid" KREA_GPU_INDEX="$g" CUDA_DEVICE_ORDER=PCI_BUS_ID
export KREA_COMFY="$KREA_HOME/deps/ComfyUI" KREA_MODELS="$KREA_HOME/models"
export PYTHONPATH="$KREA_HOME/app:$KREA_HOME/h3-image-deps" HF_HUB_OFFLINE=1
export PYTHONNOUSERSITE=1 OMP_NUM_THREADS=5 OPENBLAS_NUM_THREADS=5 MKL_NUM_THREADS=5
export XDG_CACHE_HOME="$PWD/.cache/$g" TORCH_HOME="$PWD/.cache/$g/torch"
export TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1
exec "$KREA_HOME/venv/bin/python" -B -s -u "$@"
