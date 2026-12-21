#!/usr/bin/env python3
"""Render the fitted structure in the last accepted collision camera."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
BRAID = ROOT / "research/2026-12-21-braid/stage"
sys.path.insert(0, str(BRAID))
os.environ["BRAID_PRINT"] = "1"
os.environ["BRAID_PLATES"] = str(ROOT / ".runtime/braid/quay/frames")

import project  # noqa: E402
import shoot  # noqa: E402

spec = importlib.util.spec_from_file_location("rivet_shell", Path(__file__).with_name("shell.py"))
assert spec and spec.loader
shell = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shell)


def tile(image: np.ndarray, label: str) -> np.ndarray:
    result = cv.resize(image, (672, 312), interpolation=cv.INTER_AREA)
    cv.putText(result, label, (10, 25), cv.FONT_HERSHEY_SIMPLEX, .62, (12, 14, 16), 3, cv.LINE_AA)
    cv.putText(result, label, (10, 25), cv.FONT_HERSHEY_SIMPLEX, .62, (221, 230, 235), 1, cv.LINE_AA)
    return result


def render(with_structure: bool) -> list[np.ndarray]:
    original = project.car

    def fitted(key: str) -> np.ndarray:
        mesh = original(key)
        return shell.apply(mesh) if with_structure and key == "police" else mesh

    project.car = fitted
    try:
        world, events = shoot.setup()
        scene = project.Scene(1344, 624, 2)
        scene.has_bank = True
        camera = shoot.rail(world, events)
        return list(shoot.frames(scene, world, events, [177, 203, 249, 345], camera))
    finally:
        project.car = original


def main() -> None:
    before = render(False)
    after = render(True)
    rows = []
    for frame, a, b in zip((177, 203, 249, 345), before, after):
        rows.append(np.hstack((tile(a, f"existing / {frame}"), tile(b, f"NHTSA structure / {frame}"))))
    output = ROOT / "research/2026-12-21-rivet/evidence/body-scene.jpg"
    assert cv.imwrite(str(output), np.vstack(rows), [cv.IMWRITE_JPEG_QUALITY, 94])
    differences = []
    for frame, a, b in zip((177, 203, 249, 345), before, after):
        delta = cv.absdiff(a, b)
        differences.append(
            {
                "frame": frame,
                "mean_absolute_channel_difference": float(delta.mean()),
                "pixels_above_8": float(np.mean(np.max(delta, axis=2) > 8)),
                "maximum_channel_difference": int(delta.max()),
            }
        )
    report = {
        "same_world_cache": True,
        "same_camera": True,
        "same_exposure_indices": [177, 203, 249, 345],
        "comparison": differences,
        "interpretation": "Pixel differences show that added structure is visible. They do not establish physical correctness or photorealism.",
    }
    output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    print(output)


if __name__ == "__main__":
    main()
