#!/usr/bin/env python3
"""Re-extract depth, semantic IDs and vehicle parts with one sample per pixel."""

from __future__ import annotations

import json
import hashlib
import os
from pathlib import Path
import subprocess as sp
import sys
import time

import cv2 as cv
import numpy as np

scene_build = sys.modules.get("__main__")
if scene_build is None or not hasattr(scene_build, "prepare_project"):
    raise RuntimeError("run with: python render.py --controls")


SOURCE = Path(__file__).resolve().parent
HERE = Path(os.environ.get("AXLE_OUTPUT_DIR", SOURCE)).resolve()
ROOT = scene_build.ROOT
SCRATCH = Path(os.environ.get("AXLE_SCRATCH", ROOT / ".runtime/axle-structure")).resolve()
SILVER = ROOT / "research/2026-12-21-silverprint"
W, H = 1344, 624
HIT = 6433 * 5


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def depth_encoder(path: Path) -> sp.Popen:
    return sp.Popen([
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
        "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
        "-an", "-c:v", "libx264", "-threads", "1", "-preset", "veryfast",
        "-crf", "8", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path),
    ], stdin=sp.PIPE)


def main() -> None:
    started = time.monotonic()
    scene_build.prepare_runtime()
    project_root = scene_build.prepare_project()
    os.environ.update(
        RIVET_ASSETS=str(scene_build.coupling.RUNTIME / "assets-root"),
        TAURUS="1", BUCKLE="1",
    )
    sys.path.insert(0, str(scene_build.r.SOURCE_STAGE))
    import project
    project.D = project_root
    import fixtures
    import production

    def markers(items, tick):
        del items, tick
        for y in (12., 24., 36., 48., 60.):
            yield np.array([12.06, y, .492]), np.eye(3)

    fixtures.objects = markers
    dz = np.loadtxt(SILVER / "landing/dz.tsv", skiprows=1)[:, 1]
    original_init = production.init

    def corrected(*args, **kwargs):
        world, scene = original_init(*args, **kwargs)
        world["pos"][HIT:HIT + 480, 3, 2] += dz
        scene_build.delay_secondary_events(world["events"])
        return world, scene

    production.init = corrected
    from production import draw, init

    world, scene = init(samples=0)
    scene.mist.draw = lambda *args: None
    scene.record = True
    scene.has_bank = False
    output = depth_encoder(HERE / "depth.mp4")
    ids = np.lib.format.open_memmap(SCRATCH / "ids-one-sample.npy", "w+", np.uint8, (120, H, W))
    parts = np.lib.format.open_memmap(SCRATCH / "parts-one-sample.npy", "w+", np.uint8, (120, H, W))
    depth_stats = []
    try:
        for index, relative in enumerate(range(0, 480, 4)):
            physical = HIT + relative
            scene.prog["exportPass"] = 0
            scene.floor["exportPass"] = 0
            draw(world, scene, physical)
            raw = scene.render.read(components=1, attachment=-1, dtype="f4", alignment=1)
            zb = np.frombuffer(raw, np.float32).reshape(H, W)[::-1].copy()
            z = .10004 / (1.0004 - zb)
            dep = np.rint(255 * np.clip((1 / z - 1 / 130) / (1 / 4 - 1 / 130), 0, 1) ** .64).astype(np.uint8)
            output.stdin.write(dep.tobytes())

            scene.record = False
            scene.prog["exportPass"] = 1
            scene.floor["exportPass"] = 1
            semantic = draw(world, scene, physical)[:, :, 2]
            semantic[zb == 1] = 0
            if semantic.max() > 12:
                raise AssertionError((relative, np.unique(semantic)))
            ids[index] = semantic

            scene.prog["exportPass"] = 2
            scene.floor["exportPass"] = 2
            part = draw(world, scene, physical)[:, :, 2]
            part[semantic != 4] = 0
            if part.max() > 5:
                raise AssertionError((relative, np.unique(part)))
            parts[index] = part
            scene.record = True
            if index in (0, 60, 119):
                depth_stats.append({
                    "frame": index,
                    "physics_frame": relative,
                    "depth_min_m": float(z.min()),
                    "depth_max_finite_m": float(z[zb < 1].max()),
                    "depth_levels": int(np.unique(dep).size),
                    "semantic_ids": np.unique(semantic).tolist(),
                    "part_ids": np.unique(part).tolist(),
                })
            if index % 20 == 0:
                print(f"control {index:03d}/120", flush=True)
    finally:
        output.stdin.close()
        code = output.wait()
        if code:
            raise RuntimeError(code)
    ids.flush()
    parts.flush()
    np.savez_compressed(HERE / "ids.npz", ids=ids)
    np.savez_compressed(
        HERE / "parts.npz", parts=parts,
        names=np.asarray(("background", "tyre", "wheel_rim", "underbody", "glass", "body_shell")),
    )
    summary = {
        "schema": "axle-single-sample-controls-v1",
        "shape": [120, H, W],
        "fps": 30,
        "physics_frames": "0,4,...,476",
        "depth_samples": depth_stats,
        "semantic_ids_all": np.unique(ids).tolist(),
        "part_ids_all": np.unique(parts).tolist(),
        "cable_pixels": int(np.count_nonzero(ids == 9)),
        "curb_pixels": int(np.count_nonzero(ids == 8)),
        "part_counts": np.bincount(np.asarray(parts).ravel(), minlength=6).tolist(),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "renderer": scene.ctx.info.get("GL_RENDERER", "unknown"),
    }
    (HERE / "controls.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    render_path = HERE / "render.json"
    render_report = json.loads(render_path.read_text()) if render_path.exists() else {
        "schema": "axle-contact-controls-before-colour-render-v1", "sha256": {}
    }
    render_report["part_pixel_counts"] = summary["part_counts"]
    render_report["control_extraction"] = "single sample per pixel; physical frames 0,4,...,476"
    render_report["sha256"].update({
        name: sha256(HERE / name) for name in ("depth.mp4", "ids.npz", "parts.npz")
    })
    render_path.write_text(json.dumps(render_report, ensure_ascii=False, indent=2) + "\n")
    del ids, parts
    (SCRATCH / "ids-one-sample.npy").unlink()
    (SCRATCH / "parts-one-sample.npy").unlink()
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
