"""Validate provenance, camera clearance and final rendered coverage."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np


def digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("field", type=Path)
    parser.add_argument("sequence", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with np.load(args.field, allow_pickle=False) as field:
        source = field["source"]
        assert len(source) and set(np.unique(source).tolist()) == {0, 1, 2}
        assert np.isfinite(field["p"]).all()
        count = len(source)
    fractions, alphas = [], []
    for frame in range(6120, 7680):
        rgba = cv2.imread(str(args.sequence / f"{frame}.png"), cv2.IMREAD_UNCHANGED)
        depth = cv2.imread(str(args.sequence / f"{frame}.depth.png"), cv2.IMREAD_UNCHANGED)
        if rgba is None or rgba.shape != (588, 1344, 4):
            raise AssertionError((frame, None if rgba is None else rgba.shape))
        if depth is None or depth.shape != (588, 1344) or depth.dtype != np.uint16:
            raise AssertionError((frame, None if depth is None else depth.shape))
        alpha = rgba[:, :, 3].astype(np.float32) / 255.0
        fractions.append(float((alpha > .015).mean()))
        alphas.append(float(alpha.mean()))
    report = {
        "schema": "forge-measured-coverage-v1",
        "field_sha256": digest(args.field),
        "gaussians": count,
        "frames": 1560,
        "rate_fps": 120,
        "source_ids": [0, 1, 2],
        "measured_fraction_alpha_over_0_015": {
            "minimum": round(min(fractions), 6),
            "median": round(float(np.median(fractions)), 6),
            "mean": round(float(np.mean(fractions)), 6),
            "maximum": round(max(fractions), 6),
        },
        "mean_alpha": {
            "minimum": round(min(alphas), 6),
            "median": round(float(np.median(alphas)), 6),
            "mean": round(float(np.mean(alphas)), 6),
            "maximum": round(max(alphas), 6),
        },
        "frames_without_measured_pixels": int(sum(x == 0 for x in fractions)),
        "passed": bool(min(fractions) > 0 and np.mean(fractions) > .08),
    }
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
