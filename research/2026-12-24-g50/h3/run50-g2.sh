#!/bin/bash
# G50 generation 2: native temporal reference video for Ref2VA. args: GPU NAME ARM SEED
set -eo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd)"; cd "$here/.."
: "${H3_BASE:?set H3_BASE to the read-only upstream MiniMax-H3 install}"
export H3_BASE OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=1
source "$H3_BASE/env.sh"
g="${1:?gpu}"; name="${2:?name}"; arm="${3:?arm}"; seed="${4:?seed}"
[[ "$arm" =~ ^(zero|correct|reversed)$ && "$name" =~ ^[0-9a-z-]+$ && "$seed" =~ ^[0-9]+$ ]]
test ! -e "logs/$name.receipt"; test ! -e "takes/$name.mp4"
base="${H3_URL:?set H3_URL}"; base="${base%/}"
for ((i=0;i<900;i++)); do curl -sf --max-time 3 "$base/health" >/dev/null && break; sleep 3; done
curl -sf --max-time 3 "$base/health" >/dev/null || { echo "not healthy $base" >&2; exit 4; }
if [[ "$arm" = zero ]]; then vid=inputs/support-zero-video/support-zero.mp4
else vid="inputs/support-$arm/support.mp4"; fi
files=(inputs/hero.png inputs/end.png inputs/timing.txt inputs/support-zero-video/support-zero.mp4 inputs/support-correct/support.mp4 inputs/support-reversed/support.mp4)
python3 - "$name" "$arm" "$seed" "$base" "$vid" <<'PY' > "logs/$name.json"
import json,sys,hashlib,pathlib
n,a,s,base,vid=sys.argv[1:6]
files=['inputs/hero.png','inputs/end.png','inputs/timing.txt','inputs/support-zero-video/support-zero.mp4','inputs/support-correct/support.mp4','inputs/support-reversed/support.mp4']
assert all(pathlib.Path(f).is_file() for f in files)
print(json.dumps({'schema':'g50-g2-take-request-v1','name':n,'arm':a,'seed':int(s),'task':'ref2va','algorithm':'native-ref2va-temporal-video-reference-v2.0.0','server_variant':'fl2va+ref2va','steps':14,'flow_shift':3.8,'audio_flow_shift':3.0,'seconds':4,'raw_frames_requested':107,'image_references':['inputs/hero.png'],'video_reference':vid,'first_frame':'inputs/hero.png','last_frame':'inputs/end.png','video_frames':96,'video_fps':24,'reference_time_offsets_seconds':None,'inputs_sha256':{f:hashlib.sha256(pathlib.Path(f).read_bytes()).hexdigest() for f in files},'base_url':base},indent=2))
PY
args=(--task ref2va --reference inputs/hero.png --video-reference "$vid" --seconds 4 --seed "$seed" --url "$base" --output "$PWD/takes/$name.mp4" --first-frame inputs/hero.png --last-frame inputs/end.png)
date +%s > "logs/$name.clock"
set +e
python3 h3/h3_client_video.py "$(cat inputs/timing.txt)" "${args[@]}" > "logs/$name.receipt" 2>&1
code=$?
set -e
date +%s >> "logs/$name.clock"; printf '%s\n' "$code" > "logs/$name.code"
test "$code" = 0 && test -s "takes/$name.mp4"
sha256sum "takes/$name.mp4" > "logs/$name.sha"
touch "logs/$name.done"
