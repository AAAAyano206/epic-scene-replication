#!/bin/sh
# Before and after. Both columns show the same frame number and lens.
set -eu
d=research/2026-12-14-harbor
t=$d-transfer/shots
o=$d-motion/outputs
v=$d-views/shots
ffmpeg -v error -y -i "$o/direct/0044.png" -i "$t/repaint/0044.png" -i "$o/direct/0053.png" -i "$t/delayed/0053.png" -i "$v/low.png" -i "$t/sedan/low.png" -i "$o/direct/0053.png" -i "$t/night/0053.png" -filter_complex '[0][1]hstack[a];[2][3]hstack[b];[4][5]hstack,scale=1920:540[c];[6][7]hstack[d];[a][b][c][d]vstack=inputs=4,scale=1600:1800' -frames:v 1 -q:v 2 "$t/edit-sheet.jpg"
ffmpeg -v error -y -i "$v/clay/rain.png" -i "$v/rain.png" -i "$v/clay/low.png" -i "$v/low.png" -filter_complex '[1]scale=960:540[a];[3]scale=960:540[b];[0][a]hstack[c];[2][b]hstack[d];[c][d]vstack' -frames:v 1 -q:v 2 "$v/geometry.jpg"
ffmpeg -y -v error -i "$o/edit-6s.mp4" -vf "select='eq(n,0)+eq(n,25)+eq(n,32)+eq(n,39)+eq(n,52)+eq(n,57)+eq(n,66)+eq(n,76)+eq(n,108)+eq(n,143)',scale=672:-2,tile=2x5" -frames:v 1 -q:v 2 "$d-motion/shots/edit.jpg"
