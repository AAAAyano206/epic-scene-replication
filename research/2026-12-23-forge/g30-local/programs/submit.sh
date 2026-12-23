#!/bin/bash
set -eo pipefail
source ../minimax-h3/env.sh
port=$1
for n in {1..160};do
 if curl -sf --max-time 3 http://127.0.0.1:$port/health >/dev/null;then break;fi
 sleep 3
done
curl -sf --max-time 3 http://127.0.0.1:$port/health >/dev/null
for group in base local offset;do
 d="g30-$group"
 mkdir -p "$d/in"
 cp -n "inputs/$group.mp4" "$d/in/depth.mp4"
 cp -n prompt.txt "$d/in/prompt.txt"
 (cd "$d"; python ../worker/request.py "$port" depth)
done
