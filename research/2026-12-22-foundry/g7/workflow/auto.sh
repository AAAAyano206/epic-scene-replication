set -eu
a=.runtime/foundry6;f=research/2026-12-22-foundry
for i in {1..1250};do
 if [ -s $f/g6/evidence/jobs.json ] && [ -s $f/g6/evidence/delta.json ];then
 .runtime/gl/bin/python -c "import json;assert not json.load(open('$f/g6/evidence/decision.json'))['candidate_for_visual_review']" || exit 8
 exec bash $a/next
 fi
 sleep 2
done
exit 6
