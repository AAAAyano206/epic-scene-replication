set -eu
p=.runtime/gl/bin/python
s=skills/harbor-city
d=.runtime/crashpilot
"$p" "$s/stage.py" "$d.blend" "$d.json" --setup incident > "$d-stage.log" 2>&1
for cam in impact impact-side; do
"$p" "$s/render.py" "$d.blend" "$d"/$cam --frames 0 32 44 56 72 120 --camera $cam --width 720 --samples 4 --video > "$d-$cam.log" 2>&1
done
