#!/bin/bash
set -eu
export CRANE=bridge FIELD=bridge HZ=120 SPP=12 GROUND_CONTACT=1 PINCH=1
if [ "$2" = underside ] || [ "$2" = sill ];then
    export CRANE="$2" FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([7054,7068,7070,7076,7081,7085,7090,7099,7108,7116,*range(7040,7140)]))))')
else
    export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([6775,6784,6795,7066,7069,7078,7081,7094,7104,7117,*range(6768,6802),*range(7062,7121)]))))')
fi
bash research/2026-12-18-harbor/production/take.sh "$1" "$2"
