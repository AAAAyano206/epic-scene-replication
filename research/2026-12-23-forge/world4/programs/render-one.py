#!/usr/bin/env python3
"""Render native 30 Hz depth from one complete Rebar forward replay.

Only the police/vault/tow/cable/contact state is replaced.  Camera code,
vehicle mesh, deformation, tyres, light response and photographic plate
sequence remain those of Rebar F, which makes the three replays comparable.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess as sp
from pathlib import Path
import sys

import numpy as np
import cv2 as cv


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
REBAR = ROOT / "research/2026-12-23-rebar/programs"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scale", choices=("090", "100", "110"), required=True)
    args = parser.parse_args()
    state_path = ROOT / f"research/2026-12-23-forge/substeps/evidence/forward-roof-{args.scale}.csv"
    contact_path = ROOT / f"research/2026-12-23-forge/substeps/evidence/contacts-roof-{args.scale}.csv"
    state = np.genfromtxt(state_path, delimiter=",", names=True).view(np.recarray)
    contact = np.genfromtxt(contact_path, delimiter=",", names=True).reshape(480, 4).view(np.recarray)
    assert len(state) == 480 and np.array_equal(state.tick, np.arange(480))

    sys.path.insert(0, str(REBAR))
    import props
    import render
    # Camera modules imported by render retain the published parent state.
    # Geometry and moving objects consume this replay's complete state.
    props.a = state
    props.p = contact
    render.a = state
    render.props.a = state
    render.props.p = contact

    stage = HERE / "controls"
    stage.mkdir(parents=True, exist_ok=True)
    output = stage / f"depth-{args.scale}.mp4"
    writer = sp.Popen([
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray",
        "-s", "1344x624", "-r", "30", "-i", "-", "-an", "-c:v", "libx264",
        "-preset", "fast", "-crf", "5", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ], stdin=sp.PIPE)
    scene = render.Scene("support", np.load(ROOT / "research/2026-12-23-rebar/evidence/light.npy"))
    rows = np.arange(624, dtype=np.float32)[:, None]
    background = np.repeat(130 - 124 * np.clip((rows - 624 * .38) / (624 * .62), 0, 1) ** 1.35, 1344, 1)
    masks, ids, hashes = [], [], set()
    for tick in range(480):
        _, geom = scene.frame(tick)
        if tick % 4:
            continue
        visible = geom[:, :, 3] > 0
        z = background.copy()
        z[visible] = geom[:, :, 2].astype(np.float32)[visible] * 65 / 255
        plane = np.rint(255 * np.clip((1 / np.maximum(z, .1) - 1 / 130) / (1 / 4 - 1 / 130), 0, 1) ** .64).astype(np.uint8)
        assert writer.stdin is not None
        writer.stdin.write(plane.tobytes())
        masks.append(visible)
        ids.append(geom[:, :, 0])
        hashes.add(hashlib.sha256(plane.tobytes()).hexdigest())
        if tick % 80 == 0:
            print(args.scale, tick, flush=True)
    assert writer.stdin is not None
    writer.stdin.close()
    assert writer.wait() == 0 and len(masks) == 120 and len(hashes) == 120
    np.savez_compressed(stage / f"geometry-{args.scale}.npz", visible=np.stack(masks), ids=np.stack(ids))
    camera_path = ROOT / "research/2026-12-23-rebar/evidence/camera.npz"
    report = {
        "scale": args.scale,
        "state": str(state_path.relative_to(ROOT)), "state_sha256": sha(state_path),
        "contacts": str(contact_path.relative_to(ROOT)), "contacts_sha256": sha(contact_path),
        "camera_source": "Rebar F parent camera, held fixed across 090/100/110",
        "camera_cache_sha256": sha(camera_path) if camera_path.exists() else None,
        "plate_source": "96 Málaga Extract 04 photographic time plates; registered fallback, not novel-view 3DGS",
        "render_variant": "support", "physics_ticks": 480, "physics_fps": 120,
        "depth_frames": 120, "depth_fps": 30, "sampling": "native tick 0,4,...,476; no temporal interpolation",
        "depth_sha256": sha(output), "unique_uncompressed_depth_frames": len(hashes),
        "background_depth": "analytic road/horizon prior; not measured street geometry",
    }
    (stage / f"render-{args.scale}.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
