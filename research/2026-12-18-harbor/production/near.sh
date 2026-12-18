#!/bin/bash
set -eu
export CRANE=closer FIELD=near HZ=120 SPP=10
case "$2" in
  near-a) export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([6460,6580,6660,6740,6784,6797,6820,6870,6900,6950,*range(6452,6960)]))))');;
  near-b) export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([6990,7030,7068,7072,7090,7120,7150,7200,7290,7350,7460,*range(6960,7466)]))))');;
  *)exit 2;;
esac
bash research/2026-12-18-harbor/production/take.sh "$1" "$2"
