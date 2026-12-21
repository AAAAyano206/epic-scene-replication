#!/bin/bash
# Single-process capture on Metal. Each range has a finite end.
set -euo pipefail
stage=research/2026-12-18-forge/stage
span() {
    python3 - "$@" <<'PY'
import sys
l,h,step=map(int,sys.argv[1:])
print(','.join(map(str,sorted(range(l,h,step),key=lambda n:(n%5!=0,n)))))
PY
}
for pass in "$@";do
  case "$pass" in
    main) bash "$stage/metal.sh" rushes "$(span 6120 7680 1)" ;;
    left|right) VIEW=$pass MB=0 DELIVER_RATE=24 bash "$stage/metal.sh" "$pass" "$(span 1452 1536 1)" ;;
    flank) LOOK=flank bash "$stage/metal.sh" groundside "$(span 7020 7620 5)" ;;
    wide) LOOK=look bash "$stage/metal.sh" witness "$(span 6720 7680 5)" ;;
    *) exit 1 ;;
  esac
done
