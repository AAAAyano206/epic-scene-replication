#!/usr/bin/env python3
"""CLI for the Switchyard deformable-structure cache."""
from __future__ import annotations

import argparse
from pathlib import Path

from cache import build_cache


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--state",
        type=Path,
        default=ROOT / "research/2026-12-17-switchyard/physics/state.npz",
    )
    parser.add_argument(
        "--events",
        type=Path,
        default=ROOT / "research/2026-12-17-switchyard/physics/events.json",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=HERE / "structure-cache.npz",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    print(build_cache(args.state, args.events, args.output))
