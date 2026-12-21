#!/usr/bin/env python3
"""Render fixed orthographic evidence views of the fitted structural surrogate."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("rivet_shell", HERE / "shell.py")
assert spec and spec.loader
shell = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shell)


COLORS = {
    "roof": (44, 183, 244),
    "pillar": (49, 108, 232),
    "rocker": (208, 112, 37),
    "door": (175, 72, 159),
    "glass": (207, 192, 92),
}


def group(row: np.ndarray) -> str:
    if int(row[8]) == 3:
        return "glass"
    channel = tuple(np.round(row[12:16], 2))
    known = {
        tuple(np.round(shell._channels(name), 2)): name
        for name in ("roof", "pillar", "rocker", "door")
    }
    return known[channel]


def view(mesh: np.ndarray, axes: tuple[int, int, int], title: str) -> np.ndarray:
    width, height = 820, 430
    image = np.full((height, width, 3), (21, 25, 29), np.uint8)
    triangles = mesh.reshape(-1, 3, shell.LAYOUT)
    points = triangles[:, :, :3]
    u, v, depth = axes
    lo = points[:, :, [u, v]].min(axis=(0, 1))
    hi = points[:, :, [u, v]].max(axis=(0, 1))
    span = np.maximum(hi - lo, 1e-6)
    scale = min((width - 50) / span[0], (height - 70) / span[1])
    centre = (lo + hi) * 0.5
    screen = (points[:, :, [u, v]] - centre) * scale
    screen[:, :, 0] += width * 0.5
    screen[:, :, 1] = height * 0.54 - screen[:, :, 1]
    order = np.argsort(points[:, :, depth].mean(axis=1))
    for index in order:
        face = np.rint(screen[index]).astype(np.int32)
        name = group(triangles[index, 0])
        color = np.asarray(COLORS[name], float)
        normal = triangles[index, 0, 3:6]
        light = 0.50 + 0.50 * abs(float(normal[depth]))
        shade = tuple(map(int, np.clip(color * light, 0, 255)))
        cv.fillConvexPoly(image, face, shade, cv.LINE_AA)
    cv.putText(image, title, (18, 30), cv.FONT_HERSHEY_SIMPLEX, .68, (230, 236, 240), 1, cv.LINE_AA)
    return image


def main() -> None:
    mesh, report = shell.load_or_build()
    images = [
        view(mesh, (1, 2, 0), "side / longitudinal structural layers"),
        view(mesh, (0, 2, 1), "front / pillars, rockers and glazing"),
        view(mesh, (0, 1, 2), "top / roof and door intrusion members"),
    ]
    canvas = np.vstack(images)
    y = canvas.shape[0] - 15
    text = f"NHTSA/NCAC Taurus surrogate   {report['triangles']:,} triangles   fitted inside existing shell"
    cv.rectangle(canvas, (0, y - 31), (canvas.shape[1], y + 10), (11, 14, 17), -1)
    cv.putText(canvas, text, (18, y - 5), cv.FONT_HERSHEY_SIMPLEX, .48, (215, 222, 227), 1, cv.LINE_AA)
    output = HERE.parent / "evidence/body-review.jpg"
    output.parent.mkdir(parents=True, exist_ok=True)
    assert cv.imwrite(str(output), canvas, [cv.IMWRITE_JPEG_QUALITY, 94])
    print(output)


if __name__ == "__main__":
    main()
