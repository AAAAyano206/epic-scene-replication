#!/bin/bash
set -euo pipefail
export FORGE=$PWD/.runtime/forge
export GRIT_ROOT=$PWD/.runtime/grit
export HARBOR=$PWD/research/2026-12-18-harbor
export SLIP=$PWD/research/2026-12-18-slipway
export T=$PWD/.runtime/slipway
export ROOTPACK=$FORGE/story/research/2026-12-17-switchyard
export POWDER=$PWD/.runtime/switchyard/powder
export SLIP_CACHE=$PWD/research/2026-12-18-grit/solve/mechanics-cache.npz
export DEST=$FORGE/$1 FRAMES=$2
export PROOF=hero HZ=${DELIVER_RATE:-120} WIDTH=1344 HEIGHT=588 SPP=${SPP:-8} GROUND_CONTACT=1 PINCH=1
export PICKUP=1 SCUFF=1 VERSION=7 CRANE=${LOOK:-boom} ZOUT=1
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export STAMPED=1 LOADS=1 DRY_WAKE=1 DRESS=1 SKY=.78 EV=.63 SUN=2.87 SHUTTER=.76 LOCAL_GPU=1
mkdir -p "$DEST"
exec nice -n 14 .runtime/gl/bin/python -u research/2026-12-18-forge/stage/entry.py > "$DEST/daily.log" 2>&1
