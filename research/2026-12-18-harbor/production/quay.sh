#!/bin/bash
set -eu
export PICKUP=1 VERSION=7 SCUFF=0 SPP=14
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([12,32,56,72,98,130,191,225,257,*range(12,60),*range(72,132),*range(189,261)]))))')
bash research/2026-12-18-harbor/production/render.sh "$1" plate-quay quay
