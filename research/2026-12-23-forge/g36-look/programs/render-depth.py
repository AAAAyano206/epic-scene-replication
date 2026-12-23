#!/usr/bin/env python3
"""Render the G33 mechanical underbody into the original 30 Hz depth camera."""
from pathlib import Path
import hashlib
import json
import subprocess as sp
import sys

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
REBAR = ROOT / "research/2026-12-23-rebar/programs"
G33 = ROOT / "research/2026-12-23-forge/g33-parent/programs"


def condition_changes(output: Path) -> list[int]:
    """Count the pixels whose encoded depth differs from the published parent."""
    base = ROOT / "research/2026-12-23-forge/g30-local/inputs/base.mp4"
    streams = [cv.VideoCapture(str(path)) for path in (base, output)]
    assert all(stream.isOpened() and int(stream.get(cv.CAP_PROP_FRAME_COUNT)) == 129 for stream in streams)
    counts = []
    for _ in range(129):
        frames = [stream.read()[1] for stream in streams]
        counts.append(int(np.any(frames[0] != frames[1], axis=2).sum()))
    for stream in streams:
        stream.release()
    return counts


def main() -> None:
    sys.path.insert(0, str(REBAR))
    sys.path.insert(0, str(G33))
    import props
    import render
    import chassis

    props.cradle = chassis.assembly
    render.props.cradle = chassis.assembly
    cv.setNumThreads(1)
    output = HERE / "inputs" / "chassis-depth.mp4"
    output.parent.mkdir(parents=True, exist_ok=True)
    process = sp.Popen(
        [
            "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv444p",
            "-s", "832x480", "-r", "30", "-i", "-", "-an", "-c:v", "libx264",
            "-threads", "2", "-preset", "veryfast", "-qp", "0", "-g", "1",
            "-pix_fmt", "yuv444p", "-movflags", "+faststart", str(output),
        ],
        stdin=sp.PIPE,
    )
    scene = render.Scene("support", np.load(ROOT / "research/2026-12-23-rebar/evidence/light.npy"))
    rows = np.arange(624, dtype=np.float32)[:, None]
    background = np.repeat(130 - 124 * np.clip((rows - 624 * 0.38) / (624 * 0.62), 0, 1) ** 1.35, 1344, 1)
    chroma = bytes([128]) * (832 * 480 * 2)
    raw_hash = hashlib.sha256()
    frame_hashes = []
    data = b""
    for tick in range(480):
        if tick % 4:
            scene.car(tick)
            continue
        _, geometry = scene.frame(tick)
        visible = geometry[:, :, 3] > 0
        depth = background.copy()
        depth[visible] = geometry[:, :, 2].astype(np.float32)[visible] * 65 / 255
        inverse = np.rint(255 * np.clip((1 / np.maximum(depth, 0.1) - 1 / 130) / (1 / 4 - 1 / 130), 0, 1) ** 0.64).astype(np.uint8)
        small = cv.resize(inverse, (832, 386), interpolation=cv.INTER_AREA)
        luma = np.full((480, 832), 16, np.uint8)
        luma[47:433] = np.rint(16 + small.astype(np.float32) * (219 / 255)).astype(np.uint8)
        data = luma.tobytes() + chroma
        frame_hashes.append(hashlib.sha256(data).hexdigest())
        raw_hash.update(data)
        process.stdin.write(data)
    assert len(frame_hashes) == 120
    for _ in range(9):
        process.stdin.write(data)
        raw_hash.update(data)
    process.stdin.close()
    assert process.wait() == 0
    decoder = sp.Popen(["ffmpeg", "-v", "error", "-i", str(output), "-pix_fmt", "yuv444p", "-f", "rawvideo", "-"], stdout=sp.PIPE)
    decoded = hashlib.file_digest(decoder.stdout, "sha256").hexdigest()
    assert decoder.wait() == 0 and decoded == raw_hash.hexdigest()
    changes = condition_changes(output)
    report = {
        "condition_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "raw_sha256": raw_hash.hexdigest(),
        "frames": frame_hashes,
        "changed_depth_pixels": changes,
        "maximum_changed_depth_pixels": max(changes),
        "changed_depth_frames": sum(value > 0 for value in changes),
        "source": "G33 chassis.assembly installed as props.cradle before the Rebar visibility pass",
    }
    (HERE / "evidence").mkdir(exist_ok=True)
    (HERE / "evidence" / "depth.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["maximum_changed_depth_pixels"], report["condition_sha256"])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--audit-only":
        output = HERE / "inputs" / "chassis-depth.mp4"
        report = json.loads((HERE / "evidence" / "depth.json").read_text())
        changes = condition_changes(output)
        report.update(changed_depth_pixels=changes, maximum_changed_depth_pixels=max(changes), changed_depth_frames=sum(value > 0 for value in changes))
        report.pop("shader_marker_pixels", None)
        report.pop("visible_chassis_pixels", None)
        report.pop("maximum_visible_chassis_pixels", None)
        (HERE / "evidence" / "depth.json").write_text(json.dumps(report, indent=2) + "\n")
        print(max(changes), sum(value > 0 for value in changes))
    else:
        main()
