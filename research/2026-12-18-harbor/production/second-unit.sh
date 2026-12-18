#!/bin/bash
set -euo pipefail
export PICKUP=1 SCUFF=1 VERSION=7 SPP=${SPP:-12}
case "$2" in
    plate-detail)
        export HZ=24
        export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([14,52,84,93,110,648,673,1020,1088,1452,1490,1535,*range(12,48),*range(52,112),*range(648,696),*range(1020,1092),*range(1452,1536)]))))')
        ;;
    check-bend)
        export HZ=120 BENCH=1 DRY_WAKE=1
        export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([3840,3950,4070,4150,4280,*range(3840,4320)]))))') ;;
    check-day)
        export HZ=120 BENCH=1
        export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([5520,5610,5710,3850,4020,4210,*range(5520,5760),*range(3840,4320)]))))') ;;
    check-night)
        export HZ=120 BENCH=1 NIGHT=1 EV=1.10 SKY=.046 SUN=.004
        export FRAMES=$(python3 -c 'print(",".join(map(str,dict.fromkeys([5520,5610,5710,*range(5520,5760)]))))') ;;
    *) exit 2;;
esac
bash research/2026-12-18-harbor/production/render.sh "$1" "$2" unit
