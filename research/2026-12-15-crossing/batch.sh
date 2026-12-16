#!/bin/bash
# Run only under a private task directory and the matching private H3 service.
# Each worker owns its own ordered list. One request per name, no replay after acceptance.
set -eu
umask 077
p="$1"; list="$2"
echo $$ > "batch-$p.pid"
while read -r name seed;do
    [[ "$name" =~ ^[a-z0-9-]+$ ]] || exit 2
    for i in {1..380};do
        if [[ -e "$name.skip" ]];then break;fi
        if [[ -s "$name.png" && -s "$name.txt" ]] && curl -sf --max-time 3 "http://127.0.0.1:$p/health" >/dev/null;then break;fi
        sleep 4
    done
    if [[ -e "$name.skip" ]];then continue;fi
    test -s "$name.png" && test -s "$name.txt"
    if [[ -e "$name.receipt" || -e "$name.mp4" || -s "v$name.motion" ]];then echo "Check $name first"; exit 8;fi
    echo "$name $seed" >"v$name.list"
    bash motion.sh "$p" "v$name.list" >"v$name.motion" 2>&1 </dev/null
done <"$list"
