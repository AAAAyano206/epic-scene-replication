#!/bin/bash
set -euo pipefail
export FRAMES=$(python3 - "$3" "$4" <<'PY'
import sys
l,h=map(int,sys.argv[1:])
print(','.join(map(str,sorted(range(l,h),key=lambda n:(n%5!=0,n)))))
PY
)
export SPP=${SPP:-16}
bash research/2026-12-21-foundry/stage/roll.sh "$1" "$2"
