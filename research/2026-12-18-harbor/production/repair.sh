#!/bin/bash
# Render the affected source frames only, never retime or use optical-flow replacements.
set -eu
H=research/2026-12-18-harbor
export CRANE=counter FIELD=north9 HZ=120 SPP=10
export FRAMES=$(python3 -c "import json;print(','.join(map(str,json.load(open('$H/evidence/guide.json'))['changed_frames'])))")
bash "$H/production/take.sh" "$1" north-repair
