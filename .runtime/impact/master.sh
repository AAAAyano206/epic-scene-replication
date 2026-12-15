set -e
p=.runtime/gl/bin/python
s=skills/harbor-impact
"$p" "$s/build.py" > .runtime/impact/master-build.log 2>&1
"$p" "$s/contact_check.py" scene > .runtime/impact/master-contact.log 2>&1
"$p" "$s/render.py" --tag take --width 1280 --spp 5 --resume > .runtime/impact/master-render.log 2>&1
