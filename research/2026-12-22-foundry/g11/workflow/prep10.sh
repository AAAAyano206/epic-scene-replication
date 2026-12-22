#!/bin/bash
set -eu
b=.runtime/foundry8; f=research/2026-12-22-foundry
bash $b/pushfile $f/g10/programs/motion.mp4 clips/motion.mp4
bash $b/pushfile $f/g10/programs/gates.npz clips/motion.npz
bash $b/r 'set -e;export H3_BASE="$(realpath ../minimax-h3)";bash worker/prepare.sh motion;wc -c clips/motion.rgb'
