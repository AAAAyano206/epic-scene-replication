#!/bin/sh
# Run from the project root. One Cycles process. Resume only verified pictures.
set -eu
export VECLIB_MAXIMUM_THREADS=1
p=.runtime/gl/bin/python
s=skills/harbor-cascade
frames=$("$p" -c 'a=[147,374,417,66,128,244,387,475,434,413,340,219,38,301,366,190,459,13,329,287,98,109,132,149,154,202,236,248,273,309,319,348,361,373,378,395,404,414,418,420,449,450,466,479];print(*a,*(i for i in range(480) if i not in a))')
"$p" "$s/photograph.py" --scene locked --tag master --width 1280 --spp 6 --frames $frames
