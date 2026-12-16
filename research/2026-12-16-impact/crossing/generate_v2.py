#!/usr/bin/env python3
"""Generate the repaired crossing revision without overwriting brake.mp4."""

from pathlib import Path

import generate


generate.OUTPUT = Path(__file__).resolve().parent / "brake-v2.mp4"


if __name__ == "__main__":
    generate.main()
