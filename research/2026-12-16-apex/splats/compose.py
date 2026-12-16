"""Compose shared-world overhead and oblique views with contact measurements."""

from __future__ import annotations

import json
import subprocess as sp
from pathlib import Path

import cv2
import numpy as np

import world


HERE = Path(__file__).resolve().parent


def encode(path: Path, fps: int) -> sp.Popen:
    return sp.Popen(
        [
            "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
            "-s", f"{world.WIDTH * 2}x{world.HEIGHT}", "-r", str(fps), "-i", "-",
            "-an", "-c:v", "libx264", "-crf", "17", "-preset", "veryfast",
            "-threads", "2", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path),
        ],
        stdin=sp.PIPE,
    )


def main() -> None:
    measurements = json.loads((HERE / "measurement.json").read_text())
    overhead = cv2.VideoCapture(str(HERE / "overhead-96hz.mp4"), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    oblique = cv2.VideoCapture(str(HERE / "oblique-96hz.mp4"), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    count = len(world.FRAMES)
    if any(int(c.get(cv2.CAP_PROP_FRAME_COUNT)) != count for c in (overhead, oblique)):
        raise RuntimeError("view frame count mismatch")
    realtime = encode(HERE / "contact-diagnostic-96hz.mp4", 96)
    half_speed = encode(HERE / "contact-diagnostic-48fps.mp4", 48)
    review = []
    active = [index for index, frame in enumerate(world.FRAMES) if frame["contact"]["active"]]
    picks = {0, active[0], active[len(active) // 2], active[-1], count - 1}
    for index, (frame, measure) in enumerate(zip(world.FRAMES, measurements["frames"])):
        ok_a, a = overhead.read()
        ok_b, b = oblique.read()
        if not ok_a or not ok_b:
            raise RuntimeError(f"view ended at frame {index}")
        image = np.hstack((a, b))
        active_contact = frame["contact"]["active"]
        colour = (60, 75, 244) if active_contact else (80, 220, 105)
        cv2.rectangle(image, (0, 0), (image.shape[1], 38), (12, 15, 19), -1)
        cv2.putText(image, "OVERHEAD / calibrated Gaussian exterior", (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (242, 242, 242), 1, cv2.LINE_AA)
        cv2.putText(image, "OBLIQUE / same 96 Hz state", (world.WIDTH + 12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (242, 242, 242), 1, cv2.LINE_AA)
        gap = measure["gaussian_visible_gap_m"]
        gap_text = "n/a" if gap is None else f"{gap * 1000:+.1f} mm"
        label = f"96Hz s{frame['source_index']:03d}  t={frame['time_s']:.4f}s  {'CONTACT' if active_contact else 'CLEAR'}  visible gap {gap_text}"
        cv2.rectangle(image, (8, image.shape[0] - 36), (700, image.shape[0] - 5), (12, 15, 19), -1)
        cv2.putText(image, label, (18, image.shape[0] - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.49, colour, 1, cv2.LINE_AA)
        for process in (realtime, half_speed):
            if process.stdin is None:
                raise RuntimeError("encoder stdin unavailable")
            process.stdin.write(image.tobytes())
        if index in picks:
            review.append(image.copy())
    for capture in (overhead, oblique):
        if capture.read()[0]:
            raise RuntimeError("extra view frame")
        capture.release()
    for process in (realtime, half_speed):
        if process.stdin is None:
            raise RuntimeError("encoder stdin unavailable")
        process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError("composition encoder failed")
    thumbs = [cv2.resize(image, (960, 270), interpolation=cv2.INTER_AREA) for image in review]
    board = np.vstack(thumbs)
    cv2.imwrite(str(HERE / "review.jpg"), board, [cv2.IMWRITE_JPEG_QUALITY, 94])


if __name__ == "__main__":
    main()
