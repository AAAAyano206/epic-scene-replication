#!/bin/bash
set -eo pipefail
export H3_BASE=$(realpath ../minimax-h3)
source "$H3_BASE/env.sh"
D="$PWD/research/2026-12-18-grit"
G="$PWD/.runtime/grit"
sourcefile="$PWD/research/2026-12-18-slipway/outputs/impact-action.mp4"
cd "$G"
read name start seconds strength steps seed <<< "$2"
port="$1"
if [[ -n "${4:-}" ]];then sourcefile="$G/scans/$4.mp4";fi
test ! -e "$name.receipt"
for ((k=0;k<215;k++));do
  if curl -fs --max-time 3 "http://127.0.0.1:$port/health" >/dev/null;then break;fi
  sleep 3
done
curl -fs --max-time 3 "http://127.0.0.1:$port/health" >/dev/null || exit 3
"$H3_BASE/tools/ffmpeg" -v error -y -ss "$(python -c "print($start/24)")" -i "$sourcefile" -frames:v 1 "$name.png"
sed -e "s/\"num_inference_steps\": 50,/\"num_inference_steps\": $steps,/" "$H3_BASE/generate_video.py" > "client-$port.py"
count=$(python -c "import math;print(math.ceil((24*$seconds-5)/17)*17+5)")
"$H3_BASE/tools/ffmpeg" -v error -threads 2 -y -ss "$(python -c "print($start/24)")" -i "$sourcefile" -filter_threads 2 -vf 'scale=1536:672:flags=lanczos,tpad=stop_mode=clone:stop_duration=2' -pix_fmt rgb24 -frames:v "$count" -f rawvideo "$name.rgb"
printf '{"start":%d,"strength":%s,"source":"%s","name":"%s","seed":%d}\n' "$start" "$strength" "$sourcefile" "$name" "$seed" > "$port.json"
trap 'rm -f "$port.json" "$name.rgb"' EXIT
date +%s > "$name.clock"
python "client-$port.py" "$(cat "$D/prompts/$3.txt")" --task fl2va --first-frame "$PWD/$name.png" --seconds "$seconds" --aspect-ratio 16:7 --seed "$seed" --url "http://127.0.0.1:$port" --output "$PWD/$name.mp4" > "$name.receipt" 2>&1
date +%s >> "$name.clock"
