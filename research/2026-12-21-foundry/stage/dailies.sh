#!/bin/bash
set -euo pipefail
f=research/2026-12-21-foundry
q=.runtime/foundry
py=.runtime/gl/bin/python
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
p="$f/stage"
o="$f/outputs"
e="$f/evidence"
mkdir -p "$e" "$o"
case "$1" in
  rough)
    "$py" "$p/printlab.py" "$q/rushes" finish 6120 7680 5
    "$py" "$p/edition.py" rough
    "$py" "$p/contact.py" "$q/rough.mp4" "$q/dailies.jpg" 4 320 0 25 55 72 92 115 128 132 133 137 141 146 151 161 178 186 189 191 196 200 207 215 227 236 250 270 290 311
    ;;
  native)
    "$py" "$p/printlab.py" "$q/rushes" finish 6120 7680 1
    "$py" "$p/edition.py" audit slow
    "$py" "$p/contact.py" "$o/impact-slow.mp4" "$e/contacts.jpg" 4 386 622 653 663 664 665 669 679 699 710 728 760 876 921 938 943 944 945 950 959 968 976 990 1008 1025 1098 1194 1320 1559
    ;;
  feature)
    "$py" "$p/edition.py" main side edited
    "$py" "$p/contact.py" "$o/foundry.mp4" "$e/feature.jpg" 4 336 46 161 650 895 1221 1510 1821 2024 2560 2800 3220 3790 4410 5097 5470 6200 6330 6384 6446 6503 6504 6517 6529 6563 6564 6577 6596 6624 6643 6666 6671 6672 6695 6700 6847 6962 7195
    ;;
  angles)
    "$py" "$p/square.py"
    "$py" "$p/angles.py" print groundside witness square
    "$py" "$p/angles.py" finish groundside witness
    "$py" "$p/contact.py" "$o/curbside.mp4" "$e/curbside.jpg" 3 384 0 7 9 13 17 22 27 32 36 39 45 55 64 80 100 119
    "$py" "$p/contact.py" "$o/longview.mp4" "$e/longview.jpg" 3 384 0 13 23 36 47 68 73 75 80 96 121 160 191
    ;;
  check) "$py" "$p/verify.py" ;;
  *) exit 1 ;;
esac
