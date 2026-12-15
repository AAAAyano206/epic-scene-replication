#!/bin/sh
set -eu
d=research/2026-12-14-harbor-transfer
ffmpeg -y -v error -i "$d/outputs/market-6s.mp4" -i "$d/outputs/market-h3/h3-anchors-6s.mp4" -filter_complex '[1:v]crop=1344:756:0:6,scale=960:540,setsar=1[b];[0:v][b]hstack[v]' -map '[v]' -map 0:a -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a copy -movflags +faststart "$d/outputs/market-comparison.mp4"
ffmpeg -y -v error -i "$d/outputs/market-comparison.mp4" -vf "select='eq(n,0)+eq(n,39)+eq(n,57)+eq(n,96)+eq(n,143)',scale=1440:-2,tile=1x5" -frames:v 1 -q:v 2 "$d/shots/market-comparison.jpg"
