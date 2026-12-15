set -eu
p=.runtime/gl/bin/python
s=skills/harbor-city
d=.runtime/$1
shift
"$p" "$s/stage.py" "$d.blend" "$d.json" "$@" > "$d-stage.log" 2>&1
"$p" "$s/render.py" "$d.blend" "$d"/probe --frames 0 33 52 78 143 --width 800 --samples 4 --video > "$d-probe.log" 2>&1
"$p" "$s/render.py" "$d.blend" "$d"/draft --views street rain low detail skyline night reverse --width 896 --samples 6 --shutter 0 > "$d-draft.log" 2>&1
