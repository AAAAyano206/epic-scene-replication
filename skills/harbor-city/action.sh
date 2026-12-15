#!/bin/sh
set -eu
p=${HARBOR_PYTHON:-.runtime/gl/bin/python}
s=skills/harbor-city
d=research/2026-12-14-harbor
b=$d-city/outputs/port.blend
o=$d-motion/outputs
case "$1" in
    build)
        "$p" "$s/stage.py" "$o/incident.blend" "$d-motion/logs/incident.json" --setup incident ;;
    sample)
        "$p" "$s/render.py" "$o/incident.blend" "$o/impact" --frames 0 22 42 60 89 --video --camera impact --width 832 --samples 4
        "$p" "$s/render.py" "$o/incident.blend" "$o/side" --frames 23 31 38 --video --camera impact-side --width 832 --samples 4
        "$p" "$s/render.py" "$o/incident.blend" "$o/high" --frames 90 143 --video --camera impact-high --width 832 --samples 4
        "$p" "$s/render.py" "$b" "$o/tail" --camera rain --video --frames 25 46 104 123 --width 960 --samples 6
        "$p" "$s/render.py" "$b" "$o/pursuit" --camera pursuit --video --frames 47 64 80 --width 960 --samples 6 ;;
    edit)
        "$p" "$s/render.py" "$b" "$o/tail" --camera rain --video --frames $(seq 25 37) $(seq 104 123) --width 960 --samples 6 --resume
        "$p" "$s/render.py" "$b" "$o/pursuit" --camera pursuit --video --start 52 --end 76 --width 960 --samples 6 --resume
        "$p" "$s/cut.py" edit ;;
    incident)
        "$p" "$s/render.py" "$o/incident.blend" "$o/impact" --frames $(seq 0 22) $(seq 39 89) --video --camera impact --width 832 --samples 4 --resume
        "$p" "$s/render.py" "$o/incident.blend" "$o/side" --start 23 --end 39 --video --camera impact-side --width 832 --samples 4 --resume
        "$p" "$s/render.py" "$o/incident.blend" "$o/high" --start 90 --end 144 --video --camera impact-high --width 832 --samples 4 --resume
        "$p" "$s/cut.py" incident ;;
    *) exit 1 ;;
esac
