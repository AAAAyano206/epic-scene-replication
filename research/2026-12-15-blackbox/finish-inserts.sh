#!/bin/bash
# Optical close-up of the report during the order to falsify it. Early pier is in predawn shadow.
set -eu
cd "$(dirname "$0")"
mkdir -p outputs/optics
ffmpeg -v error -nostdin -y -threads 2 -filter_threads 1 -r 24 -start_number 260 -i gfx/%04d.png -frames:v 65 -an -vf "crop=1152:540:400:215,scale=1344:768:flags=lanczos,setsar=1" -pix_fmt yuv420p -c:v libx264 -threads 2 -preset fast -crf 12 outputs/optics/finding.mp4
for n in 62-siren 64-wait;do
    ffmpeg -v error -nostdin -threads 2 -y -filter_threads 1 -i "../2026-12-15-redline/outputs/takes/$n.mp4" -vf 'curves=red=0/0.005 0.18/0.073 0.5/0.17 0.8/0.244 1/0.318:green=0/0.015 0.18/0.123 0.5/0.258 0.8/0.346 1/0.43:blue=0/0.033 0.18/0.172 0.5/0.37 0.8/0.477 1/0.625,eq=contrast=1.036:saturation=0.89' -an -c:v libx264 -threads 2 -preset fast -crf 12 "outputs/optics/$n.mp4"
done
