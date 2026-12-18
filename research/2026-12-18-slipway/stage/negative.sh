#!/bin/bash
# Render continuous 120 Hz frames. Sample the central picture in each exposure first.
set -euo pipefail
export STAMPED=${STAMPED-1}
gpu=$1
unit=$2
lo=$3
hi=$4
export LOADS=1 DRY_WAKE=1 DRESS=1 SKY=1.45 EV=.90 SUN=3.86 SHUTTER=.73 SPP=${SPP:-18}
export FRAMES="$(python3 - "$lo" "$hi" <<'PY'
import sys
a,b=map(int,sys.argv[1:]); frames=range(a,b)
print(','.join(str(x) for x in sorted(frames,key=lambda x:(x%5!=0,x))))
PY
)"
bash research/2026-12-18-slipway/stage/roll.sh "$gpu" "$unit"
