#!/bin/bash
set -eu
export CRANE=bridge FIELD=bridge HZ=120 SPP=12 GROUND_CONTACT=1
case "$2" in
  bridge-a) export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([6785,6878,6924,6978,7012,7044,7069,7090,7115,*range(6785,7120)]))))');;
  bridge-b) export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([7120,7160,7190,7220,7275,7315,7365,7410,7455,*range(7120,7456)]))))');;
  *)exit 2;;
esac
bash research/2026-12-18-harbor/production/take.sh "$1" "$2"
