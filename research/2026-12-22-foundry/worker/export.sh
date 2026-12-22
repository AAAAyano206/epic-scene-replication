#!/bin/bash
# Run on either host sharing the scratch volume. No GPU use.
set -eu
n=$1
[[ "$n" =~ ^[a-z0-9]+$ ]]
test -f "logs/$n.sampled"
test ! -f "logs/$n.complete"
source "$(realpath ../minimax-h3)/env.sh"
ffmpeg -v error -nostdin -threads 1 -i "takes/$n.mp4" -vf crop=1344:624:0:72 -frames:v 96 -an -threads 2 -c:v libx264 -crf 14 -pix_fmt yuv420p -movflags +faststart "outputs/$n.mp4"
chmod 644 "outputs/$n.mp4"
cp "outputs/$n.mp4" "test/$n.mp4"
touch "logs/$n.complete"
