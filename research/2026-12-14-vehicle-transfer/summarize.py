"""Report per-shot image measurements for the transfer trial. No model calls or grading."""

import hashlib
import json
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parent
logs = root / "logs"


def load(name):
    return json.loads((logs / name).read_text())


def measure(job):
    name = job["name"]
    report = load(name + "-visibility.json")
    video = root / "outputs" / job["display"]
    if not (
        hashlib.sha256(video.read_bytes()).hexdigest()
        == job["display_sha256"]
        == report["input"]["sha256"]
    ):
        raise ValueError(name + " visibility was measured on different media")
    frames = report["frames"]
    if [r["frame"] for r in frames] != list(range(144)):
        raise ValueError("Incomplete timeline")
    trio = {
        r["frame"]: [o["box_xyxy"] for o in r["foreground"]]
        for r in frames
        if len(r["foreground"]) == 3
    }
    if not trio:
        raise ValueError("No frames with all three targets")
    minimum = {}
    for direction, j in zip(("left", "top", "right", "bottom"), range(4)):
        margin, frame = min(
            (box[j] if j < 2 else (1344, 768)[j - 2] - box[j], t)
            for t, boxes in trio.items()
            for box in boxes
        )
        minimum[direction] = {"px": round(margin, 2), "frame": frame}
    deltas = {t: boxes[0][3] - boxes[1][3] for t, boxes in trio.items()}
    series = []
    for start in range(0, 144, 12):
        differences = [d for t, d in deltas.items() if start <= t < start + 12]
        series.append(round(median(differences), 2) if differences else None)
    return {
        "frames": len(frames),
        "three_foreground_boxes": len(trio),
        "left_margin_at_most_12px": report["summary"]["border_risk_frames"]
        + report["summary"]["predicted_clipped_frames"],
        "uncertain": report["summary"]["uncertain_frames"],
        "margins_among_trios": minimum,
        "ten_percent_both_edges": sum(
            boxes[0][0] >= 134.4 and 1344 - boxes[2][2] >= 134.4
            for boxes in trio.values()
        ),
        "median_left_minus_center_bottom_px_by_half_second": series,
        "left_bottom_lower_in_final_24": sum(
            d > 0 for t, d in deltas.items() if t >= 120
        ),
        "cut_candidates": load(name + "-review.json")["display"]["cut_candidates"],
    }


jobs = load("audit.json")["jobs"]
results = {j["name"]: measure(j) for j in jobs}
(logs / "measures.json").write_text(json.dumps(results, indent=2) + "\n")
for name, v in results.items():
    print(
        name,
        v["margins_among_trios"]["left"],
        v["median_left_minus_center_bottom_px_by_half_second"],
    )
