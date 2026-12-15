#!/bin/sh
# Extra cameras and matched control frames. Run after the main Metal process exits.
set -eu
export VECLIB_MAXIMUM_THREADS=1
p=.runtime/gl/bin/python
s=skills/harbor-cascade
"$p" "$s/unit.py"
"$p" "$s/photograph.py" --scene unit --tag additional --spp 6 --width 1280 --shutter .25 --frames 222 230 239 450 456 464 479 128 135 141 368 373 377 382 391
export CASCADE_REMOVE=a1
.runtime/impact/physics/bin/python "$s/breakup.py"
"$p" "$s/assemble.py" --name control
"$p" "$s/refit.py"
"$p" "$s/photograph.py" --scene control-locked --tag counter --width 1280 --spp 6 --frames 460 $(seq 393 421)
