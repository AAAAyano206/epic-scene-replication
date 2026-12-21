#!/bin/bash
set -euo pipefail
source "${H3_BASE:?}/env.sh"
fmt='pad=1344:768:0:72,fillborders=top=72:bottom=72:mode=smear'
ffmpeg -y -v error -threads 2 -i assets/ground.mp4 -vf "select='eq(n,0)',$fmt" -frames:v 1 -threads 1 clips/first.png
ffmpeg -y -v error -threads 2 -i assets/ground.mp4 -vf "select='eq(n,95)',$fmt" -frames:v 1 -threads 1 clips/resolved.png
