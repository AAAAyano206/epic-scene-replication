#!/bin/bash
# One G51 G2 job: effect-neutral prompt + process-local RFVW guard. args: SELF_ASSIGNED_GPU_INDEX NAME ARM SEED BASE_URL
# Both arms: one hero reference image + one native 96f/24fps role=reference support video + F0/end keyframes.
set -eo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd)"; cd "$here/.."
: "${H3_BASE:?set H3_BASE to local MiniMax-H3 model root}"
export H3_BASE OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=1
source "$H3_BASE/env.sh"
g="${1:?gpu}"; name="${2:?name}"; arm="${3:?arm}"; seed="${4:?seed}"; base="${5:?base}"; base="${base%/}"
[[ "$arm" =~ ^(rebound|nospark)$ && -n "$name" && "$seed" =~ ^[0-9]+$ ]]
[[ "$name" =~ ^g2-(rebound|nospark)-s[123]$ ]]
test ! -e "logs/$name.receipt"; test ! -e "takes/$name.mp4"
for ((i=0;i<300;i++)); do curl -sf --max-time 3 "$base/health" >/dev/null && break; sleep 3; done
curl -sf --max-time 3 "$base/health" >/dev/null || { echo "not healthy $base" >&2; exit 4; }
refvideo="inputs/support-$arm/support.mp4"
test -s "$refvideo"
python3 - "$name" "$arm" "$seed" "$base" "$refvideo" <<'PY' > "logs/$name.json"
import json,sys,hashlib,pathlib,datetime
n,a,s,base,rv=sys.argv[1:6]
files=['inputs/hero.png','inputs/end.png','inputs/timing-rfvw-g2.txt',rv,'h3/h3_client_video.py']
assert all(pathlib.Path(f).is_file() for f in files)
h=lambda f:hashlib.sha256(pathlib.Path(f).read_bytes()).hexdigest()
prompt=pathlib.Path('inputs/timing-rfvw-g2.txt').read_text()
print(json.dumps({'schema':'g51-take-request-g2-v1','inference_algorithm':'g51-reference-first-rfvw-v2.0.0','runtime_guard':{'G51_RFVW':'1','cap_mult':3.0},'predictor_prompt_file':'inputs/timing-rfvw-g2.txt','created_utc':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),'name':n,'arm':a,'seed':int(s),'task':'ref2va','server_variant':'fl2va+ref2va','model':'MiniMaxAI/MiniMax-H3','steps':14,'flow_shift':3.8,'audio_flow_shift':3.0,'seconds':4,'target':{'short_edge':768,'aspect_ratio':'16:9','duration_seconds':4.0},'quality':'exact','num_outputs_per_prompt':1,'conditions':[{'type':'image','role':'reference','path':'inputs/hero.png'},{'type':'image','role':'keyframe','frame':0,'path':'inputs/hero.png'},{'type':'image','role':'keyframe','frame':-1,'path':'inputs/end.png'},{'type':'video','role':'reference','path':rv}], 'prompt':prompt,'prompt_sha256':h('inputs/timing-rfvw-g2.txt'),'inputs_sha256':{f:h(f) for f in dict.fromkeys(files)},'base':base},indent=2,ensure_ascii=False))
PY
date +%s > "logs/$name.clock"
set +e
python3 h3/h3_client_video.py "$(cat inputs/timing-rfvw-g2.txt)" --task ref2va --reference inputs/hero.png --video-reference "$refvideo" --first-frame inputs/hero.png --last-frame inputs/end.png --seconds 4 --seed "$seed" --url "$base" --output "$PWD/takes/$name.mp4" > "logs/$name.receipt" 2>&1
code=$?
set -e
date +%s >> "logs/$name.clock"; printf '%s\n' "$code" > "logs/$name.code"
test "$code" = 0 && test -s "takes/$name.mp4"
sha256sum "takes/$name.mp4" > "logs/$name.sha"
touch "logs/$name.done"
{ grep -a "^$$ " logs/rfvw-boot.log 2>/dev/null || true; } > "logs/$name.rfvw-boot"
