set -euo pipefail
a=.runtime/foundry6;f=research/2026-12-22-foundry
py=.runtime/gl/bin/python
test -f $f/g6/evidence/jobs.json
$py $f/g7/relations.py $a/test $a
cp $a/test/{guide,memory}-flow.npz $f/g7/programs/
COPYFILE_DISABLE=1 tar -C "$f/g7" -cf - relations_step.py constraint.py test-step.py |bash $a/r 'tar -C worker -xf -'
bash $a/deploy g7 adapt
bash $a/check2 g7 adapt
bash $a/submit 6 repeat load 9652242
bash $a/submit 5 adapt adapt 9652242
bash $a/pair g7 repeat adapt
