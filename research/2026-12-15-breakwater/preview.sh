#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/outputs"
for name in film collision; do
    ffmpeg -nostdin -hide_banner -loglevel error -threads 2 -y -i "$name.mp4" \
        -map 0:v:0 -map 0:a:0 -filter_threads 2 -vf scale=1280:600:flags=lanczos \
        -c:v libx264 -preset fast -crf 19 -threads 3 -pix_fmt yuv420p \
        -c:a aac -b:a 192k -movflags +faststart "$name-screen.mp4"
    ffmpeg -nostdin -hide_banner -loglevel error -xerror -threads 2 -i "$name-screen.mp4" -f null -
    ffprobe -v error -show_entries stream=codec_type,nb_frames,width,height,duration -of compact "$name-screen.mp4"
done
