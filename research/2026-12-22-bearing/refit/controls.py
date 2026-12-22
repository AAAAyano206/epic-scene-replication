#!/usr/bin/env python3
"""Export Seat depth and part controls through the shared implementation."""

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
DYNAMICS = HERE.parent / "dynamics"
spec = importlib.util.spec_from_file_location("seat_bearing_controls", DYNAMICS / "controls.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.HERE = HERE
module.RUNTIME = HERE.parents[2] / ".runtime/bearing-refit"
main = module.main

if __name__ == "__main__":
    main()
