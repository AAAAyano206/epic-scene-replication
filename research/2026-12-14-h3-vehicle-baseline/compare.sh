#!/bin/sh
# Rows A3/B/C, columns start, middle and final displayed frame.
set -eu
cd "$(dirname "$0")"
mkdir -p shots
row="select='eq(n,0)+eq(n,72)+eq(n,143)',scale=504:288,tile=3x1:padding=4:color=0x151515,pad=iw:ih+4:0:0:color=0x151515"
ffmpeg -v error -nostdin -y -i outputs/26121403.mp4 -i outputs/b-26121403.mp4 -i outputs/c-26121403-6s.mp4 \
  -filter_complex "[0:v]$row[a];[1:v]$row[b];[2:v]$row[c];[a][b][c]vstack=inputs=3" \
  -q:v 2 -frames:v 1 -update 1 shots/compare.jpg
