#!/usr/bin/env python3
"""Create same-frame full and close review boards for the stripe repair."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent


def read_frame(path: Path, index: int) -> np.ndarray:
    cap = cv2.VideoCapture(str(path))
    cap.set(cv2.CAP_PROP_POS_FRAMES, index)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError(f"cannot read {path} frame {index}")
    return frame


def label(frame: np.ndarray, text: str) -> np.ndarray:
    result = frame.copy()
    cv2.rectangle(result, (0, 0), (result.shape[1], 37), (10, 10, 10), -1)
    cv2.putText(result, text, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.68, (245, 245, 245), 2, cv2.LINE_AA)
    return result


def main() -> None:
    config = json.loads((HERE / "calibration.json").read_text(encoding="utf-8"))
    source = (HERE / config["source"]).resolve()
    output = HERE / "link-final.mp4"
    first = int(config["first_frame"])
    chosen = [101, 104, 107, 108, 111, 112, 128, 136]

    full_rows = []
    detail_rows = []
    for absolute in chosen:
        before = read_frame(source, absolute)
        after = read_frame(output, absolute - first)
        full_before = cv2.resize(before, (672, 384), interpolation=cv2.INTER_AREA)
        full_after = cv2.resize(after, (672, 384), interpolation=cv2.INTER_AREA)
        full_rows.append(np.hstack((label(full_before, f"source {absolute}"), label(full_after, f"final {absolute}"))))

        x0, y0, x1, y1 = 300, 135, 875, 405
        crop_before = cv2.resize(before[y0:y1, x0:x1], (690, 324), interpolation=cv2.INTER_CUBIC)
        crop_after = cv2.resize(after[y0:y1, x0:x1], (690, 324), interpolation=cv2.INTER_CUBIC)
        detail_rows.append(np.hstack((label(crop_before, f"source {absolute} detail"), label(crop_after, f"final {absolute} detail"))))

    cv2.imwrite(str(HERE / "final-same-frame-board.jpg"), np.vstack(full_rows), [cv2.IMWRITE_JPEG_QUALITY, 94])
    cv2.imwrite(str(HERE / "final-stripe-detail-board.jpg"), np.vstack(detail_rows), [cv2.IMWRITE_JPEG_QUALITY, 96])


if __name__ == "__main__":
    cv2.setNumThreads(1)
    main()
