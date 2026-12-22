#!/bin/bash
set -eu
w=.runtime/foundry12
f=research/2026-12-22-foundry
py=.runtime/gl/bin/python
stage=$1;parent=$2;child=$3
ev=$f/$stage/evidence
test -e "$w/$parent.collected" && test -e "$w/$child.collected"
"$py" "$f/judge/compare.py" "$ev/$parent-diagnosis.json" "$ev/$child-diagnosis.json" "$ev/decision.json"
"$py" "$f/judge/compare.py" "$f/g10/evidence/motion-diagnosis.json" "$ev/$child-diagnosis.json" "$ev/vs-original.json"
bash "$w/review" "$stage" "blind$stage" "$parent" "$child"
"$py" "$f/g12/media.py" "$stage" "$parent" "$child"
"$py" "$f/g12/audit.py" "$stage" "$parent" "$child"
"$py" "$f/g12/kinematics.py" "$stage" "$w/test" "$parent" "$child"
"$py" "$f/g12/common.py" "$w/test" "$stage" "$parent" "$child"
"$py" "$f/g12/old-surface.py" "$stage" "$parent" "$child"
"$py" "$f/g12/observe.py" "$stage" "$parent" "$child"
