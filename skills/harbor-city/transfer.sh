#!/bin/sh
set -eu
p=${HARBOR_PYTHON:-.runtime/gl/bin/python}
s=skills/harbor-city
d=research/2026-12-14-harbor
b=$d-city/outputs/port.blend
base=$d-transfer
o=$base/outputs
case "$1" in
    frames)
        "$p" "$s/render.py" "$o/delayed.blend" "$base/shots/delayed" --video --frames 0 29 40 53 63 72 96 143 --width 960 --samples 6
        "$p" "$s/render.py" "$o/sedan.blend" "$base/shots/sedan" --views low rain --width 1280 --samples 16 --shutter 0
        "$p" "$s/render.py" "$b" "$base/shots/repaint" --repaint f-left--01=E9A61B --video --frames 24 44 72 --width 960 --samples 6
        "$p" "$s/render.py" "$b" "$base/shots/night" --weather night --video --frames 0 53 143 --width 960 --samples 6
        "$p" "$s/render.py" "$o/market.blend" "$base/shots/market" --views skyline low rain night --width 1120 --samples 10 --shutter 0
        "$p" "$s/render.py" "$o/market.blend" "$o/market" --video --weather day --frames 0 34 53 84 143 --width 960 --samples 4 ;;
    count)
        "$p" "$s/density.py" ;;
    crowd)
        "$p" "$s/render.py" "$o/crowd.blend" "$base/shots/crowd" --camera 'crowd transfer wide' --weather wet --frames 0 48 96 143 --width 1280 --samples 8 --shutter 0 ;;
    movie)
        "$p" "$s/render.py" "$o/market.blend" "$o/market" --video --weather day --width 960 --samples 4 --resume
        ffmpeg -v error -y -framerate 24 -i "$o/market/%04d.png" -i "$d-motion/outputs/direct-foley.wav" -vf scale=out_color_matrix=bt709 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:v libx264 -crf 14 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart -t 6 "$o/market-6s.mp4" ;;
    *) exit 1 ;;
esac
