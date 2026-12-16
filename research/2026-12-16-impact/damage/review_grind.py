#!/usr/bin/env python3
"""Render full and selected-frame comparisons for the tunnel damage hold."""
import subprocess as sp
from pathlib import Path

import cv2
import numpy as np

cv2.setNumThreads(1)
HERE = Path(__file__).resolve().parent
paths = (HERE.parent / "outputs/grind.mp4", HERE / "grind-held.mp4")
caps = [cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1]) for path in paths]
command = [
    "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
    "-s", "1280x366", "-r", "12", "-i", "-", "-an", "-c:v", "libx264", "-threads", "2",
    "-filter_threads", "1", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
    "-movflags", "+faststart", str(HERE / "evidence/grind-compare-slow.mp4"),
]
enc = sp.Popen(command, stdin=sp.PIPE)
rows = []
for index in range(158):
    pair = []
    originals = []
    for cap, label in zip(caps, ("original", "damage held")):
        ok, frame = cap.read()
        assert ok
        originals.append(frame)
        view = cv2.resize(frame, (640, 366), interpolation=cv2.INTER_AREA)
        cv2.rectangle(view, (0, 0), (190, 33), (4, 4, 4), -1)
        cv2.putText(view, f"{label}  frame {index}", (7, 23), 0, 0.58, (0, 245, 255), 1, cv2.LINE_AA)
        pair.append(view)
    assert enc.stdin is not None
    enc.stdin.write(np.hstack(pair).tobytes())
    if index in (90, 98, 105, 112, 120, 130, 140, 150, 157):
        crops = []
        for frame, label in zip(originals, ("original", "held")):
            crop = cv2.resize(frame[260:510, 650:960], (496, 400), interpolation=cv2.INTER_LANCZOS4)
            cv2.putText(crop, f"{label} {index}", (6, 25), 0, 0.62, (0, 255, 255), 1, cv2.LINE_AA)
            crops.append(crop)
        rows.append(np.hstack(crops))
for cap in caps:
    cap.release()
assert enc.stdin is not None
enc.stdin.close()
assert enc.wait() == 0
assert cv2.imwrite(str(HERE / "evidence/grind-compare.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 94])
