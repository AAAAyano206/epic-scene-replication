#!/bin/bash
set -eu
export STORY=story LOOK=look SPP=14
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([6720,6785,6900,7070,7160,7450,7675,*range(6720,7680,5)]))))')
bash research/2026-12-18-forge/stage/roll.sh "$1" witness
