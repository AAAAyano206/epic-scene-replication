"""Estimate frontal crossing from a calibrated image-plane proxy; no metric inference."""

import json
from pathlib import Path

r = Path(__file__).resolve().parents[2] / "research"
sources = [("chase", "previs"), ("anchors", "anchors"), ("motion", "reference")]
rows = {}
for name, group in sources:
    d = r / ("2026-12-14-curve-" + group)
    info = json.loads((d / "logs" / (name + "-detect.json")).read_text())
    data = []
    for f in info["frames"]:
        boxes = sorted(
            [
                o["box_xyxy"]
                for o in f["detections"]
                if 0.004 < o["area_fraction"] < 0.10
                and 240 < (o["box_xyxy"][1] + o["box_xyxy"][3]) / 2 < 650
            ]
        )
        if len(boxes) < 2:
            raise ValueError(f["frame"])
        b, c = boxes[:2]
        data.append((f["frame"], b[0], round(b[3] - c[3], 2)))
    rows[name] = data
# Empirical threshold at equality on the same type of vehicle and same frame geometry.
threshold = rows["chase"][72][2]
for name, group in sources:
    data = rows[name]
    first = next(
        i
        for i in range(len(data) - 4)
        if all(r[2] >= threshold for r in data[i : i + 5])
    )
    risk = [r[0] for r in data if r[1] <= 12]
    report = {
        "alignment_threshold_px": threshold,
        "minimum_frames": 5,
        "crossing_proxy_frame": first,
        "crossing_proxy_seconds": round(first / 24, 3),
        "left_min_box_px": min(x[1] for x in data),
        "risk_frames": risk,
        "frame_left_bottomDifference": data,
    }
    print(name, threshold, first, round(first / 24, 3), len(risk))
    (r / ("2026-12-14-curve-" + group) / "logs" / f"{name}-timing.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )
