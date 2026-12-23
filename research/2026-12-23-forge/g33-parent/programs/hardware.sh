#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../outputs"
ref=../../../2026-12-23-rebar/outputs
for variant in compare compare-slow;do
 if [ "$variant" = compare ];then rate=24;side='select=not(mod(n\,5)),setpts=N/24/TB';else rate=30;side='setpts=N/30/TB';fi
 ffmpeg -hide_banner -nostdin -loglevel error -y -threads 2 -i "$ref/support-120.mp4" -threads 2 -i chassis-120.mp4 -filter_complex "[0:v]$side[left];[1:v]$side[right];[left][right]hstack=inputs=2,scale=2304:534" -r "$rate" -threads 3 -c:v libx264 -crf 14 -preset veryfast -movflags +faststart -pix_fmt yuv420p "$variant.mp4"
done
ffmpeg -v error -nostdin -y -i compare.mp4 -vf "select='eq(n,33)+eq(n,38)',tile=1x2" -frames:v 1 chassis.jpg
