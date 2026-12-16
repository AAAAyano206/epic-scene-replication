#!/bin/bash
# Native time, then 1/2 playback on the same 207 frames. Repeat each frame twice, no optical-flow fabrication.
set -eu
cd "$(dirname "$0")"
ffmpeg -y -v error -nostdin -threads 2 -ss 199.458333333 -t 8.625 -i outputs/second-track.mp4 -filter_complex_threads 1 -filter_complex '[0:v]trim=end_frame=207,settb=1/24,setpts=N,split=2[x][y];[x]scale=1280:600,setsar=1[a];[y]setpts=2*N,fps=fps=24:round=up,tpad=stop_mode=clone:stop=2,trim=end_frame=414,scale=1280:600,setsar=1[b];[0:a]aresample=48000,apad,atrim=end_sample=414000,asetpts=N/SR/TB,asplit=2[s0][s1];[s1]atempo=0.5,apad,atrim=end_sample=828000,asetpts=N/SR/TB[s2];[a][s0][b][s2]concat=n=2:v=1:a=1[v][s]' -map '[v]' -map '[s]' -threads 2 -r 24 -c:v libx264 -crf 16 -preset veryfast -pix_fmt yuv420p -c:a aac -b:a 192k -ar 48000 -movflags +faststart outputs/impact-1x-05x.mp4
ffprobe -v error -show_entries stream=codec_type,nb_frames,duration,r_frame_rate,sample_rate -of json outputs/impact-1x-05x.mp4 > logs/impact-playback.json
