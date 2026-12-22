#!/bin/bash
set -eu
b=.runtime/foundry8
f=research/2026-12-22-foundry
g=$1;p=$2
mkdir -p "$f/$g"/{outputs,takes,evidence}
for item in "outputs/$p.mp4" "takes/$p.mp4";do
 cp "$f/g8/$item" "$f/$g/$item"
done
cp "$f/g8/evidence/$p"* "$f/$g/evidence/"
