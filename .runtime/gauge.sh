set -eu
py=.runtime/gl/bin/python
s=skills/harbor-city
d=.runtime/gauge
"$py" "$s/stage.py" "$d.blend" "$d.json" >"$d.log" 2>&1
"$py" "$s/render.py" "$d.blend" "$d" --views low rain detail --width 896 --samples 5 --shutter 0 >>"$d.log" 2>&1
