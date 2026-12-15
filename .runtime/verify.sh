p=.runtime/gl/bin/python; s=skills/harbor-city; d=research/2026-12-14-harbor; b=$d-city/outputs/port.blend
tail -2 .runtime/master.log; test -f "$b" || exit 2
"$p" "$s/contact.py" "$b" "$d-city/logs/contact.json" >.runtime/port-contact.log 2>&1
"$p" "$s/frame_check.py" "$b" "$d-motion/logs/frustum.json" >.runtime/port-edge.log 2>&1
tail -3 .runtime/port-contact.log; tail -3 .runtime/port-edge.log
