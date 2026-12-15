set -eu
p=.runtime/gl/bin/python
s=skills/harbor-city
d=research/2026-12-14-harbor
b=$d-city/outputs/port.blend
"$p" "$s/stage.py" "$b" "$d-city/logs/port.json" >.runtime/master.log 2>&1
"$p" "$s/render.py" "$b" .runtime/master --views low rain skyline street --width 960 --samples 8 --shutter 0 >>.runtime/master.log 2>&1
"$p" "$s/render.py" "$b" .runtime/master --frames 0 34 53 84 143 --width 960 --samples 6 --video >>.runtime/master.log 2>&1
