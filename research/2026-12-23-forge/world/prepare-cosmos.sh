#!/usr/bin/env bash
set -euo pipefail

src=${1:?30 fps Rebar depth control}
dst=${2:?Cosmos input path}
ffmpeg -v error -nostdin -y -i "$src" \
  -vf 'scale=832:386:flags=area,pad=832:480:0:47:color=black,tpad=stop_mode=clone:stop_duration=0.3' \
  -r 30 -frames:v 129 -an -c:v libx264 -preset fast -crf 5 \
  -pix_fmt yuv444p -movflags +faststart "$dst"

frames=$(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames \
  -of default=nokey=1:noprint_wrappers=1 "$dst")
test "$frames" = 129
