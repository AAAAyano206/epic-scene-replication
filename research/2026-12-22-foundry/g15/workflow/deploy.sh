#!/bin/bash
set -eu
b=.runtime/foundry12;f=research/2026-12-22-foundry
g=$1;n=$2
bash "$b/r" "test ! -e clips/$n.npz"
for ext in py attn.npz;do
 bash $b/pushfile "$f/$g/programs/$n.$ext" "clips/$n.$ext"
done
bash $b/r "set -e;cd clips;ln -s motion.npz $n.npz;ln -s motion.mp4 $n.mp4;ln -s motion.rgb $n.rgb"
