#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p outputs
numactl --cpunodebind=2 --membind=2 ffmpeg -v error -y -threads 2 -i "takes/$1.mp4" -vf crop=1344:624:0:72 -frames:v 96 -an -threads 2 -c:v libx264 -crf 14 -pix_fmt yuv420p -movflags +faststart "outputs/$1.mp4"
