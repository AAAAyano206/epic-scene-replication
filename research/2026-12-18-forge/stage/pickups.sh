#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES=$1
export LD_LIBRARY_PATH=$PWD/apt/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}
export HARBOR=$PWD/research/2026-12-18-harbor SLIP=$PWD/research/2026-12-18-slipway T=$PWD/.runtime/slipway
export ROOTPACK=$PWD/research/2026-12-17-switchyard POWDER=$PWD/.runtime/switchyard/powder
export FORGE=$PWD/.runtime/forge
export DEST=$FORGE/$2 HZ=24 SPP=16 WIDTH=1344 HEIGHT=588
export OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1 PICKUP=1 SCUFF=0 DRY_WAKE=1 VERSION=7
export SKY=.78 EV=.63 SUN=2.87 SHUTTER=.51
case "$2" in
  throat) export PROOF=patrol OPEN_SPAN=1;;
  bogie) export PROOF=speed PLANT_LIFT=1 ANGLE=bogie;;
esac
export FRAMES=$(python3 - "$2" <<'PY'
import json,sys
if sys.argv[1]=='throat':
 ids=[8,44,86,135,215,305,*range(8,92),*range(102,270),*range(275,347)]
else:ids=[4,38,76,109,*range(4,64),*range(70,118)]
print(','.join(map(str,dict.fromkeys(ids))))
PY
)
mkdir -p "$DEST"
test "$(nvidia-smi -i "$1" --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 64 || exit 4
exec ./blender -b --factory-startup -t 7 --python-exit-code 1 -P "$PWD/research/2026-12-18-forge/stage/pickups.py" >"$DEST/daily.log" 2>&1
