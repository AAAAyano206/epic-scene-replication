#!/bin/bash
# Use a private copy of the Crosshaul inference scripts. One bounded worker, no daemon.
set -euo pipefail
gpu=$1;port=$2;shift 2
test -n "$H3_BASE"
test ! -e "$port.own"
test "$(nvidia-smi -i "$gpu" --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 64
export OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1
test ! -e "logs/$1-video.receipt"
sed -i -e 's/--enable-torch-compile false)/--enable-torch-compile false --pin-cpu-memory false)/' -e 's/4250s/13800s/' worker/launch.sh
grep -q -- '--pin-cpu-memory false' worker/launch.sh
exec numactl --interleave=2,3 taskset -c 80-95 bash production/job.sh video "$gpu" "$port" "$@"
