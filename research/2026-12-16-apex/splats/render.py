"""Rasterize two continuous local 3DGS views at the native 96 Hz sample rate."""

from __future__ import annotations

import json
import subprocess as sp
import time
from pathlib import Path

import cv2
import numpy as np

from field import bgr, draw
import world


HERE = Path(__file__).resolve().parent


def encoder(path: Path, fps: int = 96) -> sp.Popen:
    return sp.Popen(
        [
            "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
            "-s", f"{world.WIDTH}x{world.HEIGHT}", "-r", str(fps), "-i", "-",
            "-an", "-c:v", "libx264", "-crf", "17", "-preset", "veryfast",
            "-threads", "2", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path),
        ],
        stdin=sp.PIPE,
    )


def main() -> None:
    cv2.setNumThreads(2)
    start = time.perf_counter()
    processes = {view: encoder(HERE / f"{view}-96hz.mp4") for view in ("overhead", "oblique")}
    records = []
    picks = {0, len(world.FRAMES) - 1}
    active = [index for index, frame in enumerate(world.FRAMES) if frame["contact"]["active"]]
    picks.update((active[0], active[-1]))
    for index, frame in enumerate(world.FRAMES):
        row = {"window_index": index, "source_index": frame["source_index"], "views": {}}
        for view, process in processes.items():
            vertices, cam = world.scene(index, view)
            output = draw(vertices, world.WIDTH, world.HEIGHT, cam)
            image = bgr(output)
            if process.stdin is None:
                raise RuntimeError("encoder stdin unavailable")
            process.stdin.write(image.tobytes())
            opacity = output[:, :, 3]
            row["views"][view] = {
                "gaussians": len(vertices),
                "covered_pixels": int((opacity > 0.02).sum()),
                "opacity_max": round(float(opacity.max()), 6),
            }
            if index in picks:
                cv2.imwrite(str(HERE / f"{view}-{index:03d}.jpg"), image, [cv2.IMWRITE_JPEG_QUALITY, 94])
        records.append(row)
        if index % 16 == 0:
            print(f"{index + 1}/{len(world.FRAMES)}", flush=True)
    for process in processes.values():
        if process.stdin is None:
            raise RuntimeError("encoder stdin unavailable")
        process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError("ffmpeg encode failed")
    payload = {
        "frames": len(world.FRAMES),
        "sampling_hz": 96,
        "size": [world.WIDTH, world.HEIGHT],
        "views": ["overhead", "oblique"],
        "elapsed_s": round(time.perf_counter() - start, 3),
        "records": records,
    }
    (HERE / "render.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps({"frames": payload["frames"], "elapsed_s": payload["elapsed_s"]}))


if __name__ == "__main__":
    main()
