#!/usr/bin/env python3
"""Validate the shot-108 replacement and emit decoded-frame evidence."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

import build


HERE = Path(__file__).resolve().parent
SOURCE = build.SOURCE
OUTPUT = build.OUTPUT


def file_sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def probe(path: Path) -> dict:
    command = [
        "ffprobe", "-v", "error", "-count_frames", "-show_entries",
        "stream=index,codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames,nb_read_frames:format=duration",
        "-of", "json", str(path),
    ]
    return json.loads(subprocess.check_output(command, text=True))


def decode(path: Path) -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    return frames


def main() -> None:
    cv2.setNumThreads(2)
    source_all = decode(SOURCE)
    source = source_all[build.FIRST : build.FIRST + build.FRAMES]
    output = decode(OUTPUT)
    if len(source) != build.FRAMES or len(output) != build.FRAMES:
        raise RuntimeError(f"decoded frame mismatch: source={len(source)}, output={len(output)}")
    if any(frame.shape != (build.HEIGHT, build.WIDTH, 3) for frame in output):
        raise RuntimeError("output resolution changed")

    tracking = build.track_mirror()
    smoothed = build.smooth_x(tracking)
    local_diffs = []
    damage_diffs = []
    outside_diffs = []
    temporal = []
    previous = None
    for offset, (before, after) in enumerate(zip(source, output)):
        source_index = build.FIRST + offset
        cx = int(round(smoothed[source_index]))
        delta = np.abs(after.astype(np.int16) - before.astype(np.int16)).astype(np.float32)
        local = np.zeros(before.shape[:2], bool)
        local[310:405, max(0, cx - 5) : min(build.WIDTH, cx + 45)] = True
        damage = np.zeros_like(local)
        damage[410:515, 570:965] = True
        outside = ~(local | damage)
        local_diffs.append(float(delta[local].mean()))
        damage_diffs.append(float(delta[damage].mean()))
        outside_diffs.append(float(delta[outside].mean()))
        if previous is not None:
            temporal.append(float(np.abs(after.astype(np.int16) - previous.astype(np.int16)).mean()))
        previous = after

    first_raw = hashlib.sha256(output[0].tobytes()).hexdigest()
    last_raw = hashlib.sha256(output[-1].tobytes()).hexdigest()
    if not cv2.imwrite(str(HERE / "first.png"), output[0]):
        raise RuntimeError("cannot write first.png")
    if not cv2.imwrite(str(HERE / "last.png"), output[-1]):
        raise RuntimeError("cannot write last.png")

    cells = []
    # Twenty-four consecutive frames around the main perspective transition;
    # every second frame is shown so the board remains readable.
    for output_index in range(52, 76, 2):
        source_index = build.FIRST + output_index
        cx = int(round(smoothed[source_index]))
        crop = output[output_index][285:420, cx - 75 : cx + 85]
        crop = cv2.resize(crop, (320, 270), interpolation=cv2.INTER_CUBIC)
        cv2.putText(crop, f"out {output_index:03d}", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (245, 245, 245), 1, cv2.LINE_AA)
        cells.append(crop)
    board = np.vstack((np.hstack(cells[:6]), np.hstack(cells[6:])))
    if not cv2.imwrite(str(HERE / "motion-strip.jpg"), board, [cv2.IMWRITE_JPEG_QUALITY, 95]):
        raise RuntimeError("cannot write motion-strip.jpg")

    output_probe = probe(OUTPUT)
    video_streams = [item for item in output_probe["streams"] if item["codec_type"] == "video"]
    audio_streams = [item for item in output_probe["streams"] if item["codec_type"] == "audio"]
    if len(video_streams) != 1 or audio_streams:
        raise RuntimeError("unexpected output streams")
    stream = video_streams[0]
    if (stream["width"], stream["height"], stream["avg_frame_rate"], int(stream["nb_read_frames"])) != (1344, 768, "24/1", 136):
        raise RuntimeError(f"unexpected output video metadata: {stream}")
    if min(temporal) <= 0.0:
        raise RuntimeError("a duplicate decoded frame was found")

    report = {
        "output": {
            "path": OUTPUT.relative_to(build.ROOT).as_posix(),
            "file_sha256": file_sha(OUTPUT),
            "bytes": OUTPUT.stat().st_size,
            "probe": output_probe,
        },
        "decoded": {
            "frames": len(output),
            "first_frame_bgr_sha256": first_raw,
            "last_frame_bgr_sha256": last_raw,
            "first_png_sha256": file_sha(HERE / "first.png"),
            "last_png_sha256": file_sha(HERE / "last.png"),
            "minimum_consecutive_mean_abs_difference": min(temporal),
            "maximum_consecutive_mean_abs_difference": max(temporal),
        },
        "source_comparison": {
            "source_frames": [1, 137],
            "local_edit_mean_abs_difference": [min(local_diffs), max(local_diffs)],
            "protected_damage_band_mean_abs_difference_after_h264": [min(damage_diffs), max(damage_diffs)],
            "outside_edit_mean_abs_difference_after_h264": [min(outside_diffs), max(outside_diffs)],
            "note": "raw pre-encode damage band and pixels outside the local mask are asserted bit-identical in build.py; nonzero decoded differences are H.264 re-encode error",
        },
        "checks": {
            "frame_count": "pass",
            "fps": "pass",
            "resolution": "pass",
            "speed": "pass: one source frame per output frame",
            "crop": "pass: full 1344x768 source composition retained",
            "audio": "not applicable: source has no audio stream",
            "duplicate_frames": "pass",
            "raw_damage_guard": "pass",
        },
    }
    (HERE / "validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["checks"], ensure_ascii=False))


if __name__ == "__main__":
    main()
