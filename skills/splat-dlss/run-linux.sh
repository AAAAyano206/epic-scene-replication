#!/usr/bin/env bash
# Run from a disposable project mirror with locally extracted Vulkan + NGX SDK files.
set -euo pipefail
gpu=${1:?Vulkan GPU index required}
mode=${2:-probe}
case "$mode" in probe|quality|full) ;; *) printf 'Choose probe, quality, or full\n' >&2; exit 2;; esac
s=skills/splat-dlss
mkdir -p .runtime/splats .run result/logs result/shots
chmod 700 .run
export XDG_RUNTIME_DIR="$PWD/.run"
export LD_LIBRARY_PATH="$PWD/pkg/usr/lib/x86_64-linux-gnu:$PWD${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PYTHONPATH="$PWD/deps${PYTHONPATH:+:$PYTHONPATH}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
if [[ -f nvidia_icd.json ]];then export VK_ICD_FILENAMES="$PWD/nvidia_icd.json";fi
file=libnvidia-ngx-dlss.so.310.9.16
[[ -e rel ]] || ln -s sdk/lib/Linux_x86_64/rel rel
for alias in "$file" libnvidia-ngx-dlss.so libnvidia-ngx-dlss.so.1; do
  [[ -e "$alias" ]] || ln -s "rel/$file" "$alias"
done
echo "30982c937afed85c96b8d313323de9a650a2eec6de1bb0f714b21750f4ce98f6  rel/$file" | sha256sum -c -
echo 'd3c50bb0d9624fc35e502a8e929b8fc1e2b505017ebdb84c0d5b627e11a235df  sdk/libnvsdk_ngx.a' | sha256sum -c -
g++ -std=c++17 -O2 -DNDEBUG -Isdk/include -Ipkg/usr/include "$s/ngx.cpp" sdk/libnvsdk_ngx.a -Lpkg/usr/lib/x86_64-linux-gnu -lvulkan -ldl -lpthread -o ngx
./ngx probe "$gpu" 1920 960 > probe.log 2>&1
grep -E '^(vulkan_devices|device\[|dlss_available|optimal mode)' probe.log
grep -q '^dlss_available=1' probe.log
[[ "$mode" != probe ]] || exit 0
for d in frames dlaa matched;do
 if [[ -e "$d" ]];then echo "Use a fresh scratch mirror to preserve existing $d." >&2;exit 1;fi
done
base=(-O3 -march=native -std=c++17 -fPIC -ffast-math -shared -pthread skills/vehicle-splats/splat.cpp)
g++ "${base[@]}" -o .runtime/splats/render.dylib
g++ "${base[@]}" -DSPLAT_FILTER_VARIANCE=0.1333333333f -o .runtime/splats/tight.dylib
run_ngx(){
 local folder=$1 width=$2 height=$3 log=$4
 ./ngx run "$gpu" "$width" "$height" 1920 960 "$folder" > "$log" 2>&1
 [[ $(grep -c '^frame=.* ngx=0x1 ' "$log") -eq 360 ]]
}
if [[ "$mode" == full ]];then
 python3 "$s/input.py" frames --workers 10
 run_ngx frames 1280 640 full.log
 python3 "$s/input.py" dlaa --width 1920 --workers 8 --no-bench
 run_ngx dlaa 1920 960 dlaa.log
fi
PAIRED_LANCZOS=1 SPLAT_LIB=tight.dylib python3 "$s/input.py" matched --workers 9 --no-bench
run_ngx matched 1280 640 matched.log
if [[ "$mode" == full ]];then
 python3 "$s/compare.py" metrics
 python3 "$s/compare.py" matched_lanczos matched_dlss dlaa native comparison
else
 python3 "$s/compare.py" matched_dlss matched_lanczos
fi
sha256sum result/*.mp4 > result/logs/downloads.sha256
