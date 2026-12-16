#!/usr/bin/env python3
"""Build full-duration visual evidence for the damage hold."""
from __future__ import annotations

import json
import subprocess as sp
from pathlib import Path

import cv2
import numpy as np

cv2.setNumThreads(1)
HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent / "outputs/quay.mp4"
HELD = HERE / "quay-held.mp4"
EVIDENCE = HERE / "evidence"


def capture(path: Path) -> cv2.VideoCapture:
    result = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    assert result.isOpened(), path
    return result


def labelled(frame: np.ndarray, text: str) -> np.ndarray:
    result = cv2.resize(frame, (640, 366), interpolation=cv2.INTER_AREA)
    cv2.rectangle(result, (0, 0), (196, 34), (8, 8, 8), -1)
    cv2.putText(result, text, (9, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.61, (40, 235, 250), 1, cv2.LINE_AA)
    return result


def main() -> None:
    EVIDENCE.mkdir(exist_ok=True)
    original, held = capture(ORIGINAL), capture(HELD)
    frames = int(original.get(cv2.CAP_PROP_FRAME_COUNT))
    assert frames == int(held.get(cv2.CAP_PROP_FRAME_COUNT)) == 158
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
        "-pix_fmt", "bgr24", "-s", "1280x366", "-r", "12", "-i", "-", "-an",
        "-c:v", "libx264", "-threads", "2", "-filter_threads", "1", "-preset", "fast",
        "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(EVIDENCE / "compare-slow.mp4"),
    ]
    encoder = sp.Popen(command, stdin=sp.PIPE)
    selected = {0, 40, 50, 60, 80, 100, 120, 140, 157}
    rows = []
    for index in range(frames):
        ok_a, a = original.read()
        ok_b, b = held.read()
        assert ok_a and ok_b
        pair = np.hstack((labelled(a, f"original  frame {index}"), labelled(b, f"damage held  frame {index}")))
        assert encoder.stdin is not None
        encoder.stdin.write(pair.tobytes())
        if index in selected:
            crop_a = cv2.resize(a[300:545, 530:1120], (590, 245), interpolation=cv2.INTER_LANCZOS4)
            crop_b = cv2.resize(b[300:545, 530:1120], (590, 245), interpolation=cv2.INTER_LANCZOS4)
            cv2.putText(crop_a, f"original {index}", (5, 22), 0, 0.56, (0, 255, 255), 1, cv2.LINE_AA)
            cv2.putText(crop_b, f"held {index}", (5, 22), 0, 0.56, (0, 255, 255), 1, cv2.LINE_AA)
            rows.append(np.hstack((crop_a, crop_b)))
    original.release()
    held.release()
    assert encoder.stdin is not None
    encoder.stdin.close()
    assert encoder.wait() == 0
    assert cv2.imwrite(str(EVIDENCE / "compare.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 94])

    tracking = json.loads((HERE / "tracking.json").read_text())
    active = [row["active_pixels"] for row in tracking["frames"] if row["frame"] >= 54]
    centroids = [row["alpha_centroid"] for row in tracking["frames"] if row["alpha_centroid"]]
    jumps = [float(np.linalg.norm(np.subtract(b, a))) for a, b in zip(centroids, centroids[1:])]
    (EVIDENCE / "metrics.json").write_text(json.dumps({
        "frames_compared": frames,
        "comparison_fps": 12,
        "active_pixels_after_takeover": {"minimum": min(active), "maximum": max(active)},
        "maximum_mask_centroid_step_pixels": round(max(jumps), 4),
        "comparison_video": "compare-slow.mp4",
        "comparison_board": "compare.jpg",
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
