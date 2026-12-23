#!/usr/bin/env bash
set -eo pipefail
tag=$1;shift
port=$1;shift
source ../minimax-h3/env.sh
for num in {1..160};do
  if curl -fs --max-time 3 http://127.0.0.1:$port/health >/dev/null;then break;fi
  sleep 3
done
curl -fs --max-time 3 http://127.0.0.1:$port/health >/dev/null
exec 9>jobs.lock
flock -w 600 9
for pair in "$@";do
 n="${tag}-$pair"
 cond="${tag}-${pair%-*}"
 mkdir -p "$n/in"
 cp -n "inputs/$cond.mp4" "$n/in/depth.mp4"
 cp -n prompt.txt "$n/in/prompt.txt"
 (cd "$n";python ../worker/request.py "$port" depth)
done
