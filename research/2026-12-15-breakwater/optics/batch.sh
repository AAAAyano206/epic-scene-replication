#!/bin/bash
set -euo pipefail
if [ "$#" -ne 3 ]; then
  echo "usage: batch.sh BLENDER SCENE OUTPUT" >&2
  exit 2
fi
blender_bin=$1; scene_file=$2; output_root=$3
script_dir=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$output_root"
first_frame=${FIRST_FRAME:-1}; last_frame=${LAST_FRAME:-337}
gpus=(1 2 3 5 6 7); workers=${#gpus[@]}; pids=()
for worker in "${!gpus[@]}"; do
  gpu=${gpus[$worker]}; first=$((first_frame+worker))
  CUDA_VISIBLE_DEVICES=$gpu "$blender_bin" -b "$scene_file" -P "$script_dir/render.py" -- \
    "$output_root/main" --camera main --first "$first" --last "$last_frame" --stride "$workers" \
    --width 1344 --samples 32 --shutter .42 --resume >"$output_root/main-gpu-$gpu.log" 2>&1 &
  pids+=("$!")
done
status=0
for pid in "${pids[@]}"; do wait "$pid" || status=1; done
exit "$status"
