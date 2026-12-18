#!/bin/bash
set -euo pipefail
export PICKUP=1 VERSION=7 SCUFF=1 SPP=${SPP:-12}
export FRAMES=$(python3 -c 'print(",".join(str(i) for a,b in [(0,120),(264,432),(816,960),(1062,1224)] for i in range(a,b)))')
bash research/2026-12-18-harbor/production/render.sh "$1" "$2" pursuit
