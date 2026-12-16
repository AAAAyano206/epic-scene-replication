"""Rasterize one trajectory view, then encode measured DLSS and bilinear controls."""

from __future__ import annotations

import json
import os
import subprocess as sp
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(Path(__file__).parent), str(ROOT / "skills/vehicle-splats"), str(ROOT / "skills/splat-dlss")]
import world

sys.modules["geometry"] = SimpleNamespace(BREAKWATER_CUTS=[0], ARCADE_CUTS=[])
import input as temporal

temporal.CUTS = [0, 158]
cv2.setNumThreads(1)
WIDTH, HEIGHT = 768, 432
OUT_WIDTH, OUT_HEIGHT = 1152, 648


def write(item: tuple[str, int]) -> tuple[int, dict]:
    view, i = item
    folder = Path(view)
    _, cam, ww, hh, vertices, old, previous, reset = world.scene(i, view)
    ratio = WIDTH / ww
    rgb, depth, motion, missing = temporal.temporal(
        vertices, old, temporal.scale(cam, ratio), temporal.scale(previous, ratio),
        WIDTH, HEIGHT, temporal.jitter(i), reset,
    )
    assert np.isfinite(rgb).all() and np.isfinite(depth).all() and np.isfinite(motion).all()
    assert float(np.max(np.abs(motion))) < 65504.0
    stem = folder / f"{i:03d}"
    rgba = np.ones((HEIGHT, WIDTH, 4), "<f2")
    rgba[:, :, :3] = rgb
    rgba.tofile(stem.with_suffix(".rgba"))
    depth.astype("<f4").tofile(stem.with_suffix(".depth"))
    motion.astype("<f2").tofile(stem.with_suffix(".mv"))
    temporal.to_png(stem.with_suffix(".png"), rgb)
    state = world._state(i)
    state.update({
        "view": view,
        "missing_pixels": missing,
        "motion_max": float(np.linalg.norm(motion, axis=2).max()),
        "motion_pixels": int((np.linalg.norm(motion, axis=2) > 0.05).sum()),
        "depth_min": float(depth.min()),
        "depth_max": float(depth.max()),
        "gaussians": len(vertices),
    })
    stem.with_suffix(".json").write_text(json.dumps(state) + "\n")
    return i, state


def paint(view: str) -> None:
    folder = Path(view)
    folder.mkdir(exist_ok=False)
    temporal.write_manifest(folder, list(range(158)))
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows = [row for _, row in pool.map(write, [(view, i) for i in range(158)])]
    (folder / "metrics.json").write_text(json.dumps(rows, indent=2) + "\n")


def encode(view: str) -> None:
    folder = Path(view)
    ffmpeg = os.environ.get("FFMPEG", "ffmpeg")

    def encoder(path: Path):
        return sp.Popen([
            ffmpeg, "-v", "error", "-y", "-f", "rawvideo", "-s", f"{OUT_WIDTH}x{OUT_HEIGHT}",
            "-r", "24", "-pix_fmt", "bgr24", "-i", "-", "-c:v", "libx264", "-crf", "17",
            "-preset", "veryfast", "-threads", "2", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path),
        ], stdin=sp.PIPE)

    bilinear = encoder(Path(f"{view}-bilinear.mp4"))
    dlss = encoder(Path(f"{view}-dlss.mp4"))
    for i in range(158):
        stem = folder / f"{i:03d}"
        output = np.fromfile(stem.with_suffix(".out"), "<f2").reshape(OUT_HEIGHT, OUT_WIDTH, 4)
        assert np.isfinite(output).all()
        clean = (output[:, :, 2::-1].astype("f").clip(0, 1) * 255 + 0.5).astype("uint8")
        source = cv2.resize(cv2.imread(str(stem.with_suffix(".png"))), (OUT_WIDTH, OUT_HEIGHT), interpolation=cv2.INTER_LINEAR)
        bilinear.stdin.write(source.tobytes())
        dlss.stdin.write(clean.tobytes())
        if i in (0, 18, 36, 54, 72, 90, 110, 132, 157):
            cv2.imwrite(f"{view}-dlss-{i:03d}.png", clean)
    for process in (bilinear, dlss):
        process.stdin.close()
        assert process.wait() == 0


if __name__ == "__main__":
    command, view = sys.argv[1:3]
    if command == "paint":
        paint(view)
    else:
        encode(view)

