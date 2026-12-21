#!/bin/bash
set -euo pipefail
export STORY=story MB=0 DELIVER_RATE=24 SPP=16
export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([1452,1490,1535,*range(1452,1536)]))))')
for v in left right;do
  VIEW=$v bash research/2026-12-18-forge/stage/roll.sh "$1" "$v"
done
