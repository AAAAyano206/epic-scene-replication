#!/bin/bash
set -euo pipefail
source_video=$1
candidate_120=$2
output_dir=$3
prefix=$4
[[ "$prefix" =~ ^[a-z0-9-]+$ ]]
mkdir -p "$output_dir"
ffmpeg -v error -nostdin -y -i "$candidate_120" -vf 'select=not(mod(n\,5)),setpts=N/(24*TB)' -r 24 -threads 3 -c:v libx264 -crf 14 -preset veryfast -pix_fmt yuv420p -movflags +faststart "$output_dir/$prefix.mp4"
ffmpeg -v error -nostdin -y -i "$candidate_120" -vf 'setpts=N/(30*TB)' -r 30 -threads 3 -c:v libx264 -crf 14 -preset veryfast -pix_fmt yuv420p -movflags +faststart "$output_dir/$prefix-slow.mp4"
ffmpeg -v error -nostdin -y -i "$source_video" -i "$candidate_120" -filter_complex '[0:v]select=not(mod(n\,5)),setpts=N/(24*TB)[a];[1:v]select=not(mod(n\,5)),setpts=N/(24*TB)[b];[a][b]hstack=inputs=2[v]' -map '[v]' -r 24 -threads 3 -c:v libx264 -crf 14 -preset veryfast -pix_fmt yuv420p -movflags +faststart "$output_dir/$prefix-compare.mp4"
ffmpeg -v error -nostdin -y -i "$source_video" -i "$candidate_120" -filter_complex '[0:v]setpts=N/(30*TB)[a];[1:v]setpts=N/(30*TB)[b];[a][b]hstack=inputs=2[v]' -map '[v]' -r 30 -threads 3 -c:v libx264 -crf 14 -preset veryfast -pix_fmt yuv420p -movflags +faststart "$output_dir/$prefix-compare-slow.mp4"
