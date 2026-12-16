#!/usr/bin/env python3
"""Produce full-duration and selected-frame mirror comparisons."""
import subprocess as sp
from pathlib import Path

import cv2
import numpy as np

cv2.setNumThreads(1)
HERE = Path(__file__).resolve().parent
paths = (HERE.parent / "outputs/divide.mp4", HERE / "divide-held.mp4")
caps = [cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1]) for path in paths]
command = [
    "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
    "-s", "1280x366", "-r", "12", "-i", "-", "-an", "-c:v", "libx264", "-threads", "2",
    "-filter_threads", "1", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
    "-movflags", "+faststart", str(HERE / "evidence/compare-slow.mp4"),
]
encoder = sp.Popen(command, stdin=sp.PIPE)
rows = []
for index in range(158):
    originals, pair = [], []
    for cap, label in zip(caps, ("original", "mirror held")):
        ok, frame = cap.read()
        assert ok
        originals.append(frame)
        view = cv2.resize(frame, (640, 366), interpolation=cv2.INTER_AREA)
        cv2.rectangle(view, (0, 0), (185, 32), (4, 4, 4), -1)
        cv2.putText(view, f"{label} {index}", (7, 23), 0, 0.58, (0, 255, 255), 1, cv2.LINE_AA)
        pair.append(view)
    assert encoder.stdin is not None
    encoder.stdin.write(np.hstack(pair).tobytes())
    if index in (88, 96, 112, 128, 136, 140, 144, 147, 152, 157):
        crops = []
        for frame, label in zip(originals, ("original", "held")):
            crop = cv2.resize(frame[220:550, 800:1220], (588, 462), interpolation=cv2.INTER_LANCZOS4)
            cv2.putText(crop, f"{label} {index}", (7, 27), 0, 0.66, (0, 255, 255), 1, cv2.LINE_AA)
            crops.append(crop)
        rows.append(np.hstack(crops))
for cap in caps:
    cap.release()
assert encoder.stdin is not None
encoder.stdin.close()
assert encoder.wait() == 0
assert cv2.imwrite(str(HERE / "evidence/compare.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 94])
