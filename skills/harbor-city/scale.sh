#!/bin/sh
# Two independent three-second motion tests. No generated or duplicated frames.
set -eu
p=${HARBOR_PYTHON:-.runtime/gl/bin/python}
s=skills/harbor-city
d=research/2026-12-14-harbor-transfer
o=$d/outputs
"$p" "$s/render.py" "$o/density.blend" "$o/dense" --camera follow --start 0 --end 72 --weather day --width 800 --samples 3 --video --resume
"$p" "$s/render.py" "$o/promenade.blend" "$o/pedestrians" --camera 'crowd promenade oblique' --start 0 --end 72 --weather wet --width 800 --samples 3 --video --resume
ffmpeg -v error -y -framerate 24 -i "$o/dense/%04d.png" -framerate 24 -i "$o/pedestrians/%04d.png" -filter_complex '[0:v][1:v]concat=n=2:v=1:a=0,scale=out_color_matrix=bt709[v]' -map '[v]' -c:v libx264 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -pix_fmt yuv420p -crf 14 -an -movflags +faststart "$o/scale-6s.mp4"
