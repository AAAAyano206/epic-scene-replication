"""Rank image changes by temporal luma difference for manual cut review."""

import json
from pathlib import Path

import cv2
import numpy as np

d = Path(__file__).resolve().parents[2] / "research/2026-12-14-harbor-motion"
result = {}
for file in [
    "edit-6s",
    "select-6s",
    "edit-h3/h3-reference-6s",
    "direct-6s",
    "h3-anchors-6s",
    "h3-reference-6s",
    "incident-6s",
]:
    path = d / "outputs" / (file + ".mp4")
    if not path.is_file():
        continue
    cap = cv2.VideoCapture(str(path))
    last = None
    vals = []
    while True:
        ok, img = cap.read()
        if not ok:
            break
        if img.shape[0] == 768:
            img = img[6:-6]
        gray = cv2.cvtColor(
            cv2.resize(img, (192, 108), interpolation=cv2.INTER_AREA),
            cv2.COLOR_BGR2GRAY,
        )
        if last is not None:
            vals.append(round(float(np.mean(cv2.absdiff(gray, last))), 3))
        last = gray
    cap.release()
    assert len(vals) == 143
    ranked = sorted(enumerate(vals, start=1), key=lambda item: -item[1])[:10]
    result[file] = {
        "top_changes": ranked,
        "mean_luma_diff_over_32": [i for i, x in enumerate(vals, 1) if x > 32],
        "resolution": [192, 108],
        "median": float(np.median(vals)),
    }
    print(file, ranked[:7])
(d / "logs/cuts.json").write_text(json.dumps(result, indent=2) + "\n")
