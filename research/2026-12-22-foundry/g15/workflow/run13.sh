#!/bin/bash
set -eu
b=.runtime/foundry12
f=research/2026-12-22-foundry
bash $b/deploy-panel g13 yieldbody
for i in {1..950};do test -s "$f/g12/evidence/gate.json" && break;sleep 3;done
test -s "$f/g12/evidence/gate.json"
bash $b/submit 5 repeat12 seams 9652242
bash $b/submit 6 yieldbody yieldbody 9652242
bash $b/pair g13 repeat12 yieldbody
