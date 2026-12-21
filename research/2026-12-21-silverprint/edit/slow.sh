#!/bin/bash
# 192 consecutive native frames in, 192 frames out. No interpolation.
set -euo pipefail
cd "$(dirname "$0")/.."
ffmpeg -loglevel error -threads 2 -y -i suspension/coupled-120.mp4 \
  -vf 'trim=start_frame=48:end_frame=240,settb=expr=1/48,setpts=N' \
  -r 48 -fps_mode cfr -frames:v 192 -c:v libx264 -pix_fmt yuv420p \
  -crf 13 -threads 2 -an -movflags +faststart outputs/slow.mp4
