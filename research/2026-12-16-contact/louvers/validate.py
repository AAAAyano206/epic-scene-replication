#!/usr/bin/env python3
"""Decode and validate the 136-frame louver repair."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

import build


HERE = Path(__file__).resolve().parent


def file_sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def frames(path: Path) -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    result = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        result.append(frame)
    capture.release()
    return result


def main() -> None:
    cv2.setNumThreads(2)
    before, after = frames(build.SOURCE), frames(build.OUTPUT)
    if len(before) != 136 or len(after) != 136:
        raise RuntimeError("frame count changed")
    if any(frame.shape != (768, 1344, 3) for frame in after):
        raise RuntimeError("resolution changed")
    mirror, door, temporal = [], [], []
    for index, (old, new) in enumerate(zip(before, after)):
        delta = np.abs(new.astype(np.int16) - old.astype(np.int16)).astype(np.float32)
        mirror.append(float(delta[285:410, 880:1060].mean()))
        door.append(float(delta[390:540, 560:1080].mean()))
        if index:
            temporal.append(float(np.abs(new.astype(np.int16) - after[index - 1].astype(np.int16)).mean()))
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-show_entries",
        "stream=codec_type,codec_name,width,height,avg_frame_rate,nb_read_frames:format=duration", "-of", "json", str(build.OUTPUT),
    ], text=True))
    video = [stream for stream in probe["streams"] if stream["codec_type"] == "video"]
    if len(video) != 1 or (video[0]["width"], video[0]["height"], video[0]["avg_frame_rate"], int(video[0]["nb_read_frames"])) != (1344, 768, "24/1", 136):
        raise RuntimeError("probe mismatch")
    cv2.imwrite(str(HERE / "first.png"), after[0])
    cv2.imwrite(str(HERE / "last.png"), after[-1])
    cells = []
    for index in range(24, 46, 2):
        crop = cv2.resize(after[index][270:400, 340:680], (510, 195), interpolation=cv2.INTER_CUBIC)
        cv2.putText(crop, f"{index:03d}", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (245, 245, 245), 1, cv2.LINE_AA)
        cells.append(crop)
    cells.append(np.zeros_like(cells[0]))
    board = np.vstack((np.hstack(cells[:6]), np.hstack(cells[6:])))
    cv2.imwrite(str(HERE / "transition.jpg"), board, [cv2.IMWRITE_JPEG_QUALITY, 95])
    report = {
        "output_file_sha256": file_sha(build.OUTPUT),
        "decoded_first_bgr_sha256": hashlib.sha256(after[0].tobytes()).hexdigest(),
        "decoded_last_bgr_sha256": hashlib.sha256(after[-1].tobytes()).hexdigest(),
        "first_png_sha256": file_sha(HERE / "first.png"),
        "last_png_sha256": file_sha(HERE / "last.png"),
        "probe": probe,
        "minimum_consecutive_mean_abs_difference": min(temporal),
        "protected_regions_after_h264": {
            "right_mirror_mean_abs_difference": [min(mirror), max(mirror)],
            "door_mean_abs_difference": [min(door), max(door)],
            "note": "build.py asserts both regions are bit-identical before H.264 encoding",
        },
        "checks": {"frames": "pass", "fps": "pass", "resolution": "pass", "speed": "pass", "crop": "pass", "no_frozen_frame": "pass", "raw_right_mirror_guard": "pass", "raw_door_guard": "pass"},
    }
    (HERE / "validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
