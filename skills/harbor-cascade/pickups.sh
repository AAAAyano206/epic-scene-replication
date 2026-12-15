#!/bin/sh
# Render only the approved additional camera ranges and any missing handles.
set -eu
export VECLIB_MAXIMUM_THREADS=1
unset CASCADE_REMOVE
p=.runtime/gl/bin/python
s=skills/harbor-cascade
frames=$("$p" -c 'import json; a=json.load(open("research/2026-12-14-harbor-cascade/logs/selection.json"));print(*(i for w in a["windows"] for i in range(w["start"],w["end_exclusive"])))')
"$p" "$s/photograph.py" --scene unit --tag additional --width 1280 --spp 6 --shutter .25 --frames $frames
