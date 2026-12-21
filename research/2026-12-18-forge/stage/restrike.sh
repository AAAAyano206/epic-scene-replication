#!/bin/bash
set -euo pipefail
s=research/2026-12-18-forge/stage
frames=$(cd "$s";../../../.runtime/gl/bin/python -c 'from leadfloor import windows;print(",".join(str(i)for a,b,_ in windows for i in range(a,b+1)))')
bash "$s/metal.sh" restrike "$frames"
.runtime/gl/bin/python "$s/restrike.py" restrike
