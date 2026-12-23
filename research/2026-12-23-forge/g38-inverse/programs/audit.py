"""Measure whether inverse relighting changes appearance without motion edits."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2 as cv
import numpy as np

cv.setNumThreads(1)


def quantile(values: np.ndarray) -> np.ndarray:
    return np.percentile(values, np.linspace(3, 97, 65))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("guide", type=Path)
    parser.add_argument("observations", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    guide = np.load(args.guide, allow_pickle=False)
    key = "material" if "material" in guide.files else "mask"
    material = guide[key]
    assert material.shape == (96, 624, 1344)
    observations = json.loads(args.observations.read_text())
    target = np.median([r["luma"] for r in observations["real"] if r["hold"] and r["group"] == 4], axis=0)
    base = cv.VideoCapture(str(args.base))
    candidate = cv.VideoCapture(str(args.candidate))
    assert int(base.get(cv.CAP_PROP_FRAME_COUNT)) == int(candidate.get(cv.CAP_PROP_FRAME_COUNT)) == 480
    assert abs(base.get(cv.CAP_PROP_FPS) - 120) < .01 and abs(candidate.get(cv.CAP_PROP_FPS) - 120) < .01
    outside, near_codec, boundary, edge_shift, inside, clipping = [], [], [], [], [], []
    temporal_base, temporal_candidate, samples_base, samples_candidate = [], [], [], []
    previous_base = previous_candidate = previous_mask = None
    for frame_index in range(480):
        ok0, a = base.read(); ok1, b = candidate.read()
        assert ok0 and ok1
        mask = material[frame_index // 5] > 0
        delta = cv.absdiff(a, b)
        expanded = cv.dilate(mask.astype(np.uint8), np.ones((33, 33), np.uint8)) > 0
        outside.append(float(delta[~expanded].mean()))
        near_codec.append(float(delta[~mask & expanded].mean()) if (~mask & expanded).any() else 0.0)
        inside.append(float(delta[mask].mean()) if mask.any() else 0.0)
        edge = cv.morphologyEx(mask.astype(np.uint8), cv.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
        boundary.append(float(delta[edge].mean()) if edge.any() else 0.0)
        edge0 = cv.Canny(cv.cvtColor(a, cv.COLOR_BGR2GRAY), 34, 95)
        edge1 = cv.Canny(cv.cvtColor(b, cv.COLOR_BGR2GRAY), 34, 95)
        selected = (edge0 > 0) & edge
        if selected.sum() >= 8:
            edge_shift.append(float(np.percentile(cv.distanceTransform(255 - edge1, cv.DIST_L2, 5)[selected], 90)))
        clipping.append(float((b[mask] >= 253).mean()) if mask.any() else 0.0)
        if frame_index % 5 == 0 and mask.sum() >= 30:
            gray0 = cv.cvtColor(a, cv.COLOR_BGR2GRAY); gray1 = cv.cvtColor(b, cv.COLOR_BGR2GRAY)
            samples_base.append(gray0[mask]); samples_candidate.append(gray1[mask])
            if previous_base is not None:
                common = mask & previous_mask
                if common.sum() >= 30:
                    temporal_base.append(float(np.abs(gray0[common].astype(float) - previous_base[common]).mean()))
                    temporal_candidate.append(float(np.abs(gray1[common].astype(float) - previous_candidate[common]).mean()))
            previous_base, previous_candidate, previous_mask = gray0, gray1, mask.copy()
    base.release(); candidate.release(); guide.close()
    source_curve = quantile(np.concatenate(samples_base))
    candidate_curve = quantile(np.concatenate(samples_candidate))
    target_centered = target - target[32]
    source_error = float(np.abs(source_curve - source_curve[32] - target_centered).mean())
    candidate_error = float(np.abs(candidate_curve - candidate_curve[32] - target_centered).mean())
    report = {
        "source_centered_error": source_error,
        "candidate_centered_error": candidate_error,
        "centered_error_delta": candidate_error - source_error,
        "inside_rgb_mae": float(np.mean(inside)),
        "outside_rgb_mae": float(np.mean(outside)),
        "near_codec_rgb_mae": float(np.mean(near_codec)),
        "boundary_rgb_mae": float(np.mean(boundary)),
        "edge_shift_p90_max": float(np.max(edge_shift)),
        "clipped_fraction_max": float(np.max(clipping)),
        "temporal_source_p95": float(np.percentile(temporal_base, 95)),
        "temporal_candidate_p95": float(np.percentile(temporal_candidate, 95)),
        "accepted": False,
    }
    report["accepted"] = bool(
        report["inside_rgb_mae"] >= 0.8
        and report["outside_rgb_mae"] < 0.20
        and report["edge_shift_p90_max"] < 0.75
        and report["clipped_fraction_max"] < 0.03
        and report["temporal_candidate_p95"] <= report["temporal_source_p95"] * 1.15 + 0.3
        and report["centered_error_delta"] < 0.0
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
