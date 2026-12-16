#!/usr/bin/env python3
"""Render the computed structural state, without changing it, for review."""

from __future__ import annotations

from pathlib import Path
import subprocess

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent


def _view(points: np.ndarray, axes: tuple[int, int], bounds: tuple[float, float, float, float], size: tuple[int, int]) -> np.ndarray:
    width, height = size
    x0, x1, y0, y1 = bounds
    x = (points[:, axes[0]] - x0) / (x1 - x0) * (width - 80) + 40
    y = height - 35 - (points[:, axes[1]] - y0) / (y1 - y0) * (height - 70)
    return np.c_[x, y].astype(np.int32)


def render(case: str) -> Path:
    data = np.load(HERE / "outputs" / f"{case}.npz")
    xyz = data["structure_nodes_xyz"]
    members = data["structure_members"]
    active = data["structure_member_active"]
    plastic = np.abs(data["structure_member_plastic_strain"])
    contact = data["structure_contact_force"]
    width, height = 1280, 620
    output = HERE / "outputs" / f"{case}-structure.mp4"
    process = subprocess.Popen([
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}",
        "-r", "24", "-i", "-", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ], stdin=subprocess.PIPE)
    assert process.stdin is not None
    bounds = (
        (float(xyz[..., 0].min()) - .5, float(xyz[..., 0].max()) + .5, float(xyz[..., 2].min()) - .2, float(xyz[..., 2].max()) + .3),
        (float(xyz[..., 1].min()) - .5, float(xyz[..., 1].max()) + .5, float(xyz[..., 2].min()) - .2, float(xyz[..., 2].max()) + .3),
    )
    for frame in range(len(xyz)):
        image = np.full((height, width, 3), (22, 25, 29), np.uint8)
        for panel, axes, bound in ((0, (0, 2), bounds[0]), (640, (1, 2), bounds[1])):
            uv = _view(xyz[frame], axes, bound, (640, height))
            uv[:, 0] += panel
            ground = int(_view(np.zeros((1, 3)), axes, bound, (640, height))[0, 1])
            cv2.line(image, (panel + 15, ground), (panel + 625, ground), (78, 84, 89), 2)
            for member, (a, b) in enumerate(members):
                if not active[frame, member]:
                    color = (45, 45, 225)
                else:
                    value = min(float(plastic[frame, member]) / 0.034, 1.0)
                    color = (int(215 * (1 - value)), int(190 * (1 - value)), 55 + int(200 * value))
                cv2.line(image, tuple(uv[a]), tuple(uv[b]), color, 2, cv2.LINE_AA)
            for node in range(len(uv)):
                radius = 3 + int(contact[frame, node] > 100.0)
                color = (48, 220, 255) if contact[frame, node] > 100.0 else (210, 215, 220)
                cv2.circle(image, tuple(uv[node]), radius, color, -1, cv2.LINE_AA)
        cv2.putText(image, f"{case}  {frame / 24:05.2f}s  frame {frame:03d}", (22, 32), 0, .72, (235, 236, 232), 1, cv2.LINE_AA)
        cv2.putText(image, "rear view / X-right Z-up", (22, 600), 0, .57, (183, 188, 191), 1, cv2.LINE_AA)
        cv2.putText(image, "side view / Y-forward Z-up", (662, 600), 0, .57, (183, 188, 191), 1, cv2.LINE_AA)
        process.stdin.write(image.tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    return output


if __name__ == "__main__":
    for name in ("nominal", "severe", "rollover"):
        print(render(name))

