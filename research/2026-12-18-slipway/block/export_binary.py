"""Export placed Gaussian attributes to the C++ projector's 56-byte layout."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from district import load_placed_numpy


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    arrays = load_placed_numpy()
    packed = np.column_stack((
        arrays["p"], arrays["scale"].astype(np.float32),
        arrays["q"].astype(np.float32), arrays["rgb"].astype(np.float32),
        arrays["a"].astype(np.float32),
    )).astype(np.float32)
    if packed.shape[1] != 14:
        raise AssertionError(packed.shape)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    packed.tofile(args.output)
    print(f"gaussians={len(packed)} bytes={args.output.stat().st_size}")


if __name__ == "__main__":
    main()
