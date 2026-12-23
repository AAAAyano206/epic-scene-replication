#!/bin/bash
# The top and bottom plates are independently cropped model conditions.
set -eu
cd "$(dirname "$0")/../inputs"
for f in hero end; do
 y=2
 if [ "$f" = end ];then y=1243;fi
 ffmpeg -v error -nostdin -y -i board.png -vf "crop=950:410:0:$y,scale=1344:624:flags=lanczos,setsar=1,pad=1344:768:0:72,fillborders=top=72:bottom=72:mode=smear" -frames:v 1 "$f.png"
done
