"""Export one Gaussian NPZ to the 56-byte C++ projector layout."""
from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("asset", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with np.load(args.asset, allow_pickle=False) as data:
        packed = np.column_stack((
            data["p"], data["scale"].astype(np.float32), data["q"].astype(np.float32),
            data["rgb"].astype(np.float32), data["a"].astype(np.float32),
        )).astype(np.float32)
    if packed.shape[1] != 14:
        raise AssertionError(packed.shape)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    packed.tofile(args.output)
    print(f"gaussians={len(packed)} bytes={args.output.stat().st_size}")


if __name__ == "__main__":
    main()
