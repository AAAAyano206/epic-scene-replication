#!/bin/bash
set -eu
export PICKUP=1 SCUFF=0 VERSION=7 SPP=12 DRY_WAKE=1
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([462,502,545,562,602,633,656,703,757,807,840,*range(462,546),*range(562,634),*range(656,704),*range(757,841)]))))')
bash research/2026-12-18-harbor/production/render.sh "$1" plate-lock customs
