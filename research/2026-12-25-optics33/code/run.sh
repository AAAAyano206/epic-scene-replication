#!/bin/bash
set -euo pipefail
tag=$1
cam=$2
samples=$3
width=$4
source=$5
export OPTICS_GROUP="$tag" LD_LIBRARY_PATH="${BLENDER_X_LIBS:-}:${LD_LIBRARY_PATH:-}"
exec ../../blender-4.5.3-linux-x64/blender -b -noaudio -t "${STILL_THREADS:-5}" --python-exit-code 17 -P code/mount.py -- --root ../../assets --out "work/$tag/$cam" --w "$width" --h "$((width*9/16))" --views "$cam" --samples "$samples" --env "$source" --edition 8 --yaw "${6:--18}" --exposure "${7:-.45}"
