set -e
p=.runtime/gl/bin/python
s=skills/harbor-impact
"$p" "$s/render.py" --pickup --tag pickups --width 1280 --spp 5 --resume > .runtime/impact/retake.log 2>&1
"$p" "$s/print_film.py" > .runtime/impact/grade.log 2>&1
"$p" "$s/verify.py" > .runtime/impact/verify.log 2>&1
"$p" "$s/proof.py" > .runtime/impact/proof.log 2>&1
tail -2 .runtime/impact/grade.log
