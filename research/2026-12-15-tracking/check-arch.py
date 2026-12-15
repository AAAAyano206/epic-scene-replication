"""Measure the dark band separating the fender from the tread on decoded pixels."""

import csv
import json
from pathlib import Path

import cv2
import numpy as np

P = Path(__file__).resolve().parent
L = P / "logs"
O = P / "outputs"
g = json.loads((L / "geometry.json").read_text())


def measure(path, stride):
    cap = cv2.VideoCapture(str(path))
    rows = []
    brake = []
    counts = []
    while True:
        ok, picture = cap.read()
        if not ok:
            break
        i = len(rows) * stride
        # Find orange caliper pixels anywhere in the projected brake annulus, excluding the hub and sidewall.
        a = np.deg2rad(np.arange(360))
        H = cv2.findHomography(
            np.float32([[0, 0], [1, 0], [0, 1], [-1, 0], [0, -1]]),
            np.float32(g[i]["circle"]),
            0,
        )[0]
        rad = np.linspace(0.42, 0.69, 19)
        ring = np.stack(
            [rad[:, None] * np.sin(a), rad[:, None] * np.cos(a)], axis=-1
        ).astype("float32")
        uv = cv2.perspectiveTransform(ring, H)
        b, green, rr = (
            cv2.remap(picture, uv, None, cv2.INTER_LINEAR)
            .astype(float)
            .transpose(2, 0, 1)
        )
        signal = np.count_nonzero(
            (rr - b > 60) & (rr > green * 1.12) & (green - b > 18), axis=0
        )
        counts.append(int(signal.sum()))
        brake.append(float(np.degrees(np.angle(np.sum(signal * np.exp(1j * a))))))
        # Only horizontal search position is guided. Measure the vertical gap in a fixed 168px high strip.
        r = g[i]
        x = round(r["features"][-1][0])
        red = np.median(picture[12:180, x - 9 : x + 10, 2], axis=1)
        dark = np.flatnonzero(red < 22)
        runs = np.split(dark, np.flatnonzero(np.diff(dark) > 1) + 1)
        band = max(runs, key=len)
        rows.append(
            (i, int(band[0]) + 12, int(band[-1]) + 12, len(band), r["clearance"] * 1000)
        )
    cap.release()
    assert len(rows) * stride == 480
    with (L / (path.stem + "-arch.csv")).open("w", newline="") as file:
        w = csv.writer(file, lineterminator="\n")
        w.writerow(["index", "dark_start_y", "dark_end_y", "gap_px", "reference_mm"])
        w.writerows(rows)
    gap = np.array([r[3] for r in rows])
    corr = np.corrcoef(gap, [r[-1] for r in rows])[0, 1]
    events = {
        str(i): int(gap[i // stride]) for i in [166, 188, 200, 244, 332, 354, 366, 400]
    }
    return dict(
        caliper_centroid_deg=[min(brake), max(brake)],
        min_color_samples=min(counts),
        arch_gap_px=[int(gap.min()), int(gap.max())],
        sample_frames_gap_px=events,
        correlation_with_suspension_displacement=float(corr),
        max_adjacent_change_px=int(max(abs(np.diff(gap)))),
    )


summary = {
    name: measure(O / (name + ".mp4"), step)
    for name, step in [("tracking", 2), ("quarter", 1)]
}
print(summary)
(L / "arch.json").write_text(json.dumps(summary, indent=2) + "\n")
for s in summary.values():
    e = s["sample_frames_gap_px"]
    assert e["188"] + 4 < e["166"] and e["200"] > e["188"] + 8
    assert e["354"] > e["332"] + 3 and e["366"] + 6 < e["354"]
    assert (
        s["min_color_samples"] > 20
        and -115 < s["caliper_centroid_deg"][0]
        and s["caliper_centroid_deg"][1] < -60
    )
assert all(
    s["correlation_with_suspension_displacement"] > 0.8 for s in summary.values()
)
