#!/bin/bash
set -eu
export CRANE=landing FIELD=ground HZ=120 SPP=12 GROUND_CONTACT=1
case "$2" in
  landing-a) export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([6452,6550,6725,6784,6805,6840,6853,*range(6452,6860)]))))');;
  landing-b) export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([6860,6890,6940,7000,7069,7095,7120,7160,7200,7265,*range(6860,7270)]))))');;
  landing-c) export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([7270,7340,7410,7490,7560,7679,*range(7270,7680)]))))');;
  *)exit 2;;
esac
bash research/2026-12-18-harbor/production/take.sh "$1" "$2"
