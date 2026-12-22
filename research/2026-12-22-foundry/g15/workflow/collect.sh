#!/bin/bash
set -euo pipefail
v=.runtime/foundry12
d=research/2026-12-22-foundry
py=.runtime/gl/bin/python
round=$1; n=$2; gpu=$3; out=$d/$round
mkdir -p "$out"/{evidence,outputs,takes} "$v"/{logs,test,outputs,takes}
bash "$v/r" "set -e; test -e logs/$n.complete;[ -s test/$n-flow.npz ] || bash worker/evaluate.sh $gpu $n" >"$v/$n.flow"
bash "$v/r" "tar cf - logs/$n.{json,jsonl,clock,tag} test/$n-flow.{npz,json} takes/$n.mp4 outputs/$n.mp4" |tar -C "$v" -xf -
cp "$v/takes/$n.mp4" "$out/takes/";cp "$v/outputs/$n.mp4" "$out/outputs/"
cp "$v/logs/$n.json" "$out/evidence/$n-settings.json";cp "$v/logs/$n.jsonl" "$out/evidence/$n.ndjson"
cp "$v/test/$n-flow.json" "$out/evidence/"
paste -sd ' ' "$v/logs/$n.clock" > "$out/evidence/$n.txt";cat "$v/logs/$n.tag" >> "$out/evidence/$n.txt"
"$py" research/2026-12-22-rsi/g0/worker/judge.py --out "$v/check/$n" "$n=$out/outputs/$n.mp4" > "$v/$n.judge"
cp "$v/check/$n/$n"* "$out/evidence/"
"$py" "$d/worker/measure.py" "$round" "$n" "$v/test/$n-flow.npz"
"$py" "$d/judge/diagnose.py" "$out/outputs/$n.mp4" "$out/evidence/$n-diagnosis.json"
touch "$v/$n.collected"
