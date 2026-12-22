#!/bin/bash
# Preserve the complete RGB pipe before encoding the four-second silent experiment.
set -eu
umask 077
here=$(cd "$(dirname "$0")/.." && pwd)
encoder="$here/clips/ffmpeg-bin"
if [[ " $* " == *" -f rawvideo "* && " $* " == *" 1344x768 "* && " $* " == *" rgb24 "* ]];then
  out=${!#}
  key=$(basename "$out" .mp4)
  [[ $key =~ ^[a-zA-Z0-9_-]+$ ]]
  fb=$(cat "$here/ramdir")/"$key".raw
  cat >"$fb"
  wc -c < "$fb" > "$here/logs/$key.bytes"
  "$encoder" -nostdin -v error -y -f rawvideo -s 1344x768 -pix_fmt rgb24 -r 24 -i "$fb" -threads 4 -an -c:v mpeg4 -q:v 1 -pix_fmt yuv420p -movflags +faststart "$out" 2>"$here/logs/$key.encode"
  cp -- "$out" "$here/logs/$key.video.mp4"
  exit 0
fi
exec "$encoder" "$@"
