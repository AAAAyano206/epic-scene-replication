#!/bin/bash
set -eu
a=.runtime/foundry12;g=$1;n=$2
if card=$(SERVER=second-s bash $a/r 'nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader,nounits|awk -F, "\$2<64 && \$3<5{print \$1;exit}"') && [[ $card =~ ^[0-7]$ ]];then
  host=second-s
else
  host=s;card=7
fi
test_program(){
  SERVER="$1" bash $a/r "set -e;source ../minimax-h3/env.sh; test \$(nvidia-smi -i $2 --query-gpu=memory.used --format=csv,noheader,nounits) -lt 64; export CUDA_VISIBLE_DEVICES=$2 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1; node=\$(numactl --hardware|awk '\$1==\"node\" && \$3==\"free:\" && \$4>best{best=\$4;n=\$2} END{print n}');numactl --preferred=\$node python worker/test-hook.py $n" >"research/2026-12-22-foundry/$g/evidence/$n-test.json"
}
if ! test_program "$host" "$card";then
  test "$host" = second-s
  host=s;card=7
  test_program "$host" "$card"
fi
echo "test $host $card"
