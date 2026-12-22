#!/bin/bash
set -eo pipefail
umask 077
export H3_BASE="${H3_BASE:-$(realpath ../minimax-h3)}"
export OMP_NUM_THREADS=2
source "$H3_BASE/env.sh"
bash worker/prepare.sh finish
for item in entry:0 exit:95;do
 ffmpeg -v error -y -threads 2 -i clips/finish.mp4 -vf "select=eq(n\,${item#*:}),pad=1344:768:0:72,fillborders=top=72:bottom=72:mode=smear" -frames:v 1 -threads 1 "clips/${item%:*}.png"
done
bash worker/take.sh "${1:-6}" finish finish 14 0.063 9652242 entry exit true retake
