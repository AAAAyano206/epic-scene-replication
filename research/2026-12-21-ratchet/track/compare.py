#!/usr/bin/env python3
"""Measure image-edge support around the D-derived target silhouettes.

This can reveal that a generated object moved away from the target. It is not a
segmentation score and cannot establish object identity or physical contact.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
TRACK = ROOT / "research/2026-12-21-ratchet/track"
IDS = ROOT / "research/2026-12-21-fourway/evidence/ids.npz"
VIDEOS = {
    "D": ROOT / "research/2026-12-21-fourway/outputs/d.mp4",
    "C3": ROOT / "research/2026-12-21-fourway/outputs/c3.mp4",
}
NAMES = ("gold", "blue", "vault", "police")
EVENTS = {"contact": 14, "lift": 17, "side": 25, "roof": 35, "inverted": 41}


def frames(path: Path):
    capture = cv.VideoCapture(str(path))
    assert capture.isOpened(), path
    for frame in range(96):
        ok, image = capture.read()
        assert ok and image.shape == (624, 1344, 3), (path, frame)
        yield image
    assert not capture.read()[0], path
    capture.release()


def main() -> None:
    def finite(value: float):
        return float(value) if np.isfinite(value) else None

    ids = np.load(IDS)["ids"]
    rows = []
    summary = {}
    for video, path in VIDEOS.items():
        values = np.full((96, 4), np.nan, np.float32)
        for frame, image in enumerate(frames(path)):
            grey = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
            edges = cv.Canny(cv.GaussianBlur(grey, (5, 5), 1.0), 25, 65)
            near = cv.dilate(edges, cv.getStructuringElement(cv.MORPH_ELLIPSE, (9, 9))) > 0
            for obj, label in enumerate(range(1, 5)):
                mask = (ids[frame] == label).astype(np.uint8)
                boundary = mask > cv.erode(mask, np.ones((3, 3), np.uint8))
                if boundary.any():
                    values[frame, obj] = near[boundary].mean()
                rows.append((video, frame, frame / 24, NAMES[obj], values[frame, obj]))
        summary[video] = {
            "mean_boundary_edge_support": {
                name: finite(np.nanmean(values[:, obj])) for obj, name in enumerate(NAMES)
            },
            "event_boundary_edge_support": {
                event: {name: finite(values[frame, obj]) for obj, name in enumerate(NAMES)}
                for event, frame in EVENTS.items()
            },
        }
    with (TRACK / "comparison.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("video", "frame", "time_s", "object", "boundary_edge_support_4px"))
        writer.writerows(rows)
    report = {
        "method": "Canny 25/65 after 5x5 Gaussian; target ID boundary supported within four pixels",
        "warning": "edge support is a drift diagnostic, not segmentation, identity, contact or realism proof",
        "events": EVENTS,
        "videos": summary,
    }
    (TRACK / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
