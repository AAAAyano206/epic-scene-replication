#!/bin/bash
set -eo pipefail
umask 077
source "${H3_BASE:?}/env.sh"
g=$1; name=$2; mode=$3; steps=${4:-14}; anchor=${5:-0.48}; seed=${6:-9652242}; first=${7:-photo}
extra=()
if [ "${8:-}" = exit ];then extra=(--last-frame clips/exit.png);fi
if [ "${8:-}" = rain ];then extra=(--last-frame clips/rain.png);fi
if [ "${8:-}" = paired ];then extra=(--last-frame clips/paired.png);fi
if [ "${8:-}" = end ];then extra=(--last-frame clips/end.png);fi
if [ "${8:-}" = resolved ];then extra=(--last-frame clips/resolved.png);fi
if [ "${8:-}" = settled ];then extra=(--last-frame clips/settled.png);fi
p=$((48610+g*70))
test ! -e "logs/$name.receipt"
url="http://127.0.0.1:$p"
for ((i=0;i<500;i++));do
 if curl -sf --max-time 3 "$url/health" >/dev/null;then break;fi
 sleep 3
done
curl -sf --max-time 3 "$url/health" >/dev/null || exit 4
test -s "clips/$first.png"
if [ "$mode" = free ];then guide=false;else guide=true;test -s "clips/$mode.rgb";fi
echo "{\"name\":\"$name\",\"guide\":$guide,\"clip\":\"$mode.mp4\",\"map\":\"object.npz\",\"first\":0,\"frames\":107,\"anchor\":$anchor,\"early\":${9:-false},\"seed\":$seed,\"steps\":$steps,\"key\":\"$first\",\"last\":\"${8:-none}\"}" >"logs/$name.json"
cp "logs/$name.json" "clips/$g.json"
sed -e "s/\"num_inference_steps\": 50,/\"num_inference_steps\": $steps,/" -e 's/"flow_shift": 12.0,/"flow_shift": 3.8,/' "$H3_BASE/generate_video.py" >"client-$g.py"
date +%s >"logs/$name.clock"
python "client-$g.py" "$(cat "prompts/${10:-lens}.txt")" --task fl2va --first-frame "clips/$first.png" "${extra[@]}" --seconds 4 --seed "$seed" --url "$url" --output "$PWD/takes/$name.mp4" > "logs/$name.receipt" 2>&1
date +%s >>"logs/$name.clock"
if [ "$guide" = true ];then [ "$(grep -c '"event": "guide"' "logs/$name.jsonl")" = "$steps" ];fi
echo "$name done"
