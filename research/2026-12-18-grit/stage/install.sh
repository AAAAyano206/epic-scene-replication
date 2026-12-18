#!/bin/bash
set -euo pipefail
g=.runtime/grit
s=research/2026-12-17-switchyard
test ! -e "$g/story"
mkdir -p "$g/story/research"
cp -a ".runtime/slipway/work/$s" "$g/story/research/"
for dir in physics impact structure;do cp "$g/multi/$dir/"* "$g/story/$s/$dir/";done
echo story-ready
for f in .runtime/slipway/work/{HARBOR-SCRATCH,.runtime,skills,research/*};do
 if [[ "$f" != *switchyard ]];then z=.runtime/grit/story/${f#.runtime/slipway/work/};test -e "$z" || ln -s "$PWD/$f" "$z";fi
done
