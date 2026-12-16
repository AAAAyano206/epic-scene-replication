#!/usr/bin/env bash
# From a private directory containing the SDK, Vulkan runtime, project runner and compressed scene planes.
set -euo pipefail
gpu="${1:?idle physical device index}"
dir="${2:-plates}"
test "$(nvidia-smi -i "$gpu" --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 80
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/pkg/usr/lib/x86_64-linux-gnu:$PWD:${LD_LIBRARY_PATH:-}"
export VK_ICD_FILENAMES="$PWD/nvidia_icd.json" XDG_RUNTIME_DIR="$PWD/.run"
# The upstream utility uses a 24 Hz frame interval. All samples here are independent 96 Hz renders.
sed 's@1000.0f / 24.0f@1000.0f / 96.0f@' skills/splat-dlss/ngx.cpp > highspeed.cpp
grep -q 'InFrameTimeDeltaInMsec = 1000.0f / 96.0f' highspeed.cpp
g++ -std=c++17 -O2 -DNDEBUG -Isdk/include -Ipkg/usr/include highspeed.cpp sdk/lib/Linux_x86_64/libnvsdk_ngx.a -Lpkg/usr/lib/x86_64-linux-gnu -lvulkan -ldl -lpthread -o highspeed
./highspeed probe "$gpu" 1920 900 > check.log 2>&1
grep -q '^dlss_available=1' check.log
python temporal.py unpack "$dir"
./highspeed run "$gpu" 1280 600 1920 900 "$dir" > draw.log 2>&1
test "$(grep -c '^frame=.*ngx=0x1' draw.log)" -eq 632
python temporal.py encode "$dir"
sha256sum highspeed.mp4 expose.mp4
