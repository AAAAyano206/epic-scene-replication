#!/bin/bash
set -eu
b=.runtime/foundry8
f=research/2026-12-22-foundry
for i in {1..1000};do
 if test -s "$f/g8/evidence/delta.json" && test -e "$b/time-locked";then break;fi
 sleep 2
done
test -s "$f/g8/evidence/delta.json" && test -e "$b/time-locked"
.runtime/gl/bin/python - <<'PY'
from pathlib import Path
import json
f=Path('research/2026-12-22-foundry')
a=json.loads((f/'g8/evidence/jobs.json').read_text())
assert a['ref8']['output']==json.loads((f/'g4/evidence/jobs.json').read_text())['base']['output']
assert len(a['anchor']['internal'])==33
PY
for key in 'g9 anchor' 'g10 ref8';do bash "$b/reuse" $key;done
bash $b/submit 5 learned learned 9652242
bash $b/submit 6 motion motion 9652242
bash $b/await g9 learned 2 > $b/learned.post 2>&1 & a=$!
bash $b/await g10 motion 3 > $b/motion.post 2>&1 & c=$!
wait $a
bash $b/finish g9 anchor learned
wait $c
bash $b/finish g10 ref8 motion
