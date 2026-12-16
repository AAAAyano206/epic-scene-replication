#!/usr/bin/env bash
# Run inside a prepared splat-dlss build directory with the Vulkan runtime and NGX libraries staged.
set -euo pipefail
gpu=${1:?device}
folder=${2:?input directory}
py=${PYTHON:-python3}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/pkg/usr/lib/x86_64-linux-gnu:$PWD:${LD_LIBRARY_PATH:-}"
if [[ -f nvidia_icd.json ]];then export VK_ICD_FILENAMES="$PWD/nvidia_icd.json";fi
./ngx probe "$gpu" 1920 900 >"$folder/test.log" 2>&1
grep -q '^dlss_available=1' "$folder/test.log"
"$py" "$folder/unpack.py" input "$folder"
./ngx run "$gpu" 1280 600 1920 900 "$folder" >"$folder/draw.log" 2>&1
test "$(grep -c '^frame=.*ngx=0x1' "$folder/draw.log")" = 158
"$py" "$folder/unpack.py" encode "$folder"
sha256sum "$folder/sampled.mp4"
