#!/bin/bash
# Fill missing instants of the wide camera around the first impact.
set -euo pipefail
case "$1" in
  nw) gpu=2; begin=6720 ;;
  ne) gpu=3; begin=6780 ;;
  se) gpu=5; begin=6840 ;;
  sw) gpu=6; begin=6900 ;;
  end) gpu=7; begin=6960 ;;
  *) exit 2 ;;
esac
export LOOK=look SPP=24
export FRAMES=$(python3 - "$begin" <<'PY'
import sys
a=int(sys.argv[1])
print(','.join(str(i) for i in range(a,a+60)if i%5))
PY
)
numactl --interleave=2,3 bash research/2026-12-21-foundry/stage/roll.sh "$gpu" "wide-$1"
