#!/bin/bash
set -euo pipefail
export H3_BASE="${H3_BASE:-$(realpath ../minimax-h3)}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
case "$1" in
 light) gpu=6;gain=0.022;;
 firm) gpu=6;gain=0.047;;
 anchor) gpu=6;gain=0.120;;
 *) exit 2;;
esac
cp clips/motion.npz "clips/$1.npz"
bash worker/take.sh "$gpu" "$1" motion 14 "$gain" 9652242 hero end true timing
