#!/bin/bash
set -eu
export PICKUP=1 SCUFF=0 VERSION=7 SPP=13 DRY_WAKE=1 PLANT_LIFT=1
case "$2" in
  plate-bogie) export ANGLE=bogie FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([4,37,63,70,102,117,*range(4,64),*range(70,118)]))))');;
  plate-arches) export ANGLE=arches FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([348,400,432,456,491,*range(348,492)]))))');;
  plate-tower) export ANGLE=tower SCUFF=1 FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([876,920,953,992,1019,*range(876,1020)]))))');;
  plate-primer|plate-stripes) export ANGLE=abrasion SCUFF=1 FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([672,712,731,783,807,842,*range(672,732),*range(783,843)]))))');;
  *)exit 3;;
esac
bash research/2026-12-18-harbor/production/render.sh "$1" "$2" speed
