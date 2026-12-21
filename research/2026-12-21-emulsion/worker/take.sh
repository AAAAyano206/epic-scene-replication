#!/usr/bin/env bash
# One local worker per free device. Never re-submit a take with a receipt.
set -eo pipefail
source "${H3_BASE:?}/env.sh"
mode=$1
port=$2
shift 2
url="http://127.0.0.1:$port"
for ((i=0;i<195;i++)); do
  if curl -sf --max-time 4 "$url/health" >/dev/null;then break;fi
  sleep 3
done
curl -sf --max-time 5 "$url/health" >/dev/null || exit 4
mkdir -p stills logs takes
if [[ $mode == video ]]; then
  sed -e 's/"num_inference_steps": 50,/"num_inference_steps": 4,/' "$BASE_DIR/generate_video.py" > "client-$port.py"
fi
for n in "$@"; do
  read -r pic seed sec first < "prompts/$n.args"
  id=$n-$mode
  ! test -e "logs/$id.receipt" || exit 3
  date +%s >"logs/$id.clock"
  echo "$id start $(date +%s)"
  if [[ $mode == image ]];then
    python "$BASE_DIR/generate_image.py" "$(cat "prompts/$n-image.txt")" --size 1344x768 --min-generation-area 1032192 --seed "$pic" --url "$url" --output "$PWD/stills/$n.png" >"logs/$id.receipt" 2>&1
  else
    test -s "stills/$first.png"
    extra=()
    if [[ "$n" = transfer ]];then extra=(--last-frame stills/end.png);fi
    python "client-$port.py" "${extra[@]}" "$(cat "prompts/$n.txt")" --task fl2va --first-frame "stills/$first.png" --seconds "$sec" --seed "$seed" --url "$url" --output "$PWD/takes/$n.mp4" > "logs/$id.receipt" 2>&1
  fi
  date +%s >>"logs/$id.clock"
  echo "$id done $(date +%s)"
done
