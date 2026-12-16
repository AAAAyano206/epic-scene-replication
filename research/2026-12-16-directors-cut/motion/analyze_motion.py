#!/usr/bin/env python3
"""Measure the four reported V6 continuity defects without modifying the film.

The edit uses nearest-neighbour temporal resampling.  This script reproduces
that frame mapping, measures a conservative global-motion proxy and emits
small contact sheets for visual review.  It does not interpolate frames or
attempt to repair any source.
"""

from __future__ import annotations

import csv
import json
import os
from collections import Counter
from pathlib import Path

os.environ.update(
    OMP_NUM_THREADS="2",
    OPENBLAS_NUM_THREADS="2",
    VECLIB_MAXIMUM_THREADS="2",
)

import cv2
import numpy as np

cv2.setNumThreads(2)

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
RUNTIME = ROOT / ".runtime/director-motion"
EDIT = ROOT / "research/2026-12-16-pickup/edit.json"
FILM = ROOT / "research/2026-12-16-pickup/outputs/pickup-screen.mp4"
FPS = 24

# These are one-based shot numbers.  Shot 88 is included because the 03:05
# report straddles the 87/88 cut.
TARGETS = (65, 66, 87, 88, 122, 131)


def nearest_indices(count: int, frames: int) -> list[int]:
    return [min(count - 1, ((2 * out + 1) * count) // (2 * frames)) for out in range(frames)]


def read_frame(path: Path, index: int) -> np.ndarray:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise RuntimeError(f"cannot open {path}")
    capture.set(cv2.CAP_PROP_POS_FRAMES, index)
    ok, frame = capture.read()
    capture.release()
    if not ok:
        raise RuntimeError(f"cannot read frame {index} from {path}")
    return frame


def read_range(path: Path, first: int, count: int) -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise RuntimeError(f"cannot open {path}")
    capture.set(cv2.CAP_PROP_POS_FRAMES, first)
    frames = []
    for offset in range(count):
        ok, frame = capture.read()
        if not ok:
            capture.release()
            raise RuntimeError(f"cannot read frame {first + offset} from {path}")
        frames.append(frame)
    capture.release()
    return frames


def global_motion(before: np.ndarray, after: np.ndarray) -> dict[str, float | int | None]:
    """Estimate a robust 2-D transform; this is a proxy, not a camera solve."""
    height, width = before.shape[:2]
    scale = min(1.0, 720.0 / width)
    size = (round(width * scale), round(height * scale))
    a = cv2.cvtColor(cv2.resize(before, size), cv2.COLOR_BGR2GRAY)
    b = cv2.cvtColor(cv2.resize(after, size), cv2.COLOR_BGR2GRAY)

    # Ignore the subtitle band.  Dynamic vehicles and water remain possible
    # confounders, hence the inlier ratio is retained with every estimate.
    usable = round(a.shape[0] * 0.84)
    mask = np.zeros_like(a)
    mask[:usable] = 255
    points = cv2.goodFeaturesToTrack(
        a,
        maxCorners=600,
        qualityLevel=0.012,
        minDistance=7,
        blockSize=7,
        mask=mask,
    )
    if points is None or len(points) < 12:
        return {"dx_pct": None, "dy_pct": None, "rotation_deg": None, "inlier_ratio": None, "tracks": 0}
    tracked, status, _ = cv2.calcOpticalFlowPyrLK(
        a,
        b,
        points,
        None,
        winSize=(25, 25),
        maxLevel=3,
        criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01),
    )
    valid = status.reshape(-1).astype(bool)
    old = points.reshape(-1, 2)[valid]
    new = tracked.reshape(-1, 2)[valid]
    if len(old) < 12:
        return {"dx_pct": None, "dy_pct": None, "rotation_deg": None, "inlier_ratio": None, "tracks": len(old)}
    matrix, inliers = cv2.estimateAffinePartial2D(
        old,
        new,
        method=cv2.RANSAC,
        ransacReprojThreshold=2.25,
        maxIters=2000,
        confidence=0.995,
        refineIters=10,
    )
    if matrix is None or inliers is None:
        return {"dx_pct": None, "dy_pct": None, "rotation_deg": None, "inlier_ratio": None, "tracks": len(old)}
    rotation = np.degrees(np.arctan2(matrix[1, 0], matrix[0, 0]))
    return {
        "dx_pct": float(matrix[0, 2] / a.shape[1] * 100),
        "dy_pct": float(matrix[1, 2] / a.shape[0] * 100),
        "rotation_deg": float(rotation),
        "inlier_ratio": float(inliers.mean()),
        "tracks": int(len(old)),
    }


def motion_rows(label: str, frames: list[np.ndarray]) -> list[dict]:
    rows = []
    for index, (before, after) in enumerate(zip(frames, frames[1:])):
        row = {"sequence": label, "pair": index}
        row.update(global_motion(before, after))
        rows.append(row)
    return rows


def summarize_motion(rows: list[dict]) -> dict:
    good = [r for r in rows if r["dx_pct"] is not None]
    if not good:
        return {"pairs": len(rows), "valid_pairs": 0}
    dx = np.asarray([r["dx_pct"] for r in good])
    dy = np.asarray([r["dy_pct"] for r in good])
    rotation = np.asarray([r["rotation_deg"] for r in good])
    vector = np.hypot(dx, dy)
    # Frame-to-frame variation in the proxy.  It is deliberately called
    # variation rather than "camera shake" because scene motion can leak in.
    delta = np.hypot(np.diff(dx), np.diff(dy)) if len(good) > 1 else np.asarray([])
    return {
        "pairs": len(rows),
        "valid_pairs": len(good),
        "median_motion_pct": round(float(np.median(vector)), 5),
        "p95_motion_pct": round(float(np.percentile(vector, 95)), 5),
        "median_pair_variation_pct": round(float(np.median(delta)), 5) if len(delta) else None,
        "p95_pair_variation_pct": round(float(np.percentile(delta, 95)), 5) if len(delta) else None,
        "median_abs_rotation_deg": round(float(np.median(np.abs(rotation))), 5),
        "median_inlier_ratio": round(float(np.median([r["inlier_ratio"] for r in good])), 5),
    }


def label(frame: np.ndarray, text: str) -> np.ndarray:
    image = frame.copy()
    cv2.rectangle(image, (0, 0), (image.shape[1], 38), (8, 8, 8), -1)
    cv2.putText(image, text, (12, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.68, (245, 245, 245), 1, cv2.LINE_AA)
    return image


def contact_sheet(items: list[tuple[np.ndarray, str]], target: Path, columns: int = 3) -> None:
    thumb_w, thumb_h = 576, 270
    thumbs = []
    for frame, caption in items:
        thumb = cv2.resize(frame, (thumb_w, thumb_h), interpolation=cv2.INTER_AREA)
        thumbs.append(label(thumb, caption))
    rows = (len(thumbs) + columns - 1) // columns
    canvas = np.zeros((rows * thumb_h, columns * thumb_w, 3), dtype=np.uint8)
    for index, thumb in enumerate(thumbs):
        y = index // columns * thumb_h
        x = index % columns * thumb_w
        canvas[y : y + thumb_h, x : x + thumb_w] = thumb
    if not cv2.imwrite(str(target), canvas, [cv2.IMWRITE_JPEG_QUALITY, 94]):
        raise RuntimeError(f"cannot write {target}")


def final_items(times: list[float]) -> list[tuple[np.ndarray, str]]:
    return [(read_frame(FILM, round(seconds * FPS)), f"final {seconds:07.3f}s  f{round(seconds * FPS)}") for seconds in times]


def selected_source_items(edit: list[dict], selections: list[tuple[int, int]]) -> list[tuple[np.ndarray, str]]:
    items = []
    for shot, output_offset in selections:
        row = edit[shot - 1]
        mapping = nearest_indices(row["count"], row["frames"])
        source_frame = row["first"] + mapping[output_offset]
        frame = read_frame(ROOT / row["source"], source_frame)
        items.append((frame, f"source s{shot} {row['take']} f{source_frame} -> out+{output_offset}"))
    return items


def main() -> None:
    HERE.mkdir(parents=True, exist_ok=True)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    edit = json.loads(EDIT.read_text())
    all_motion_rows: list[dict] = []
    selection_rows: list[dict] = []
    shots = []

    for number in TARGETS:
        row = edit[number - 1]
        source = ROOT / row["source"]
        mapping = nearest_indices(row["count"], row["frames"])
        steps = [after - before for before, after in zip(mapping, mapping[1:])]
        for output_offset, source_offset in enumerate(mapping):
            selection_rows.append(
                {
                    "shot": number,
                    "take": row["take"],
                    "output_offset": output_offset,
                    "final_frame": row["at"] + output_offset,
                    "final_seconds": round((row["at"] + output_offset) / FPS, 6),
                    "source_frame": row["first"] + source_offset,
                    "step_from_previous": "" if output_offset == 0 else source_offset - mapping[output_offset - 1],
                }
            )
        source_frames = read_range(source, row["first"], row["count"])
        output_frames = read_range(FILM, row["at"], row["frames"])
        selected_source = [source_frames[index] for index in mapping]

        source_rows = motion_rows(f"shot-{number}-source-contiguous", source_frames)
        selected_rows = motion_rows(f"shot-{number}-source-selected", selected_source)
        output_rows = motion_rows(f"shot-{number}-final", output_frames)
        all_motion_rows.extend(source_rows + selected_rows + output_rows)

        shots.append(
            {
                "shot": number,
                "take": row["take"],
                "source": row["source"],
                "final_range_frames": [row["at"], row["at"] + row["frames"] - 1],
                "final_range_seconds": [round(row["at"] / FPS, 3), round((row["at"] + row["frames"]) / FPS, 3)],
                "source_range_frames": [row["first"], row["first"] + row["count"] - 1],
                "source_count": row["count"],
                "output_count": row["frames"],
                "speed_ratio": round(row["count"] / row["frames"], 6),
                "mapping": mapping,
                "mapping_steps": dict(sorted(Counter(steps).items())),
                "skipped_input_frames": row["count"] - len(set(mapping)),
                "repeated_output_frames": len(mapping) - len(set(mapping)),
                "motion_proxy": {
                    "source_contiguous": summarize_motion(source_rows),
                    "source_selected": summarize_motion(selected_rows),
                    "final": summarize_motion(output_rows),
                },
            }
        )

    with (HERE / "motion-pairs.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["sequence", "pair", "dx_pct", "dy_pct", "rotation_deg", "inlier_ratio", "tracks"])
        writer.writeheader()
        writer.writerows(all_motion_rows)
    with (HERE / "frame-selections.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=["shot", "take", "output_offset", "final_frame", "final_seconds", "source_frame", "step_from_previous"],
        )
        writer.writeheader()
        writer.writerows(selection_rows)
    context = []
    for number in range(122, 132):
        row = edit[number - 1]
        mapping = nearest_indices(row["count"], row["frames"])
        steps = [after - before for before, after in zip(mapping, mapping[1:])]
        context.append(
            {
                "shot": number,
                "take": row["take"],
                "range_seconds": [round(row["at"] / FPS, 3), round((row["at"] + row["frames"]) / FPS, 3)],
                "speed_ratio": round(row["count"] / row["frames"], 6),
                "mapping_steps": dict(sorted(Counter(steps).items())),
                "skipped_input_frames": row["count"] - len(set(mapping)),
            }
        )
    (HERE / "measurements.json").write_text(
        json.dumps(
            {
                "fps": FPS,
                "film": str(FILM.relative_to(ROOT)),
                "shots": shots,
                "context_0415_to_0439": context,
            },
            indent=2,
        )
        + "\n"
    )

    contact_sheet(final_items([134.25, 134.75, 135.25, 135.50, 136.00, 136.50]), HERE / "roof-0215-final.jpg")
    contact_sheet(
        selected_source_items(edit, [(65, 30), (65, 39), (65, 47), (66, 0), (66, 12), (66, 24)]),
        HERE / "roof-0215-source.jpg",
    )
    contact_sheet(final_items([184.50, 184.75, 185.00, 185.25, 185.50, 185.75]), HERE / "motion-0305-final.jpg")
    contact_sheet(
        selected_source_items(edit, [(87, 18), (87, 24), (87, 30), (87, 36), (87, 42), (88, 4)]),
        HERE / "motion-0305-source.jpg",
    )
    contact_sheet(final_items([254.75, 255.25, 255.75, 256.25, 256.75, 257.25]), HERE / "motion-0415-final.jpg")
    contact_sheet(
        selected_source_items(edit, [(122, 0), (122, 16), (122, 32), (122, 48), (122, 64), (122, 79)]),
        HERE / "motion-0415-source.jpg",
    )
    contact_sheet(final_items([278.25, 278.625, 279.00, 279.375, 279.75, 280.125]), HERE / "ghost-0439-final.jpg")

    # The final 04:39 frame already proves that the double crane exists after
    # compositing.  This sheet shows the same defect in contiguous source
    # frames, before subtitles and the edit's temporal mapping.
    wake = edit[130]
    wake_source = ROOT / wake["source"]
    source_offsets = [8, 14, 20, 26, 32, 38]
    source_items = [
        (read_frame(wake_source, wake["first"] + offset), f"source 68-wake f{wake['first'] + offset}")
        for offset in source_offsets
    ]
    contact_sheet(source_items, HERE / "ghost-0439-source.jpg")


if __name__ == "__main__":
    main()
