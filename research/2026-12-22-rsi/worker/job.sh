#!/bin/bash
# One job per locked device. No resubmission on a client failure.
set -euo pipefail
export H3_BASE="$(realpath ../minimax-h3)" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=1
source "$H3_BASE/env.sh"
g=$1; name=$2; clip=$3; seed=$4
[[ "$name" =~ ^[a-z0-9-]+$ && "$clip" =~ ^[a-z0-9-]+$ && "$seed" =~ ^[0-9]+$ ]]
test ! -f "logs/$name.receipt"
exec 9>"logs/gpu-$g.lock"
flock -n 9
test -f "clips/$clip.npz"
code=0
bash worker/take.sh "$g" "$name" "$clip" 14 0.96 "$seed" hero end true timing || code=$?
bash worker/recover.sh "$name" >"logs/$name.digest"
id=$(grep -oE '[0-9a-f-]{36}' "logs/$name.receipt"|head -1)
if [ "$(wc -l < logs/$name.clock)" = 1 ];then stat -c%Y "logs/$id.video.mp4" >>"logs/$name.clock";fi
printf '%s %s %s\n' "${id:0:12}" "$code" "$g" > "logs/$name.tag"
bash worker/export.sh "$name"
cp "outputs/$name.mp4" "test/$name.mp4"
touch "logs/$name.complete"
