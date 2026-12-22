#!/usr/bin/env python3
"""Export 30 Hz depth, semantic objects and police-part IDs from Bearing."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess as sp
import sys
import time

import numpy as np


scene_build = sys.modules["__main__"]
HERE = Path(__file__).resolve().parent
RUNTIME = HERE.parents[2] / ".runtime/bearing-motion"
HIT = 6433 * 5


def main() -> None:
    started = time.monotonic()
    scene_build.prepare_runtime()
    project_root = scene_build.prepare_project()
    os.environ.update(RIVET_ASSETS=str(scene_build.coupling.RUNTIME / "assets-root"), TAURUS="1", BUCKLE="1")
    sys.path.insert(0, str(scene_build.r.SOURCE_STAGE))
    import project
    project.D = project_root
    import fixtures
    import production

    def markers(items, tick):
        del items, tick
        for y in (12.0, 24.0, 36.0, 48.0, 60.0):
            yield np.array([12.06, y, 0.492]), np.eye(3)

    fixtures.objects = markers
    original_init = production.init
    production.init = lambda *args, **kwargs: scene_build.corrected_world(original_init, *args, **kwargs)
    from production import draw, init

    world, scene = init(samples=0)
    scene.mist.draw = lambda *args: None
    scene.record = True
    scene.has_bank = False
    encoder = sp.Popen([
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray",
        "-s", "1344x624", "-r", "30", "-i", "-", "-an", "-c:v", "libx264",
        "-threads", "1", "-preset", "veryfast", "-crf", "8", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(HERE / "depth.mp4"),
    ], stdin=sp.PIPE)
    ids = np.empty((120, 624, 1344), np.uint8)
    parts = np.empty_like(ids)
    for index, relative in enumerate(range(0, 480, 4)):
        physical = HIT + relative
        scene.prog["exportPass"] = scene.floor["exportPass"] = 0
        draw(world, scene, physical)
        raw = scene.render.read(components=1, attachment=-1, dtype="f4", alignment=1)
        depth_buffer = np.frombuffer(raw, np.float32).reshape(624, 1344)[::-1].copy()
        metres = 0.10004 / (1.0004 - depth_buffer)
        depth = np.rint(
            255 * np.clip((1 / metres - 1 / 130) / (1 / 4 - 1 / 130), 0, 1) ** 0.64
        ).astype(np.uint8)
        encoder.stdin.write(depth.tobytes())
        scene.record = False
        scene.prog["exportPass"] = scene.floor["exportPass"] = 1
        semantic = draw(world, scene, physical)[:, :, 2]
        semantic[depth_buffer == 1] = 0
        ids[index] = semantic
        scene.prog["exportPass"] = scene.floor["exportPass"] = 2
        part = draw(world, scene, physical)[:, :, 2]
        part[semantic != 4] = 0
        parts[index] = part
        scene.record = True
        if index % 20 == 0:
            print(f"control {index:03d}/120", flush=True)
    encoder.stdin.close()
    if encoder.wait():
        raise RuntimeError("depth encoder failed")
    np.savez_compressed(HERE / "ids.npz", ids=ids)
    np.savez_compressed(
        HERE / "parts.npz", parts=parts,
        names=np.asarray(("background", "tyre", "wheel_rim", "underbody", "glass", "body_shell")),
    )
    report = {
        "schema": "bearing-two-way-controls-v1",
        "shape": list(ids.shape),
        "fps": 30,
        "physics_frames": "0,4,...,476",
        "semantic_ids": np.unique(ids).tolist(),
        "part_ids": np.unique(parts).tolist(),
        "cable_pixels": int(np.count_nonzero(ids == 9)),
        "curb_pixels": int(np.count_nonzero(ids == 8)),
        "part_counts": np.bincount(parts.ravel(), minlength=6).tolist(),
        "event_frame": json.loads((HERE / "solve.json").read_text())["secondary_glass_event_frame_for_render"],
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "renderer": scene.ctx.info.get("GL_RENDERER", "unknown"),
    }
    (HERE / "controls.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
