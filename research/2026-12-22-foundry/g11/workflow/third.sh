#!/bin/bash
set -eu
b=.runtime/foundry8;f=research/2026-12-22-foundry
py=.runtime/gl/bin/python
for g in g8 g9 g10;do
 for i in {1..980};do test -s $f/$g/evidence/delta.json && break;sleep 2;done
 test -s $f/$g/evidence/delta.json
done
$py "$f/g11/compile-contact.py" "$f/g11/programs" "$b/papers"
$py "$f/g11/ablate.py"
bash $b/pushfile "$f/g11/intervention.py" worker/intervention.py
bash $b/deploy g11 evolve
bash $b/check2 g11 evolve
bash $b/submit 5 ref11 anchor 9652242
bash $b/submit 6 evolve evolve 9652242
bash $b/pair g11 ref11 evolve
