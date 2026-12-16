#!/usr/bin/env python3
"""Compare the original, rejected hold and corrected side-only projection."""
import subprocess as sp
from pathlib import Path

import cv2
import numpy as np

cv2.setNumThreads(1)
HERE = Path(__file__).resolve().parent
paths = (HERE.parent / "outputs/grind.mp4", HERE / "grind-held.mp4", HERE / "grind-corrected.mp4")
caps = [cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1]) for path in paths]
rows = []
for index in (98, 105, 120, 126, 129, 140, 154, 157):
    views = []
    for cap, label in zip(caps, ("original", "rejected", "corrected")):
        cap.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, frame = cap.read()
        assert ok
        crop = cv2.resize(frame[270:500, 670:1000], (462, 322), interpolation=cv2.INTER_LANCZOS4)
        cv2.rectangle(crop, (0, 0), (152, 27), (2, 2, 2), -1)
        cv2.putText(crop, f"{label} {index}", (5, 20), 0, 0.53, (0, 255, 255), 1, cv2.LINE_AA)
        views.append(crop)
    rows.append(np.hstack(views))
for cap in caps:
    cap.release()
assert cv2.imwrite(str(HERE / "evidence/grind-corrected.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 94])
