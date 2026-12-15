"""Red-paint visibility warning on the three one-shot variants. No identity claims."""

import json
from pathlib import Path

import cv2
import numpy as np

folder = Path(__file__).resolve().parents[2] / "research/2026-12-14-harbor-motion"
out = {
    "rule": "After letterbox exclusion, largest connected red-paint area in central road band, fraction of full 960x540 image. A visual warning, not tracking IDs."
}
for file in ["direct-6s", "h3-anchors-6s", "h3-reference-6s"]:
    stream = cv2.VideoCapture(str(folder / "outputs" / (file + ".mp4")))
    points = []
    while True:
        ok, img = stream.read()
        if not ok:
            break
        if img.shape[:2] == (768, 1344):
            img = img[6:-6]
        h, w = img.shape[:2]
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        hue, sat, val = cv2.split(hsv)
        mask = (((hue > 169) | (hue < 5)) & (sat > 134) & (val > 54)).astype("uint8")
        mask[: int(h * 0.235)] = 0
        mask[int(h * 0.795) :] = 0
        mask[:, int(w * 0.79) :] = 0
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), "uint8"))
        _, labels, stats, centres = cv2.connectedComponentsWithStats(mask, 8)
        i = max(range(1, len(stats)), key=lambda j: stats[j, 4], default=0)
        if i:
            area = int(stats[i, 4] * 960 * 540 / (w * h))
            points.append(
                [area, round(centres[i, 0] / w, 4), round(centres[i, 1] / h, 4)]
            )
        else:
            points.append([0, None, None])
    stream.release()
    assert len(points) == 144
    warning = [i for i, (a, x, y) in enumerate(points) if a < 85 or x < 0.045]
    out[file] = dict(warnings=warning, points=points)
    print(
        file,
        len(warning),
        min(warning, default="-"),
        max(warning, default="-"),
        points[::24],
    )
(folder / "logs/red-check.json").write_text(json.dumps(out, indent=2) + "\n")
