#!/bin/bash
# One private worker per GPU. Never submit a second request before collecting the first.
set -eo pipefail
source "${H3_BASE:?}/env.sh"
g=$1
p=$((41122+(g-2)*120))
url="http://127.0.0.1:$p"
shift
for ((i=0;i<420;i++)); do
 if curl -sf --max-time 3 "$url/health" >/dev/null;then break;fi
 sleep 3
done
curl -sf --max-time 3 "$url/health" >/dev/null || exit 4
for job in "$@"; do
 eval "$(python worker/configure.py "$g" "$job")"
 test ! -e "logs/$job.receipt" || exit 3
 date +%s >"logs/$job.clock"
 sed -e "s/\"num_inference_steps\": 50,/\"num_inference_steps\": $steps,/" -e "s/\"flow_shift\": 12.0,/\"flow_shift\": $shiftval,/" "$BASE_DIR/generate_video.py" >"client-$g.py"
 text="$(cat prompts/lens.txt) $(sed -n "${n}p" prompts/beats.txt)"
 echo "$job start"
 python "client-$g.py" "$text" --task fl2va --first-frame "clips/pass$n-0.png" --last-frame "clips/pass$n-157.png" --seconds 6 --seed "$seed" --url "$url" --output "$PWD/takes/$job.mp4" > "logs/$job.receipt" 2>&1
 date +%s >>"logs/$job.clock"
 [ "$(grep -c '"event": "guide"' "logs/$job.jsonl")" = "$steps" ]
 echo "$job done"
done
