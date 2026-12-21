"""Render deterministic flat-shaded evidence without requiring Blender."""
from __future__ import annotations

import cv2 as cv
import numpy as np
from pathlib import Path

from kit import ROOT, traffic, upgrade


COLORS = np.array([
    [70, 92, 110], [180, 185, 188], [36, 138, 210], [46, 61, 66],
    [25, 26, 28], [91, 97, 101], [155, 161, 164], [49, 53, 57],
    [65, 67, 70], [31, 42, 180], [224, 232, 235], [45, 52, 65],
    [95, 80, 45], [30, 147, 212], [72, 75, 78], [190, 194, 182],
], np.uint8)


def hero() -> np.ndarray:
    source = np.load(ROOT / ".runtime/recoil/models/pickup.npz")
    wheel = source["wheel"].astype(int)
    base = np.column_stack((source["vertices"], source["normals"], wheel, wheel,
                            source["mat"], source["centers"][wheel],
                            np.zeros((len(wheel), 4)))).astype("f4")
    return upgrade(base)


def panel(data: np.ndarray, title: str, rear=False) -> np.ndarray:
    image = np.full((300, 520, 3), (223, 226, 226), np.uint8)
    eye = np.array([5., -8.5 if rear else 8.5, 4.0])
    forward = -eye / np.linalg.norm(eye)
    right = np.cross(forward, [0, 0, 1]); right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    view = np.column_stack((right, up, forward))
    point = data[:, :3] @ view
    centre = .5 * (point[:, :2].min(0) + point[:, :2].max(0))
    scale = min(440 / np.ptp(point[:, 0]), 235 / np.ptp(point[:, 1]))
    xy = np.rint((point[:, :2] - centre) * [scale, -scale] + [260, 163]).astype(int)
    tri = xy.reshape(-1, 3, 2)
    depth = point[:, 2].reshape(-1, 3).mean(1)
    normal = data[:, 3:6].reshape(-1, 3, 3).mean(1) @ view
    material = data[:, 8].reshape(-1, 3)[:, 0].astype(int)
    for index in np.argsort(depth):
        light = .58 + .42 * max(0., normal[index, 2])
        color = np.clip(COLORS[material[index]] * light, 0, 255).astype(int).tolist()
        cv.fillConvexPoly(image, tri[index], color, cv.LINE_AA)
    cv.line(image, (18, 278), (502, 278), (115, 121, 123), 2, cv.LINE_AA)
    cv.putText(image, title, (16, 28), cv.FONT_HERSHEY_SIMPLEX, .68, (24, 29, 31), 2, cv.LINE_AA)
    return image


def main() -> None:
    result = np.vstack((
        np.hstack((panel(hero(), "Hero pickup / unified kit", True),
                   panel(traffic("van"), "High-roof delivery van"))),
        np.hstack((panel(traffic("city_taxi"), "City taxi"),
                   panel(traffic("yellow_taxi"), "Yellow taxi"))),
    ))
    target = Path(__file__).parents[1] / "evidence/fleet-review.jpg"
    target.parent.mkdir(exist_ok=True)
    if not cv.imwrite(str(target), result, [cv.IMWRITE_JPEG_QUALITY, 94]):
        raise RuntimeError(target)
    print(target)


if __name__ == "__main__":
    main()
