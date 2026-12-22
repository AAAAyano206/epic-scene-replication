#!/bin/bash
set -euo pipefail
export H3_BASE="${H3_BASE:-$(realpath ../minimax-h3)}"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=2
# Change only the language condition relative to Memory.
bash worker/take.sh 6 retake held 14 0.96 9652242 hero end true timing
