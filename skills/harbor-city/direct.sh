#!/bin/sh
# Run at repository root. Render single-GPU passes serially.
set -eu
p=${HARBOR_PYTHON:-.runtime/gl/bin/python}
s=skills/harbor-city
d=research/2026-12-14-harbor
b=$d-city/outputs/port.blend
o=$d-motion/outputs
mkdir -p "$o" "$d-city/outputs" "$d-motion/logs"
"$p" "$s/stage.py" "$b" "$d-city/logs/port.json"
"$p" "$s/contact.py" "$b" "$d-city/logs/contact.json"
"$p" "$s/frame_check.py" "$b" "$d-motion/logs/frustum.json"
"$p" "$s/foley.py" > "$d-motion/logs/foley.json"
"$p" "$s/render.py" "$b" "$o/direct" --frames 0 34 53 84 143 --width 960 --samples 6 --video
"$p" "$s/render.py" "$b" "$o/direct" --video --width 960 --samples 6 --resume
ffmpeg -v error -y -framerate 24 -i "$o/direct/%04d.png" -i "$o/direct-foley.wav" -c:v libx264 -crf 14 -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -vf scale=out_color_matrix=bt709 -c:a aac -b:a 192k -movflags +faststart -t 6 "$o/direct-6s.mp4"
cp "$o/direct/receipts.jsonl" "$d-motion/logs/direct.jsonl"
