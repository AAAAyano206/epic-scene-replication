#!/bin/bash
# Use Python with NumPy, Pillow and OpenCV. Script assumes macOS fonts.
set -euo pipefail
cd "$(dirname "$0")"
py=${PYTHON:-python3}
"$py" grains.py "${1:-final}" ratchet ../prompts/registration.json
"$py" review.py compare c3 d rigid ratchet
"$py" review.py retakes pulse shell bind reprise
"$py" review.py contact reprise street match final
"$py" damage.py
"$py" timeline.py c3 d curb rigid pulse shell bind reprise street match final ratchet
"$py" quarters.py c3 rigid pulse shell bind reprise street match final ratchet
"$py" measure.py pulse shell bind reprise street match final ratchet
"$py" entry.py
"$py" panels.py curb rigid match final
