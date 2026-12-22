#!/bin/bash
set -eu
b=.runtime/foundry12;f=research/2026-12-22-foundry
bash $b/deploy g14 values
bash $b/r 'set -e;cd clips;ln -s yieldbody.panels.npz values.panels.npz'
bash $b/check2 g14 values
for i in {1..1050};do test -s "$f/g13/evidence/gate.json" && break;sleep 3;done
test -s "$f/g13/evidence/gate.json"
bash $b/submit 5 repeat13 yieldbody 9652242
bash $b/submit 6 values values 9652242
bash $b/pair g14 repeat13 values
