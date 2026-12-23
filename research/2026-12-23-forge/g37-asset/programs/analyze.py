"""Validate G37 media and record paired image-space differences."""
from __future__ import annotations

import hashlib
import json
import subprocess as sp
from pathlib import Path

import cv2 as cv
import numpy as np


Q = Path(__file__).resolve().parents[1]
G33 = Q.parent / "g33-parent"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def probe(path: Path) -> dict:
    data = json.loads(sp.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]))["streams"][0]
    return {
        "sha256": sha256(path),
        "width": int(data["width"]),
        "height": int(data["height"]),
        "frames": int(data["nb_frames"]),
        "fps": data["r_frame_rate"],
        "duration": float(data["duration"]),
    }


def main() -> None:
    media = {path.name: probe(path) for path in sorted((Q / "outputs").glob("*.mp4"))}
    expected = {
        "asset-120.mp4": (480, "120/1", 4.0),
        "asset.mp4": (96, "24/1", 4.0),
        "asset-slow.mp4": (480, "30/1", 16.0),
        "compare.mp4": (96, "24/1", 4.0),
        "compare-slow.mp4": (480, "30/1", 16.0),
    }
    for name, (frames, fps, duration) in expected.items():
        value = media[name]
        assert (value["frames"], value["fps"], value["duration"]) == (frames, fps, duration)
    before = cv.VideoCapture(str(G33 / "outputs/chassis.mp4"))
    after = cv.VideoCapture(str(Q / "outputs/asset.mp4"))
    buffer = np.load(Q / "evidence/asset-buffer.npz", allow_pickle=False)
    mask = buffer["mask"] > 0
    rows = []
    for frame in range(96):
        ok_a, a = before.read()
        ok_b, b = after.read()
        assert ok_a and ok_b
        delta = np.abs(np.subtract(a, b, dtype=np.int16)).max(2)
        active = mask[frame]
        rows.append({
            "frame": frame,
            "asset_pixels": int(active.sum()),
            "changed_asset_pixels": int(((delta >= 4) & active).sum()),
            "changed_non_asset_pixels": int(((delta >= 4) & ~active).sum()),
            "asset_mae": float(delta[active].mean()) if active.any() else 0.0,
        })
    before.release()
    after.release()
    report = {
        "media": media,
        "input_g33_sha256": sha256(G33 / "outputs/chassis-120.mp4"),
        "frames": rows,
        "asset_visible_frames": int(sum(row["asset_pixels"] > 0 for row in rows)),
        "peak_asset_pixels": int(max(row["asset_pixels"] for row in rows)),
        "median_asset_mae": float(np.median([row["asset_mae"] for row in rows if row["asset_pixels"] > 0])),
        "motion_source": "unchanged Rebar F states.csv and camera; only props.cradle mesh changed",
    }
    (Q / "evidence/analysis.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["asset_visible_frames"], report["peak_asset_pixels"], round(report["median_asset_mae"], 3))


if __name__ == "__main__":
    main()
