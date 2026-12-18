#!/bin/bash
set -eu
export CRANE=gantry FIELD=gantry HZ=120 SPP=12 GROUND_CONTACT=1
case "$2" in
  gantry-a) export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([7229,7260,7315,7365,7410,7450,*range(7229,7455)]))))');;
  gantry-b) export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([7455,7500,7545,7590,7635,7679,*range(7455,7680)]))))');;
  *)exit 2;;
esac
bash research/2026-12-18-harbor/production/take.sh "$1" "$2"
