"""Measure image-plane trajectories. Interpret only after confirming left/center/right identities."""

import argparse
import json
from pathlib import Path
from statistics import median

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("visibility", type=Path)
a = p.parse_args()
report = json.loads(a.visibility.read_text())
rows = []
near = []
for row in report["frames"]:
    w = report["input"]["width"]
    cars = row["foreground"]
    if len(cars) != 3:
        continue
    boxes = sorted([it["box_xyxy"] for it in cars])
    l, c, r = boxes
    left, right = l[0], w - r[2]
    bottom = l[3] - c[3]
    rows.append((row["frame"], left, right, bottom))
    if min(left, right) <= 12:
        near.append(row["frame"])
s = report["summary"]
print(
    a.visibility.stem,
    "frames with 3",
    len(rows),
    "border / clip / uncertain",
    s["border_risk_frames"],
    s["predicted_clipped_frames"],
    s["uncertain_frames"],
)
if rows:
    print(
        "min L and R (px, frame)",
        [min((row[q], row[0]) for row in rows) for q in [1, 2]],
    )
    print(
        "L minus center bottom y median px per half second",
        [
            round(median(g)) if g else None
            for g in (
                [r[3] for r in rows if n <= r[0] < n + 12]
                for n in range(0, len(report["frames"]), 12)
            )
        ],
    )
    print(
        "near either edge",
        len(near),
        ">=10% both",
        sum(min(row[1:3]) >= 0.1 * w for row in rows),
    )
