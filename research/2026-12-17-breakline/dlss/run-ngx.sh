#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "$0")/../../.." && pwd)
input=${1:?usage: run-ngx.sh INPUT_DIRECTORY [GPU_INDEX]}
gpu=${2:-6}
runtime=${DLSS_RUNTIME:-"$root/.runtime/roll-dlss"}
sdk=${DLSS_SDK_ROOT:-"$runtime/sdk"}
source=${NGX_SOURCE:-"$root/skills/splat-dlss/ngx.cpp"}
fps=${FPS:-120}
in_w=${INPUT_WIDTH:-1280}
in_h=${INPUT_HEIGHT:-560}
out_w=${OUTPUT_WIDTH:-1920}
out_h=${OUTPUT_HEIGHT:-840}

[[ $fps =~ ^[1-9][0-9]*$ ]] || { printf 'FPS must be a positive integer\n' >&2; exit 2; }
[[ -f "$source" ]] || { printf 'Missing NGX source %s\n' "$source" >&2; exit 2; }
[[ -f "$sdk/include/nvsdk_ngx.h" ]] || { printf 'Missing SDK headers under %s\n' "$sdk" >&2; exit 2; }
static="$sdk/libnvsdk_ngx.a"
[[ -f "$static" ]] || static="$sdk/lib/libnvsdk_ngx.a"
[[ -f "$static" ]] || { printf 'Missing libnvsdk_ngx.a under %s\n' "$sdk" >&2; exit 2; }
snippet=$(find "$sdk" -type f -name 'libnvidia-ngx-dlss.so.*' -print -quit)
[[ -n "$snippet" ]] || { printf 'Missing authorized DLSS runtime under %s\n' "$sdk" >&2; exit 2; }

mkdir -p "$runtime/build" "$runtime/run" "$runtime/rel" "$runtime/logs"
chmod 700 "$runtime" "$runtime/run"
cp "$source" "$runtime/build/ngx.cpp"
perl -0pi -e "s#1000\.0f / 24\.0f#1000.0f / ${fps}.0f#g" "$runtime/build/ngx.cpp"
grep -q "1000.0f / ${fps}.0f" "$runtime/build/ngx.cpp"
if [[ ${STREAM_INPUT:-0} == 1 ]]; then
  perl -0pi -e 's/#include <cstring>/#include <cstring>\n#include <cstdlib>\n#include <thread>/' "$runtime/build/ngx.cpp"
  perl -0pi -e 's#(std::vector<char> read_exact\(const fs::path& path, uint64_t expected\) \{\n)#$1  for (unsigned attempt = 0; attempt < 216000 && !fs::exists(path); ++attempt)\n    std::this_thread::sleep_for(std::chrono::milliseconds(100));\n#' "$runtime/build/ngx.cpp"
  perl -0pi -e 's#(    double milliseconds =)#    if (std::getenv("DLSS_CONSUME_INPUTS")) {\n      for (const char* suffix : {".rgba", ".depth", ".mv"}) fs::remove(directory / (frame.stem + suffix));\n    }\n$1#' "$runtime/build/ngx.cpp"
  grep -q '216000' "$runtime/build/ngx.cpp"
  grep -q 'DLSS_CONSUME_INPUTS' "$runtime/build/ngx.cpp"
fi
snippet_target="$runtime/rel/$(basename "$snippet")"
if [[ ! -e "$snippet_target" ]] || [[ $(readlink -f "$snippet") != $(readlink -f "$snippet_target") ]]; then
  ln -sfn "$snippet" "$snippet_target"
fi
ln -sfn "$runtime/rel/$(basename "$snippet")" "$runtime/libnvidia-ngx-dlss.so"

vulkan_prefix=${VULKAN_PREFIX:-"$runtime/pkg/usr"}
g++ -std=c++17 -O2 -DNDEBUG -I"$sdk/include" -I"$vulkan_prefix/include" \
  "$runtime/build/ngx.cpp" "$static" -L"$vulkan_prefix/lib/x86_64-linux-gnu" \
  -Wl,-rpath,"$vulkan_prefix/lib/x86_64-linux-gnu" -lvulkan -ldl -lpthread -o "$runtime/build/ngx"

export XDG_RUNTIME_DIR="$runtime/run"
export LD_LIBRARY_PATH="$vulkan_prefix/lib/x86_64-linux-gnu:$runtime${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
if [[ ${CONSUME_INPUTS:-0} == 1 ]]; then export DLSS_CONSUME_INPUTS=1; fi
cd "$runtime"
"$runtime/build/ngx" probe "$gpu" "$out_w" "$out_h" >"$runtime/logs/probe.log" 2>&1
grep -E '^(vulkan_devices|device\[|dlss_available|optimal mode)' "$runtime/logs/probe.log"
grep -q '^dlss_available=1' "$runtime/logs/probe.log"
"$runtime/build/ngx" run "$gpu" "$in_w" "$in_h" "$out_w" "$out_h" "$input" >"$runtime/logs/run.log" 2>&1
frames=$(grep -cvE '^(#|$)' "$input/frames.txt")
success=$(grep -c '^frame=.* ngx=0x1 ' "$runtime/logs/run.log")
[[ "$frames" -eq "$success" ]] || { printf 'NGX succeeded for %s/%s frames\n' "$success" "$frames" >&2; exit 1; }
printf 'NGX succeeded for %s/%s frames at %s fps\n' "$success" "$frames" "$fps"
