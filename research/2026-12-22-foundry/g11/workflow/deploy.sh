#!/bin/bash
set -eu
b=.runtime/foundry8;f=research/2026-12-22-foundry
g=$1;n=$2
bash "$b/r" "test ! -e clips/$n.npz"
for ext in py attn.npz;do
 bash $b/pushfile "$f/$g/programs/$n.$ext" "clips/$n.$ext"
done
bash $b/r "set -e;cd clips;ln -s load.npz $n.npz;ln -s held.mp4 $n.mp4;ln -s held.rgb $n.rgb"
