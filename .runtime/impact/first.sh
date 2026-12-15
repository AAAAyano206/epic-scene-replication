set -e
p=.runtime/gl/bin/python
s=skills/harbor-impact
"$p" "$s/build.py" > .runtime/impact/first-build.log 2>&1
"$p" "$s/render.py" --tag contact --width 896 --spp 4 --frames 62 111 139 151 165 188 201 230 243 253 270 283 298 312 333 0 44 88 355 380 > .runtime/impact/first-render.log 2>&1
"$p" "$s/sheet.py" contact contact
