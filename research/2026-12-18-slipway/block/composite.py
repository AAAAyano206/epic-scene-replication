"""Depth-compose one Blender frame with its measured 3DGS frame."""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("blender", type=Path)
    parser.add_argument("blender_depth", type=Path)
    parser.add_argument("gaussian", type=Path)
    parser.add_argument("gaussian_depth", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--protected-mask", type=Path)
    parser.add_argument("--bias-metres", type=float, default=0.12)
    args = parser.parse_args()
    base = cv2.imread(str(args.blender), cv2.IMREAD_COLOR)
    base_z = cv2.imread(str(args.blender_depth), cv2.IMREAD_UNCHANGED)
    splat = cv2.imread(str(args.gaussian), cv2.IMREAD_UNCHANGED)
    splat_z = cv2.imread(str(args.gaussian_depth), cv2.IMREAD_UNCHANGED)
    if base is None or splat is None or base_z is None or splat_z is None:
        raise FileNotFoundError("one or more composite inputs are missing")
    if splat.shape[:2] != base.shape[:2] or splat.shape[2] != 4:
        raise ValueError(f"input shapes do not match: {base.shape}, {splat.shape}")
    bz = base_z.astype(np.float32) * 650.0 / 65535.0
    gz = splat_z.astype(np.float32) * 650.0 / 65535.0
    alpha = splat[:, :, 3].astype(np.float32) / 255.0
    in_front = (alpha > 1.0 / 255.0) & (gz + args.bias_metres < bz)
    if args.protected_mask:
        protected = cv2.imread(str(args.protected_mask), cv2.IMREAD_GRAYSCALE)
        if protected is None or protected.shape != base.shape[:2]:
            raise ValueError("protected mask is missing or has the wrong shape")
        in_front &= protected < 128
    amount = (alpha * in_front)[..., None]
    result = np.clip(
        splat[:, :, :3].astype(np.float32) * amount
        + base.astype(np.float32) * (1.0 - amount),
        0, 255,
    ).astype(np.uint8)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(args.output), result):
        raise RuntimeError(f"could not write {args.output}")


if __name__ == "__main__":
    main()
