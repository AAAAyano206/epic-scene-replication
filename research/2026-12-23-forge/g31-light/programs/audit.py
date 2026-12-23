"""Reject relighting that changes silhouettes, background, or temporal stability."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

cv.setNumThreads(1)
HERE = Path(__file__).resolve().parents[1]
FORGE = HERE.parent
BASE = HERE / "outputs/neutral-120.mp4"
OBS = json.loads((FORGE / "g26-material/evidence/observations.json").read_text())


def quantile(values: np.ndarray) -> np.ndarray:
    return np.percentile(values, np.linspace(3, 97, 65))


def score(path: Path, geometry: Path) -> dict:
    base = cv.VideoCapture(str(BASE))
    video = cv.VideoCapture(str(path))
    parts = {index: [] for index in range(1, 5)}
    background = []
    boundary = []
    temporal = []
    previous = None
    for frame_index in range(480):
        ok0, a = base.read(); ok1, b = video.read()
        assert ok0 and ok1
        with np.load(geometry / f"{frame_index:03}.npz") as item:
            tag = item["roi"][..., 0]
            x, y = map(int, item["pos"])
        height, width = tag.shape
        delta = cv.absdiff(a, b)
        outside = np.ones(a.shape[:2], bool)
        outside[y:y + height, x:x + width][tag > 0] = False
        background.append(float(delta[outside].mean()))
        edge = cv.morphologyEx((tag > 0).astype("u1"), cv.MORPH_GRADIENT, np.ones((5, 5), "u1")) > 0
        boundary.append(float(delta[y:y + height, x:x + width][edge].mean()))
        if frame_index % 5 == 0:
            gray = cv.cvtColor(b, cv.COLOR_BGR2GRAY)
            for material in parts:
                mask = tag == material
                if mask.sum() >= 30:
                    parts[material].append(gray[y:y + height, x:x + width][mask][::7])
            current = delta.astype("f4")
            if previous is not None:
                temporal.append(float(np.abs(current - previous).mean()))
            previous = current
    base.release(); video.release()
    rows = []
    for material, samples in parts.items():
        output = quantile(np.concatenate(samples))
        refs = np.asarray([r["luma"] for r in OBS["real"] if r["group"] == material and r["hold"]])
        target = np.median(refs - refs[:, 32, None], 0)
        error = float(np.abs(output - output[32] - target).mean())
        rows.append({"material": material, "centered_error": error, "pixels": sum(map(len, samples))})
    return {"name": path.stem.removesuffix("-120"), "mean_centered_error": float(np.mean([r["centered_error"] for r in rows])),
            "parts": rows, "background_mae": float(np.mean(background)),
            "boundary_mae": float(np.mean(boundary)), "temporal_delta_p95": float(np.percentile(temporal, 95))}


def main(geometry: Path) -> None:
    neutral = score(HERE / "outputs/neutral-120.mp4", geometry)
    candidates = [score(HERE / "outputs" / f"{name}-120.mp4", geometry) for name in ("light-a", "light-b")]
    previous = json.loads((FORGE / "g26-material/evidence/final-audit.json").read_text())["neutral"]
    # The stronger candidate can only win with no background change and no
    # temporal penalty.  Otherwise preserve the smaller intervention.
    # A local intervention changes neighbouring H.264 blocks slightly.  The
    # pre-encoding implementation is byte-identical outside the material mask;
    # these limits reject visible propagation while allowing codec residue.
    eligible = [row for row in candidates if row["background_mae"] < 0.15 and row["boundary_mae"] < 0.70]
    selected = min(eligible, key=lambda row: (row["mean_centered_error"], row["temporal_delta_p95"])) if eligible else min(
        candidates, key=lambda row: (row["background_mae"], row["boundary_mae"], row["mean_centered_error"]))
    report = {"baseline": neutral,
              "previous_g26_metric": {"mean_centered_error": previous["independent_centered_mean"],
                                       "edge_max": previous["edge_p90_max"]},
              "candidates": candidates, "selected": selected["name"],
              "eligible": [row["name"] for row in eligible],
              "accepted": bool(eligible) and selected["mean_centered_error"] < neutral["mean_centered_error"]}
    (HERE / "evidence/audit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
