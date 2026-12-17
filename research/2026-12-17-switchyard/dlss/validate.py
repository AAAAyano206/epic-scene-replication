"""Validate NGX planes and check the chosen motion-vector direction."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


def _sample(image: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    h, w = image.shape
    valid = (x >= 0) & (x <= w - 1) & (y >= 0) & (y <= h - 1)
    x0 = np.floor(np.clip(x, 0, w - 1)).astype(np.int32)
    y0 = np.floor(np.clip(y, 0, h - 1)).astype(np.int32)
    x1 = np.minimum(x0 + 1, w - 1)
    y1 = np.minimum(y0 + 1, h - 1)
    ax, ay = x - x0, y - y0
    values = (
        image[y0, x0] * (1 - ax) * (1 - ay)
        + image[y0, x1] * ax * (1 - ay)
        + image[y1, x0] * (1 - ax) * ay
        + image[y1, x1] * ax * ay
    )
    return values[valid], valid


def _luma(color: np.ndarray) -> np.ndarray:
    rgb = np.maximum(color[..., :3].astype(np.float32), 0)
    return np.log1p(rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722)


def direction_error(
    previous: np.ndarray,
    current: np.ndarray,
    motion: np.ndarray,
    sign: float,
    selected: np.ndarray | None = None,
) -> float:
    step = 8
    y, x = np.mgrid[step // 2 : current.shape[0] : step, step // 2 : current.shape[1] : step]
    sampled, valid = _sample(previous, x + sign * motion[y, x, 0], y + sign * motion[y, x, 1])
    if selected is not None:
        selected_grid = selected[y, x][valid]
        sampled = sampled[selected_grid]
        valid_indices = np.flatnonzero(valid)[selected_grid]
        target = current[y, x].reshape(-1)[valid_indices]
    else:
        target = current[y, x][valid]
    if not sampled.size:
        return float("nan")
    return float(np.median(np.abs(sampled - target)))


def validate(root: Path) -> dict:
    meta = json.loads((root / "input.json").read_text())
    width, height = int(meta["width"]), int(meta["height"])
    rgba_bytes = width * height * 4 * 2
    depth_bytes = width * height * 4
    motion_bytes = width * height * 2 * 2
    previous = None
    rows = []
    checked_direction = 0
    chosen_wins = 0
    for frame in meta["frames"]:
        stem = frame["stem"]
        paths = {suffix: root / f"{stem}.{suffix}" for suffix in ("rgba", "depth", "mv")}
        sizes = {suffix: path.stat().st_size for suffix, path in paths.items()}
        expected = {"rgba": rgba_bytes, "depth": depth_bytes, "mv": motion_bytes}
        if sizes != expected:
            raise ValueError(f"{stem} byte sizes {sizes}, expected {expected}")
        color = np.fromfile(paths["rgba"], dtype="<f2").reshape(height, width, 4)
        depth = np.fromfile(paths["depth"], dtype="<f4").reshape(height, width)
        motion = np.fromfile(paths["mv"], dtype="<f2").reshape(height, width, 2).astype(np.float32)
        if not np.isfinite(color).all() or not np.isfinite(depth).all() or not np.isfinite(motion).all():
            raise ValueError(f"{stem} contains NaN or infinity")
        if depth.min() < 0 or depth.max() > 1:
            raise ValueError(f"{stem} depth is outside [0, 1]")
        luma = _luma(color)
        record = {"stem": stem, "reset": bool(frame["reset"]), "motion_max": float(np.abs(motion).max())}
        if previous is not None and not frame["reset"] and record["motion_max"] > 0.05:
            forward = direction_error(previous, luma, motion, 1.0)
            reversed_error = direction_error(previous, luma, motion, -1.0)
            magnitude = np.linalg.norm(motion, axis=-1)
            high_motion = magnitude >= np.percentile(magnitude, 95)
            high_forward = direction_error(previous, luma, motion, 1.0, high_motion)
            high_reversed = direction_error(previous, luma, motion, -1.0, high_motion)
            record.update(
                warp_error=forward,
                reversed_warp_error=reversed_error,
                high_motion_warp_error=high_forward,
                high_motion_reversed_warp_error=high_reversed,
            )
            checked_direction += 1
            chosen_wins += forward < reversed_error
        rows.append(record)
        previous = luma
    report = {
        "frames": len(rows),
        "direction_pairs": checked_direction,
        "chosen_direction_wins": chosen_wins,
        "direction_win_rate": chosen_wins / checked_direction if checked_direction else None,
        "rows": rows,
    }
    if checked_direction >= 3 and report["direction_win_rate"] < 0.6:
        raise ValueError(
            f"motion direction failed: chosen sign wins {chosen_wins}/{checked_direction} pairs"
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = validate(args.root)
    text = json.dumps(report, indent=2) + "\n"
    if args.report:
        args.report.write_text(text)
    print(json.dumps({key: report[key] for key in ("frames", "direction_pairs", "chosen_direction_wins", "direction_win_rate")}))


if __name__ == "__main__":
    main()
