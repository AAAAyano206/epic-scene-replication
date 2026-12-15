set -e
p=.runtime/gl/bin/python
s=skills/harbor-impact
"$p" "$s/build.py" > .runtime/impact/second-build.log 2>&1
"$p" "$s/contact_check.py" dressed > .runtime/impact/dressed-contact.log 2>&1
"$p" "$s/render.py" --tag dressed --width 1024 --spp 5 --frames 66 149 175 208 242 263 274 315 330 352 13 92 > .runtime/impact/dress.log 2>&1
"$p" "$s/sheet.py" dressed dressed
