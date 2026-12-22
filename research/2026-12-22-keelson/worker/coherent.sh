#!/bin/bash
set -euo pipefail
export H3_BASE="${H3_BASE:-$(realpath ../minimax-h3)}"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=2
# Retake plus a common early photographic prior.
bash worker/take.sh 6 coherent held 14 0.96 9652242 hero end true timing
