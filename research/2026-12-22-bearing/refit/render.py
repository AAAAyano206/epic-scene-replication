#!/usr/bin/env python3
"""Use the shared Bearing renderer with Seat caches and event timing."""

import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DYNAMICS = HERE.parent / "dynamics"
RUNTIME = ROOT / ".runtime/bearing-refit"
spec = importlib.util.spec_from_file_location("seat_bearing_render", DYNAMICS / "render.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.HERE = HERE
module.RUNTIME = RUNTIME
module.base.OUTPUT = HERE
module.base.SCRATCH = RUNTIME
module.base.CACHE_PATH = RUNTIME / "buckle-feedback.npz"
module.base.STRUCTURE_PATH = RUNTIME / "structure-feedback.npz"
module.base.EVENT_START = json.loads((HERE / "solve.json").read_text())["secondary_glass_event_frame_for_render"]
module.base.coupling.RUNTIME = RUNTIME / "view"
module.base.r.RUNTIME = module.base.coupling.RUNTIME
prepare_runtime = module.prepare_runtime
prepare_project = module.prepare_project
coupling = module.coupling
r = module.r
corrected_world = module.corrected_world

if __name__ == "__main__":
    if "--controls" in sys.argv:
        from controls import main
        main()
    else:
        module.main()
