#!/bin/sh
set -eu
d=research/2026-12-14-harbor
m=$d-motion
o=$m/outputs
t=$d-transfer
v=$d-views
c=$d-city
f=${FFMPEG_FULL:-/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg}
font='/System/Library/Fonts/STHeiti Medium.ttc'
case "$1" in
  models)
   "$f" -y -v error -i "$o/direct-6s.mp4" -i "$o/h3-anchors-6s.mp4" -i "$o/h3-reference-6s.mp4" -filter_complex "
     [0:v]scale=768:432[a];
     [1:v]crop=1344:756:0:6,scale=768:432[b];
     [2:v]crop=1344:756:0:6,scale=768:432[c];
     [a][b][c]hstack=inputs=3,pad=2304:500:0:68:0x101517,drawtext=fontfile='$font':text='01   直接渲染   /   Cycles':fontsize=28:x=22:y=20:fontcolor=0xffca81,drawtext=fontfile='$font':text='02   H3   /   首尾帧':fontsize=28:x=790:y=20:fontcolor=white,drawtext=fontfile='$font':text='03   H3   /   整段视频':fontsize=28:x=1558:y=20:fontcolor=white[v]" -map '[v]' -map 0:a -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a copy -movflags +faststart "$o/methods.mp4"
   "$f" -y -v error -i "$o/methods.mp4" -vf "select='eq(n,0)+eq(n,34)+eq(n,53)+eq(n,64)+eq(n,96)+eq(n,143)',scale=1584:-2,tile=1x6" -frames:v 1 -q:v 2 "$m/shots/methods.jpg" ;;
  views)
   "$f" -y -v error -i "$v/shots/skyline.png" -i "$v/shots/street.png" -i "$v/shots/low.png" -i "$v/shots/detail.png" -i "$v/shots/rain.png" -i "$v/shots/night.png" -filter_complex "[0][1]hstack[a];[2][3]hstack[b];[4][5]hstack[c];[a][b][c]vstack=inputs=3,scale=1920:1620" -frames:v 1 -q:v 2 "$v/shots/six.jpg"
   "$f" -y -v error -i "$c/shots/code/low.png" -i "$v/shots/low.png" -i "$c/shots/code/rain.png" -i "$v/shots/rain.png" -filter_complex "[0][1]hstack[a];[2][3]hstack[b];[a][b]vstack,scale=1920:1080" -frames:v 1 -q:v 2 "$c/shots/asset-vs-code.jpg" ;;
  transfer)
   "$f" -y -v error -i "$o/direct-6s.mp4" -i "$t/outputs/market-6s.mp4" -filter_complex "[0:v][1:v]hstack[v]" -map '[v]' -map 0:a -c:v libx264 -crf 15 -pix_fmt yuv420p -c:a copy -movflags +faststart "$t/outputs/roads.mp4"
   "$f" -y -v error -i "$t/outputs/roads.mp4" -vf "select='eq(n,0)+eq(n,53)+eq(n,143)',scale=1600:-2,tile=1x3" -frames:v 1 -q:v 2 "$t/shots/roads.jpg" ;;
  reel)
   "$f" -y -v error -i "$o/select-6s.mp4" -i "$t/outputs/market-6s.mp4" -i "$o/incident-6s.mp4" -filter_complex "[0:v]setsar=1[v0];[1:v]setsar=1[v1];[2:v]scale=960:540,setsar=1[v2];[v0][0:a][v1][1:a][v2][2:a]concat=n=3:v=1:a=1[v][a]" -map '[v]' -map '[a]' -c:v libx264 -crf 14 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart "$o/harbor-18s.mp4" ;;
  *) exit 1 ;;
esac
