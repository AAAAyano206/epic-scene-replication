#!/bin/sh
# Preserve five seconds of the approved 3D timeline, one second from H3's low camera.
set -eu
d=research/2026-12-14-harbor-motion
o=$d/outputs
ffmpeg -v error -y -i "$o/edit-6s.mp4" -i "$o/edit-h3/h3-reference-6s.mp4" -filter_complex '
 [0:v]trim=start_frame=0:end_frame=52,setpts=PTS-STARTPTS[opening];
 [1:v]trim=start_frame=102:end_frame=126,crop=1344:756:0:6,scale=960:540:out_color_matrix=bt709,setsar=1,setpts=PTS-STARTPTS[detail];
 [0:v]trim=start_frame=76:end_frame=144,setpts=PTS-STARTPTS[closing];
 [opening][detail][closing]concat=n=3:v=1:a=0[out]' -map '[out]' -map 0:a -c:v libx264 -crf 14 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -pix_fmt yuv420p -c:a copy -movflags +faststart "$o/select-6s.mp4"
ffmpeg -v error -y -i "$o/edit-6s.mp4" -i "$o/edit-h3/h3-reference-6s.mp4" -i "$o/select-6s.mp4" -filter_complex '
 [0:v]scale=768:432[a];[1:v]crop=1344:756:0:6,scale=768:432[b];[2:v]scale=768:432[c];
 [a][b][c]hstack=inputs=3[v]' -map '[v]' -map 0:a -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a copy -movflags +faststart "$o/edit-comparison.mp4"
ffmpeg -v error -y -i "$o/edit-comparison.mp4" -vf "select='eq(n,26)+eq(n,52)+eq(n,57)+eq(n,70)+eq(n,76)+eq(n,108)',scale=1728:-2,tile=1x6" -frames:v 1 -q:v 2 "$d/shots/edit-comparison.jpg"
