#!/usr/bin/env bash
set -euo pipefail

gpu=${1:?Vulkan GPU index required}
base=research/2026-12-16-contact/splats
python=${PYTHON:-python3}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$PWD/deps${PYTHONPATH:+:$PYTHONPATH}"
export LD_LIBRARY_PATH="$PWD/pkg/usr/lib/x86_64-linux-gnu:$PWD${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
if [[ -n "${H3_BASE:-}" ]]; then
  export LD_LIBRARY_PATH="$H3_BASE/tools/ffmpeg-root/usr/lib/x86_64-linux-gnu:$H3_BASE/tools/ffmpeg-root/usr/lib/x86_64-linux-gnu/pulseaudio:$H3_BASE/tools/ffmpeg-root/usr/lib/x86_64-linux-gnu/blas:$H3_BASE/tools/ffmpeg-root/usr/lib/x86_64-linux-gnu/lapack:$H3_BASE/tools/ffmpeg-root/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
fi
export XDG_RUNTIME_DIR="$PWD/.run"
export SPLAT_LIB="$PWD/.runtime/splats/contact.so"
export FFMPEG="${FFMPEG:-ffmpeg}"
if [[ -f nvidia_icd.json ]]; then
  export VK_ICD_FILENAMES="$PWD/nvidia_icd.json"
fi
mkdir -p .runtime/splats .run
chmod 700 .run

g++ -O3 -march=native -std=c++17 -fPIC -ffast-math -shared -pthread \
  -DSPLAT_FILTER_VARIANCE=0.1333333333f skills/vehicle-splats/splat.cpp \
  -o "$SPLAT_LIB"
g++ -std=c++17 -O2 -DNDEBUG -Isdk/include -Ipkg/usr/include \
  skills/splat-dlss/ngx.cpp sdk/libnvsdk_ngx.a \
  -Lpkg/usr/lib/x86_64-linux-gnu -lvulkan -ldl -lpthread -o ngx

file=libnvidia-ngx-dlss.so.310.9.16
ln -sfn "sdk/lib/Linux_x86_64/rel/$file" "$file"
ln -sfn "$file" libnvidia-ngx-dlss.so
ln -sfn "$file" libnvidia-ngx-dlss.so.1
./ngx probe "$gpu" 1152 648 > probe.log 2>&1
grep -q '^dlss_available=1' probe.log

for view in overhead chase; do
  "$python" "$base/render.py" paint "$view"
  ./ngx run "$gpu" 768 432 1152 648 "$view" > "$view-ngx.log" 2>&1
  test "$(grep -c '^frame=.* ngx=0x1 ' "$view-ngx.log")" -eq 158
  "$python" "$base/render.py" encode "$view"
done
sha256sum *-dlss.mp4 *-bilinear.mp4 > outputs.sha256
