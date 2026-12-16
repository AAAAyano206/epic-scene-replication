#!/bin/bash
# Isolated worker. Invoke only for a private single-GPU worker. Logs kept in the working directory.
set -eo pipefail
source "${H3_BASE:?set H3_BASE to the H3 installation}/env.sh"
port="$1"; list="$2"
cd "$(dirname "$0")"
sed -e 's/"num_inference_steps": 50,/"num_inference_steps": 4,/' "$BASE_DIR/generate_video.py" > "client-$port.py"
for ((i=0;i<210;i++)); do
    if curl -sf --max-time 4 http://127.0.0.1:"$port"/health >/dev/null; then break; fi
    sleep 3
done
while read -r n seed sec; do
    [[ -n "$n" && ! -e "$n.receipt" && -e "$n.png" && -e "$n.txt" ]] || exit 2
    echo "$n" "$seed" "$(date +%s)" start
    references=()
    for ref in "$n"-ref*.png; do if [[ -f "$ref" ]];then references+=(--reference "$ref");fi;done
    last=()
    if [[ -f "$n-end.png" ]]; then last+=(--last-frame "$n-end.png"); fi
    python "client-$port.py" "$(cat "$n.txt")" --task ref2va "${references[@]}" --first-frame "$n.png" "${last[@]}" --seconds "${sec:-6}" --seed "$seed" --url "http://127.0.0.1:$port" --output "$PWD/$n.mp4" </dev/null >"$n.receipt" 2>&1 || { tail -c 460 "$n.receipt";exit 1; }
    echo "$n" "$seed" "$(date +%s)" "$(sha256sum "$n.mp4"|cut -d' ' -f1)"
done < "$list"
