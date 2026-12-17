#!/usr/bin/env bash
# Private scratch directory with the local NVIDIA SDK and Vulkan development headers.
set -eo pipefail
export PYTHONPATH="$PWD/deps:${PYTHONPATH:-}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export XDG_RUNTIME_DIR="$PWD/.run" VK_ICD_FILENAMES="$PWD/nvidia_icd.json"
export LD_LIBRARY_PATH="$PWD/pkg/usr/lib/x86_64-linux-gnu:$PWD:${LD_LIBRARY_PATH:-}"
if test "${1:-}" = build;then
 mkdir -p "$XDG_RUNTIME_DIR"
 echo '{"file_format_version":"1.0.0","ICD":{"library_path":"libGLX_nvidia.so.0","api_version":"1.3.204"}}' > nvidia_icd.json
 python3 screen/stream.py skills/splat-dlss/ngx.cpp
 g++ -std=c++17 -O3 -march=native -DNDEBUG -Isdk/include -Ipkg/usr/include runout.cpp sdk/lib/Linux_x86_64/libnvsdk_ngx.a -Lpkg/usr/lib/x86_64-linux-gnu -lvulkan -ldl -lpthread -o runout
 ./runout probe "${2:?free GPU}" 1920 900 > probe.log 2>&1
 grep -E '^dlss_available=1' probe.log
fi
