#!/bin/bash
# Arguments are the native video and destination MPEG-4.
set -eo pipefail
ffmpeg -loglevel error -threads 2 -y -i "$1" -vf crop=1344:624:0:72 -frames:v 96 -c:v libx264 -threads 3 -crf 14 -pix_fmt yuv420p -an -movflags +faststart "$2"
