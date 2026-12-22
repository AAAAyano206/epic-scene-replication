#!/bin/bash
# Run with the same isolated H3 scratch directory as worker/take.sh.
set -eo pipefail
umask 077
source "${H3_BASE:?}/env.sh"
name=$1
[ -s "clips/$name.mp4" ]
test -s ramdir || mktemp -d /dev/shm/bearing-XXXXXXXX >ramdir
file="$(cat ramdir)/$name.rgb"
ffmpeg -v error -y -threads 2 -i "clips/$name.mp4" -vf 'pad=1344:768:0:72,fillborders=top=72:bottom=72:mode=smear,tpad=stop_mode=clone:stop=11' -frames:v 107 -vsync 0 -threads 1 -pix_fmt rgb24 -f rawvideo "$file"
test "$(stat -c%s "$file")" = 331333632
ln -sf "$file" "clips/$name.rgb"
