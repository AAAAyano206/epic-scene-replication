set -euo pipefail
w=.runtime/foundry-rsi
f=research/2026-12-22-foundry
py=.runtime/gl/bin/python
stage=$1; parent=$2;child=$3
ev=$f/$stage/evidence
test -e "$w/$parent.collected" && test -e "$w/$child.collected" || exit 4
"$py" "$f/judge/compare.py" "$ev/$parent-diagnosis.json" "$ev/$child-diagnosis.json" "$ev/decision.json"
bash "$w/review.sh" "$stage" "blind$stage" "$parent" "$child"
"$py" "$w/crop.py" "$stage" "$parent" "$child"
"$py" "$f/worker/compare.py" "$stage"
"$py" "$f/worker/audit.py" "$stage"
