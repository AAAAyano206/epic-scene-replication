"""Estimate horizontal image motion, not vehicle position or lane changes, over C's final half second."""

import json
from pathlib import Path

import cv2
import numpy as np

here = Path(__file__).resolve().parent
capture = cv2.VideoCapture(str(here / "outputs/c-26121403-6s.mp4"))
capture.set(cv2.CAP_PROP_POS_FRAMES, 131)
frames = []
for number in range(131, 144):
    ok, frame = capture.read()
    if not ok:
        raise RuntimeError(f"Cannot read frame {number}")
    frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
capture.release()
report = {"opencv": cv2.__version__, "numpy": np.__version__, "range": [131, 143]}
# Two fixed regions inside the car fronts on frame 131. Reject points with >1 px round-trip error.
for role, rect in [("black", [12, 330, 285, 516]), ("red", [560, 410, 720, 465])]:
    x1, y1, x2, y2 = rect
    mask = np.zeros_like(frames[0])
    mask[y1:y2, x1:x2] = 255
    points = cv2.goodFeaturesToTrack(frames[0], 100, 0.01, 7, mask=mask)
    data = []
    for i in range(12):
        pts, ok1, _ = cv2.calcOpticalFlowPyrLK(frames[i], frames[i + 1], points, None)
        back, ok2, _ = cv2.calcOpticalFlowPyrLK(frames[i + 1], frames[i], pts, None)
        valid = (
            (ok1[:, 0] == 1)
            & (ok2[:, 0] == 1)
            & (np.linalg.norm(back - points, axis=2)[:, 0] < 1)
        )
        if valid.sum() < 5:
            raise RuntimeError(f"Not enough tracked corners for {role}")
        dx = float(np.median((pts - points)[valid, 0, 0]))
        data.append(
            {"frame": 132 + i, "dx_px": round(dx, 2), "points": int(valid.sum())}
        )
        points = pts[valid]
    report[role] = {
        "rect": rect,
        "steps": data,
        "sum_dx_px": round(sum(it["dx_px"] for it in data), 2),
    }
print(json.dumps(report, indent=2))
(here / "logs/ending-motion.json").write_text(json.dumps(report, indent=2) + "\n")
