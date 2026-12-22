#!/bin/bash
set -euo pipefail
export H3_BASE="${H3_BASE:-$(realpath ../minimax-h3)}"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=2
name=$1
case "$name" in
 identity|touch) mode=phase;gain=0.96;;
 memory) mode=held;gain=0.96;;
 *) exit 2;;
esac
test -s clips/gates.npz
bash worker/take.sh 6 "$name" "$mode" 14 "$gain" 9652242 hero end true stunt
