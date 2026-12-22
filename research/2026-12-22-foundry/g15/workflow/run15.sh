#!/bin/bash
set -eu
export NODEFILE=path15 SERVER=second-s
b=.runtime/foundry12;f=research/2026-12-22-foundry
for i in {1..1070};do test -s "$f/g14/evidence/gate.json" && break;sleep 3;done
test -s "$f/g14/evidence/gate.json"
.runtime/gl/bin/python "$f/g15/evolve.py" "$b/papers"
bash $b/deploy-panel g15 revise
bash $b/check2 g15 revise
bash $b/submit 5 base15 motion 9652259
bash $b/submit 6 revise revise 9652259
bash $b/pair g15 base15 revise
