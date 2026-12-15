#!/bin/sh
set -eu
p=${HARBOR_PYTHON:-.runtime/gl/bin/python}
s=skills/harbor-city
d=research/2026-12-14-harbor
b=$d-city/outputs/port.blend
v=$d-views
"$p" "$s/render.py" "$b" "$v/shots" --views low rain detail street skyline night reverse wide --width 1280 --samples 16 --shutter 0
"$p" "$s/render.py" "$b" "$v/shots/clay" --views low rain detail street skyline night reverse wide --width 960 --samples 4 --shutter 0 --clay
"$p" "$s/render.py" "$d-city/outputs/procedural.blend" "$d-city/shots/code" --views low rain --width 1280 --samples 16 --shutter 0
