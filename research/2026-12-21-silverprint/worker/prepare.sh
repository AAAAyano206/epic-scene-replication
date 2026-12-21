#!/bin/bash
set -eo pipefail
umask 077
source "${H3_BASE:?}/env.sh"
mkdir -p clips logs takes
fmt='pad=1344:768:0:72,fillborders=top=72:bottom=72:mode=smear'
for k in photo end;do ffmpeg -y -loglevel error -i "assets/$k.png" -vf "$fmt" -frames:v 1 -threads 1 "clips/$k.png";done
cp assets/object.npz clips/object.npz
if test -f assets/footprint.npz;then cp assets/footprint.npz clips/footprint.npz;fi
test -s ramdir || mktemp -d /dev/shm/silverprint-XXXXXXXX >ramdir
for mode in "$@";do
 ln -sf "../assets/$mode.mp4" "clips/$mode.mp4"
 file="$(cat ramdir)/$mode.rgb"
 ffmpeg -y -loglevel error -threads 2 -i "assets/$mode.mp4" -vf "$fmt,tpad=stop_mode=clone:stop=11" -frames:v 107 -vsync 0 -threads 1 -pix_fmt rgb24 -f rawvideo "$file"
 test "$(stat -c%s "$file")" = 331333632
 ln -sf "$file" "clips/$mode.rgb"
done
