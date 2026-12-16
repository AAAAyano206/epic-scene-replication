#!/bin/bash
# Isolated worker. Invoke only for a private single-GPU worker. Logs kept in the working directory.
set -eo pipefail
source "${H3_BASE:-/mnt/sfs_turbo/export/minimax-h3}/env.sh"
port="$1"; list="$2"
cd "$(dirname "$0")"
sed -e 's/"num_inference_steps": 50,/"num_inference_steps": 4,/' "$BASE_DIR/generate_video.py" > "client-$port.py"
for ((i=0;i<210;i++)); do
    if curl -sf --max-time 4 http://127.0.0.1:"$port"/health >/dev/null; then break; fi
    sleep 3
done
while read -r n seed; do
    [[ -n "$n" && ! -e "$n.receipt" && -e "$n.png" && -e "$n.txt" ]] || exit 2
    echo "$n" "$seed" "$(date +%s)" start
    case "$n" in
        father) flags=(--task fl2va --first-frame father.png) ;;
        pedal) flags=(--task fl2va --first-frame pedal.png) ;;
        bowls) flags=(--task ref2va --first-frame bowls.png --reference 73-key.png) ;;
        press) flags=(--task fl2va --first-frame press.png) ;;
        evidence) flags=(--task fl2va --first-frame evidence.png) ;;
        express) flags=(--task ref2va --first-frame express.png --reference 90-choice.png) ;;
        hunter) flags=(--task ref2va --first-frame hunter.png --reference 14-yellow.png) ;;
        sprint) flags=(--task ref2va --first-frame sprint.png --reference 19-block.png) ;;
        pier) flags=(--task ref2va --first-frame pier.png --reference 90-choice.png) ;;
        memory) flags=(--task ref2va --first-frame memory.png --reference father.png --reference 04-courier.png) ;;
        blackout) flags=(--task fl2va --first-frame blackout.png) ;;
        gouge) flags=(--task fl2va --first-frame gouge.png) ;;
        brake) flags=(--task fl2va --first-frame brake.png) ;;
        bracing) flags=(--task fl2va --first-frame bracing.png) ;;
        panic) flags=(--task fl2va --first-frame panic.png) ;;
        spare) flags=(--task fl2va --first-frame spare.png) ;;
        flyby) flags=(--task fl2va --first-frame flyby.png) ;;
        dock) flags=(--task ref2va --first-frame dock.png --reference 55-backlight.png) ;;
        charge) flags=(--task fl2va --first-frame charge.png) ;;
        pursuer) flags=(--task ref2va --first-frame pursuer.png --reference 14-yellow.png) ;;
        rail) flags=(--task fl2va --first-frame rail.png --last-frame blackout.png) ;;
        engineer) flags=(--task ref2va --first-frame engineer.png --reference 06-watch.png) ;;
        table) flags=(--task ref2va --first-frame bowls.png --reference bowls.png --last-frame bowls.png) ;;
        crossrail) flags=(--task fl2va --first-frame sprint.png) ;;
        *) exit 3 ;;
    esac
    python "client-$port.py" "$(cat "$n.txt")" "${flags[@]}" --seconds 6 --seed "$seed" --url "http://127.0.0.1:$port" --output "$PWD/$n.mp4" </dev/null >"$n.receipt" 2>&1 || { tail -c 460 "$n.receipt";exit 1; }
    echo "$n" "$seed" "$(date +%s)" "$(sha256sum "$n.mp4"|cut -d' ' -f1)"
done < "$list"
