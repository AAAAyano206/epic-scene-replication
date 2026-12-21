#!/bin/bash
set -eo pipefail
umask 077
source "${H3_BASE:?}/env.sh"
mkdir -p assets clips logs takes
fmt='scale=1344:624,pad=1344:768:0:72,fillborders=top=72:bottom=72:mode=smear'
if [ ! -s clips/photo.png ];then
 ffmpeg -y -loglevel error -i prompts/hero.png -vf "$fmt" -frames:v 1 -threads 1 clips/photo.png
fi
if [ -s prompts/end.png ];then
 ffmpeg -y -loglevel error -i prompts/end.png -vf "$fmt" -frames:v 1 -threads 1 clips/end.png
fi
test -s ramdir || mktemp -d /dev/shm/fourway-XXXXXXXX >ramdir
for mode in "$@";do
 test -s "assets/$mode.mp4"
 ln -sf "../assets/$mode.mp4" "clips/$mode.mp4"
 file="$(cat ramdir)/$mode.rgb"
 ffmpeg -y -loglevel error -threads 2 -i "assets/$mode.mp4" -vf "select='not(mod(n,5))',setpts=N/(24*TB),$fmt,tpad=stop_mode=clone:stop=11" -frames:v 107 -vsync 0 -threads 1 -pix_fmt rgb24 -f rawvideo "$file"
 test "$(stat -c%s "$file")" = 331333632
 ln -sf "$file" "clips/$mode.rgb"
 ffmpeg -y -loglevel error -threads 1 -i "assets/$mode.mp4" -vf "$fmt" -frames:v 1 -threads 1 "clips/$mode.png"
 python -c 'import numpy as np; np.savez_compressed("clips/uniform.npz",condition=np.zeros((107,256,448),np.uint8))'
done
