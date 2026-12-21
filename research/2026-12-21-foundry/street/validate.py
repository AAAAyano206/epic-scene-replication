"""Validate projected files and exercise the measured-street compositor."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2 as cv
import numpy as np

from grade import compose


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--view", choices=("final", "groundside", "witness"), required=True)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--negative", type=Path)
    parser.add_argument("--camera", type=Path, required=True)
    parser.add_argument("--frames", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    frames = [int(value) for value in args.frames.split(",")]
    camera = np.load(args.camera)
    rows = []
    for frame in frames:
        data = cv.imread(str(args.projection / f"{frame}.png"), -1)
        depth_raw = cv.imread(str(args.projection / f"{frame}.depth.png"), -1)
        if data is None or data.shape != (588, 1344, 4) or depth_raw is None:
            raise ValueError(f"missing or invalid projection {frame}")
        row = {"frame": frame, "raw": int(np.count_nonzero(data[..., 3] > 3))}
        if args.negative:
            image = cv.imread(str(args.negative / f"{frame}.jpg"))
            z = cv.imread(str(args.negative / "depth" / f"z{frame}.png"), -1)
            if image is None or z is None:
                raise ValueError(f"missing negative {frame}")
            local = frame - 6120
            _, row = compose(frame, image, z.astype(np.float32) * (650.0 / 65535.0),
                             camera["world"][local],
                             float(camera["lens"][local]) * 1344.0 / 36.0,
                             data, depth_raw.astype(np.float32) * (650.0 / 65535.0))
            if row["near_leaks"]:
                raise ValueError((frame, row["near_leaks"]))
        rows.append(row)
    report = {
        "view": args.view,
        "frames": len(rows),
        "empty": sum(row["raw"] == 0 for row in rows),
        "raw_minimum": min(row["raw"] for row in rows),
        "mean_fraction": round(float(np.mean([row.get("fraction", 0.0) for row in rows])), 6),
        "mean_weight": round(float(np.mean([row.get("weight", 0.0) for row in rows])), 6),
        "maximum_near_leaks": max(row.get("near_leaks", 0) for row in rows),
        "samples": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "samples"}))


if __name__ == "__main__":
    main()
