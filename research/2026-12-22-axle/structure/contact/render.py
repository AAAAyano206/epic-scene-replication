#!/usr/bin/env python3
"""Run the shared renderer against the contact-driven structure cache."""

from __future__ import annotations

import os
from pathlib import Path
import runpy
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
os.environ["AXLE_OUTPUT_DIR"] = str(HERE)
os.environ["AXLE_SCRATCH"] = str(ROOT / ".runtime/axle-contact")
os.environ["AXLE_CACHE_PATH"] = str(ROOT / ".runtime/axle-contact/buckle-contact-driven.npz")
os.environ["AXLE_STRUCTURE_PATH"] = str(ROOT / ".runtime/axle-contact/structure-contact-driven.npz")
os.environ["AXLE_EVENT_START"] = "181"
parent = HERE.parent / "render.py"
sys.path.insert(0, str(parent.parent))
runpy.run_path(str(parent), run_name="__main__")
