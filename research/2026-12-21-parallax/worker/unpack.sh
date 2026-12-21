#!/bin/bash
set -eo pipefail
source "${H3_BASE:?}/env.sh"
for n in "$@";do
 input=clips/pass$n
 ffmpeg -v error -nostdin -y -threads 2 -i "$input.mp4" -vf 'pad=1344:768:0:72,fillborders=top=72:bottom=72:mode=smear' -pix_fmt rgb24 -threads 1 -f rawvideo "$input.rgb"
 test "$(wc -c <"$input.rgb")" -eq $((158*768*1344*3))
 echo "$n prepared"
done
