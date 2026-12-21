#!/bin/bash
# Finite, bounded work ranges. Do not start on a GPU that has another project's process.
set -euo pipefail
root=research/2026-12-21-foundry/stage
render() {
  local gpu=$1 tag=$2 begin=$3 end=$4 lens=$5 step=$6
  export LOOK=$lens SPP=24
  export FRAMES=$(python3 - "$begin" "$end" "$step" <<'PY'
import sys
a,b,d=map(int,sys.argv[1:])
print(','.join(map(str,sorted(range(a,b,d),key=lambda k:(k%5!=0,k)))))
PY
)
  if [[ $lens == left || $lens == right ]]; then export VIEW=$lens LOOK=boom MB=0 DELIVER_RATE=24; fi
  if [[ $begin -lt 6760 && $lens == boom ]];then export BASELINE=1;fi
  numactl --interleave=2,3 bash "$root/roll.sh" "$gpu" "$tag"
}
case "$1" in
  approach) render 2 approach 6120 6340 boom 1 ;;
  part) render 3 part 6340 6560 boom 1 ;;
  pivot) render 5 pivot 6560 6760 boom 1 ;;
  hook) render 2 hook 6760 6940 boom 1 ;;
  swing) render 3 swing 6940 7120 boom 1 ;;
  turn) render 5 turn 7120 7300 boom 1 ;;
  pull) render 6 pull 7300 7490 boom 1 ;;
  out) render 7 out 7490 7680 boom 1 ;;
  scrub) render 6 scrub 7020 7220 flank 1 ;;
  roof) render 7 roof 7220 7420 flank 1 ;;
  stop) render 5 stop 7420 7620 flank 1 ;;
  witness) render 2 witness 6720 7680 look 5 ;;
  left|right) render 3 "$1" 1452 1536 "$1" 1 ;;
  *) exit 2 ;;
esac
