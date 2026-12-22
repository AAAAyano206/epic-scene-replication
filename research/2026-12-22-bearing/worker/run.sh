#!/bin/bash
set -eo pipefail
umask 077
export H3_BASE="${H3_BASE:-$(realpath ../minimax-h3)}"
export OMP_NUM_THREADS=2
source "$H3_BASE/env.sh"
gpu=$1
name=$2
strength=$3
test -s "clips/$name.npz"
bash worker/prepare.sh "$name"
for item in entry:0 exit:95;do
 ffmpeg -v error -y -threads 2 -i "clips/$name.mp4" -vf "select=eq(n\,${item#*:}),pad=1344:768:0:72,fillborders=top=72:bottom=72:mode=smear" -frames:v 1 -threads 1 "clips/$name-${item%:*}.png"
done
bash worker/take.sh "$gpu" "$name" "$name" 14 "$strength" 9652242 "$name-entry" "$name-exit" true drive
