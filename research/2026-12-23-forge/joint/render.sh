#!/bin/bash
# Execute in this directory; choose the free device through CUDA_VISIBLE_DEVICES.
set -euo pipefail
if ! test -s joint-120.mp4;then
 python ../neural/apply_material.py --source ../radiance/outputs/radiance-bound-120.mp4 --model ../neural/evidence/model.pt --output joint-120.mp4 --stats inference.json
fi
ffmpeg -loglevel error -nostdin -y -i joint-120.mp4 -vf 'select=not(mod(n\,5)),setpts=N/24/TB' -r 24 -frames:v 96 -c:v libx264 -crf 14 -threads 3 -pix_fmt yuv420p -movflags +faststart joint.mp4
ffmpeg -loglevel error -nostdin -y -i joint-120.mp4 -vf 'setpts=N/(30*TB)' -r 30 -c:v libx264 -threads 3 -crf 14 -pix_fmt yuv420p -movflags +faststart joint-slow.mp4
ffmpeg -loglevel error -nostdin -y -i ../../2026-12-23-rebar/outputs/support.mp4 -i joint.mp4 -filter_complex '[0:v][1:v]hstack=inputs=2,scale=1920:446' -c:v libx264 -crf 15 -threads 3 -pix_fmt yuv420p -movflags +faststart compare.mp4
