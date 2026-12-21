#!/bin/bash
# Cache the long first reel. Both reels have identical codecs, clocks and geometry.
set -euo pipefail
root=research/2026-12-21-braid
prelude=research/2026-12-21-foundry/outputs/foundry.mp4
chapter=${1:-$root/outputs/chapter.mp4}
output=${2:-$root/outputs/braid.mp4}
work=.runtime/braid-story
mkdir -p "$work" "$root/outputs"
python=${PYTHON:-.runtime/gl/bin/python}
codec=(-an -c:v libx264 -preset fast -crf 16 -threads 3 -bf 0 -colorspace bt709 -color_trc bt709 -color_primaries bt709 -r 24 -video_track_timescale 24000 -fps_mode cfr)
signature=$(shasum -a 256 "$prelude" "$0"|shasum -a 256|cut -d' ' -f1)
if [[ ! -s "$work/head.mp4" || ! -s "$work/head.sha" || "$(cat "$work/head.sha")" != "$signature" ]];then
 ffmpeg -nostdin -v error -y -threads 2 -i "$prelude" -filter_threads 1 -vf 'trim=end_frame=5680,setpts=N/(24*TB),format=yuv420p' "${codec[@]}" "$work/new-head.mp4"
 mv "$work/new-head.mp4" "$work/head.mp4"
 echo "$signature" > "$work/head.sha"
fi
if [[ "$chapter" == --head ]];then exit 0;fi
test -s "$chapter"
"$python" "$root/story/create-card.py" "$work/chapter-card.png"
ffmpeg -v error -nostdin -y -threads 2 -i "$chapter" -i "$work/chapter-card.png" -filter_complex_threads 1 -filter_complex "[0:v]trim=end_frame=1520,crop=1344:588:0:18,setpts=N/(24*TB)[scene];[1:v]format=rgba[card];[scene][card]overlay=0:0:enable='lt(t,2.7)',format=yuv420p[v]" -map '[v]' "${codec[@]}" "$work/tail.mp4"
printf "file 'head.mp4'\nfile 'tail.mp4'\n" > "$work/reels.txt"
ffmpeg -v error -nostdin -y -f concat -safe 0 -i "$work/reels.txt" -i "$prelude" -i "$chapter" -filter_complex_threads 1 -filter_complex "[1:a]aresample=48000,atrim=end_sample=11360000,asetpts=PTS-STARTPTS,afade=t=out:st=236.4166667:d=0.25[a0];[2:a]aresample=48000,atrim=end_sample=3040000,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.25[a1];[a0][a1]concat=n=2:v=0:a=1[a]" -map 0:v -map '[a]' -c:v copy -video_track_timescale 24000 -c:a aac -b:a 256k -ar 48000 -ac 2 -metadata title='双索 · 东口' -metadata comment='City of Helsinki, Helsinki 3D+ 2017, CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ . Adapted via Gaussian projection, compositing and video synthesis.' -movflags +faststart "$output"
"$python" "$root/story/verify.py" "$output" "$prelude" "$chapter"
