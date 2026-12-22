#!/usr/bin/env python3
"""Build a same-time sheet and validate cadence, labels and unique frames."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import cv2 as cv
import numpy as np


SOURCE = Path(__file__).resolve().parent
HERE = Path(os.environ.get("AXLE_OUTPUT_DIR", SOURCE)).resolve()
TIMES = ((0, 0), (240, 60), (476, 119))
SEMANTIC = np.array([
    [70, 130, 180], [255, 190, 30], [0, 92, 225], [160, 60, 170],
    [0, 0, 142], [128, 64, 128], [70, 70, 70], [102, 102, 156],
    [220, 220, 0], [255, 255, 255], [0, 210, 180], [255, 100, 0],
    [0, 0, 70],
], np.uint8)
PARTS = np.array([
    [18, 22, 25], [25, 25, 25], [230, 180, 35], [65, 145, 225],
    [80, 220, 240], [30, 80, 210],
], np.uint8)


def frames(path: Path) -> list[np.ndarray]:
    capture = cv.VideoCapture(str(path))
    result = []
    while True:
        ok, image = capture.read()
        if not ok:
            break
        result.append(image)
    capture.release()
    return result


def main() -> None:
    native = frames(HERE / "base-120.mp4")
    depth = frames(HERE / "depth.mp4")
    ids = np.load(HERE / "ids.npz", allow_pickle=False)["ids"]
    parts = np.load(HERE / "parts.npz", allow_pickle=False)["parts"]
    assert len(native) == 480 and len(depth) == 120
    assert ids.shape == parts.shape == (120, 624, 1344)
    assert set(np.unique(ids)).issubset(set(range(13)))
    assert set(np.unique(parts)) == set(range(6))
    rows = []
    for physical, control in TIMES:
        dep = cv.cvtColor(depth[control], cv.COLOR_BGR2GRAY)
        panels = (
            native[physical],
            cv.cvtColor(dep, cv.COLOR_GRAY2BGR),
            SEMANTIC[ids[control]][:, :, ::-1],
            PARTS[parts[control]][:, :, ::-1],
        )
        tiles = []
        for title, panel in zip(("physical", "depth", "semantic", "parts"), panels):
            tile = cv.resize(panel, (448, 208), interpolation=cv.INTER_NEAREST if title in ("semantic", "parts") else cv.INTER_AREA)
            cv.putText(tile, f"{title}  {control / 30:.3f}s", (10, 25), cv.FONT_HERSHEY_SIMPLEX,
                       .62, (240, 245, 250), 2, cv.LINE_AA)
            tiles.append(tile)
        rows.append(np.hstack(tiles))
    cv.imwrite(str(HERE / "review.jpg"), np.vstack(rows), [cv.IMWRITE_JPEG_QUALITY, 95])
    report = {
        "decoded_native_frames": len(native),
        "decoded_control_frames": len(depth),
        "unique_native_frames": len({hashlib.sha256(x.tobytes()).digest() for x in native}),
        "unique_depth_frames": len({hashlib.sha256(x.tobytes()).digest() for x in depth}),
        "semantic_ids": np.unique(ids).tolist(),
        "part_ids": np.unique(parts).tolist(),
        "cable_pixels": int(np.count_nonzero(ids == 9)),
        "curb_pixels": int(np.count_nonzero(ids == 8)),
    }
    (HERE / "review.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
