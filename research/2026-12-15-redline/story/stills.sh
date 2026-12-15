#!/bin/bash
set -eo pipefail
source "${H3_BASE:?set H3_BASE to the local installation directory}/env.sh"
cd "$(dirname "$0")"
for k in {1..220}; do
    if curl -sf --max-time 3 http://127.0.0.1:${H3_IMAGE_PORT:-32147}/health >/dev/null; then break; fi
    sleep 3
done
while read -r n seed; do
    [[ -n "$n" && ! -e "$n.png" ]] || continue
    echo "$n" "$seed" "$(date +%s)" start
    python "$BASE_DIR/generate_image.py" "$(cat "$n-image.txt")" --size 1344x768 --min-generation-area 1032192 --seed "$seed" --url http://127.0.0.1:${H3_IMAGE_PORT:-32147} --output "$PWD/$n.png" </dev/null >"$n.log" 2>&1 || { tail -c 460 "$n.log";exit 1; }
    echo "$n" "$seed" "$(date +%s)" "$(sha256sum "$n.png"|cut -d' ' -f1)"
done < "$1"
