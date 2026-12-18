#!/bin/bash
set -eu
export HZ=120 PICKUP=1 SCUFF=1 VERSION=7 SPP=12 DRY_WAKE=1 BENCH=1 DIVERSION=1
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([2220,2350,2520,2650,2700,2820,2970,3059,*range(2220,3060)]))))')
bash research/2026-12-18-harbor/production/render.sh "$1" check-linked unit
