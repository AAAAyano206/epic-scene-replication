#!/bin/sh
# One process at a time. Both sets of frames share the same cut and time base.
set -eu
export VECLIB_MAXIMUM_THREADS=1
s=skills/harbor-aftershock
p=.runtime/gl/bin/python
d=.runtime/aftershock
"$p" "$s/stage.py" --scene corner --tag picture --width 1280 --spp 6 --frames $("$p" -c 'p=[310,242,334,211,274,350,187,252,290,316,317,218];print(*p,*(i for i in range(180,351) if i not in p))') >> "$d/corner-render.log" 2>&1
"$p" "$s/stage.py" --scene aftershock --tag picture --width 1280 --spp 6 --frames $("$p" -c 'print(*range(180),*range(351,384))') >> "$d/final-render.log" 2>&1
"$p" "$s/finish.py" > "$d/mux.log" 2>&1
"$p" "$s/screen.py" > "$d/qa.log" 2>&1
