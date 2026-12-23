#!/bin/bash
# G48 one job on one reserved GPU. args: GPU NAME MODE SEED [PROMPT]
# H3_BASE and H3_URL must be supplied by the caller (no machine address in this file).
set -eo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd)"
cd "$here/.."
export H3_BASE="$(realpath minimax-h3)" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=1
source "$H3_BASE/env.sh"
g=$1; name=$2; mode=$3; seed=$4; prompt=${5:-timing}
[[ "$mode" =~ ^(bare|prs|shuffle|cpfa|cpfa-shuffle|cpfa-zero|prs-tr|prs-tr-shuffle|prs-tr-zero)$ && "$name" =~ ^[a-z0-9-]+$ && "$seed" =~ ^[0-9]+$ ]]
test ! -e "logs/$name.receipt"
p="${H3_URL:?set H3_URL to the already loaded per-GPU server URL}"
base="${H3_URL:?set H3_URL to the already loaded per-GPU server URL}"
for ((i=0;i<500;i++)); do if curl -sf --max-time 3 "$base/health" >/dev/null; then break; fi; sleep 3; done
curl -sf --max-time 3 "$base/health" >/dev/null || { echo "server not healthy at configured H3_URL" >&2; exit 4; }
guide=true
cat > "logs/$name.json" <<EOF
{"name":"$name","guide":$guide,"mode":"$mode","clip":"identity.mp4","map":"identity.npz","first":0,"frames":107,"anchor":0.62,"early":true,"seed":$seed,"steps":14,"key":"hero","last":"end"}
EOF
python -m json.tool "logs/$name.json" > /dev/null
cp "logs/$name.json" "clips/$g.json"
sed -e 's/"num_inference_steps": 50,/"num_inference_steps": 14,/' -e 's/"flow_shift": 12.0,/"flow_shift": 3.8,/' "$H3_BASE/generate_video.py" > "client-$g.py"
date +%s > "logs/$name.clock"
set +e
python "client-$g.py" "$(cat "prompts/$prompt.txt")" --task fl2va --first-frame "clips/hero.png" --last-frame "clips/end.png" --seconds 4 --seed "$seed" --url "$base" --output "$PWD/takes/$name.mp4" > "logs/$name.receipt" 2>&1
code=$?
set -e
date +%s >> "logs/$name.clock"
printf '%s\n' "$code" > "logs/$name.code"
if [ ! -s "takes/$name.mp4" ]; then
  id=$(grep -oE '[0-9a-f-]{36}' "logs/$name.receipt" | head -1)
  if [ -n "$id" ] && [ -s "logs/$id.video.mp4" ]; then cp "logs/$id.video.mp4" "takes/$name.mp4"; fi
fi
test -s "takes/$name.mp4"
sha256sum "takes/$name.mp4" > "logs/$name.sha"
touch "logs/$name.done"
