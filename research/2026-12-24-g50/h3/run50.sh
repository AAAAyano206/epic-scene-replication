#!/bin/bash
# One G50 job on a reserved server. args: GPU NAME ARM SEED
# Same Ref2VA task all arms. zero = six static hero refs (no 3D support/direction); correct/reversed = six real 3D support views.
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
# All arms use the SAME native Ref2VA task and profile. zero = six static copies of hero.png (no new visible surface, no roll direction); active = six real 3D support views of correct or reversed.
refs=()
if [[ "$arm" = zero ]]; then
  for i in 1 2 3 4 5 6; do refs+=(--reference inputs/hero.png); done
else
  for t in 120 155 185 200 240 300; do refs+=(--reference "inputs/support-$arm/support-$t.jpg"); done
fi
python3 - "$name" "$arm" "$seed" "$base" "${refs[@]}" <<'PY' > "logs/$name.json"
import json,sys,hashlib,pathlib
n,a,s,base=sys.argv[1:5]; refargs=sys.argv[5:]
refs=[refargs[i+1] for i,x in enumerate(refargs) if x=='--reference']
files=['inputs/hero.png','inputs/end.png','inputs/timing.txt'] + ([f'inputs/support-{a}/support-{t}.jpg' for t in ('120','155','185','200','240','300')] if a!='zero' else [])
assert all(pathlib.Path(f).is_file() for f in files)
assert len(refs)==6
print(json.dumps({'schema':'g50-take-request-v2','name':n,'arm':a,'seed':int(s),'task':'ref2va','server_variant':'fl2va+ref2va','steps':14,'flow_shift':3.8,'audio_flow_shift':3.0,'seconds':4,'raw_frames_requested':107,'reference_paths':refs,'first_frame':'inputs/hero.png','last_frame':'inputs/end.png','reference_count':len(refs),'inputs_sha256':{f:hashlib.sha256(pathlib.Path(f).read_bytes()).hexdigest() for f in dict.fromkeys(files)},'base_url':base},indent=2))
PY
args=(--task ref2va "${refs[@]}" --seconds 4 --seed "$seed" --url "$base" --output "$PWD/takes/$name.mp4" --first-frame inputs/hero.png --last-frame inputs/end.png)
date +%s > "logs/$name.clock"
set +e
python3 h3/h3_client.py "$(cat inputs/timing.txt)" "${args[@]}" > "logs/$name.receipt" 2>&1
code=$?
set -e
date +%s >> "logs/$name.clock"; printf '%s\n' "$code" > "logs/$name.code"
test "$code" = 0 && test -s "takes/$name.mp4"
sha256sum "takes/$name.mp4" > "logs/$name.sha"
touch "logs/$name.done"
