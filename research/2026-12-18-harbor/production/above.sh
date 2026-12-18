#!/bin/bash
set -eu
export CRANE=overpass FIELD=above HZ=120 SPP=12 GROUND_CONTACT=1
case "$2" in
  above-a) export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([7025,7069,7095,7120,7160,7200,7265,7315,7350,*range(7025,7355)]))))');;
  above-b) export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([7355,7390,7430,7490,7560,7679,*range(7355,7680)]))))');;
  *)exit 2;;
esac
bash research/2026-12-18-harbor/production/take.sh "$1" "$2"
