"""Run the upstream Switchyard renderer with the CC0 pickup fleet installed."""

from pathlib import Path
import runpy
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
UPSTREAM = ROOT / "research/2026-12-17-switchyard"
sys.path.insert(0, str(UPSTREAM))
sys.path.insert(0, str(HERE))

from vehicles import fleet  # noqa: E402
import pickup  # noqa: E402


pickup.install(fleet)
runpy.run_path(str(UPSTREAM / "stage/capture.py"), run_name="__main__")
