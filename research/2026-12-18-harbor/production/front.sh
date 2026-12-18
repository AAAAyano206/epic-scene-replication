#!/bin/bash
set -eu
export CRANE=front FIELD=bridge HZ=120 SPP=13 GROUND_CONTACT=1 PINCH=1
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([6750,6769,6776,6784,6791,6802,6810,6823,6840,6849,*range(6750,6850)]))))')
bash research/2026-12-18-harbor/production/take.sh "$1" front
