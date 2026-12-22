#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
source_dir=../2026-12-22-bearing
ref=../2026-12-21-fourway
mkdir -p inputs
fmt='scale=1344:624,pad=1344:768:0:72,fillborders=top=72:bottom=72:mode=smear'
for f in hero end;do
 ffmpeg -y -loglevel error -i "$ref/prompts/$f.png" -vf "$fmt" -frames:v 1 -threads 1 "inputs/$f.png"
done
ffmpeg -v error -threads 2 -y -i "$source_dir/outputs/seat.mp4" -vf 'fps=24:round=near,scale=1344:624:flags=lanczos' -frames:v 96 -c:v libx264 -pix_fmt yuv420p -threads 2 -crf 13 -movflags +faststart inputs/motion.mp4
cp "$source_dir/inputs/seated.npz" inputs/motion.npz
