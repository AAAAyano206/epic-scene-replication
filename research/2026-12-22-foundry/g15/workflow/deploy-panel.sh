#!/bin/bash
set -eu
b=.runtime/foundry12;f=research/2026-12-22-foundry
g=$1;n=$2
bash $b/pushfile "$f/$g/programs/$n.panels.npz" "clips/$n.panels.npz"
if [ "$n" = revise ];then bash $b/deploy "$g" "$n";exit;fi
bash $b/r "set -e;cd clips;ln -s motion.npz $n.npz;ln -s motion.mp4 $n.mp4;ln -s motion.rgb $n.rgb"
