#!/bin/sh
set -eu
p=${HARBOR_PYTHON:-.runtime/gl/bin/python}
s=skills/harbor-city
d=research/2026-12-14-harbor
variant(){
    name=$1
    shift
    "$p" "$s/stage.py" "$d-transfer/outputs/$name.blend" "$d-transfer/logs/$name.json" "$@"
    "$p" "$s/frame_check.py" "$d-transfer/outputs/$name.blend" "$d-transfer/logs/$name-frustum.json"
}
variant market --variant market --seed 271
variant delayed --delay 1
variant sedan --hero swap
"$p" "$s/stage.py" "$d-city/outputs/procedural.blend" "$d-city/logs/procedural.json" --hero code
variant density --count 120
