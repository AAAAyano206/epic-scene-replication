#!/usr/bin/env python3
"""Measure whether an already damaged surface keeps changing after unload.

This is a conservative image diagnostic.  It removes local projective motion
using features around, rather than inside, the old-damage line.  It reports
inconclusive whenever visibility or edge identity is insufficient.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parent
FOUNDRY = HERE.parent
KEELSON = FOUNDRY.parent / "2026-12-22-keelson"
PANELS = HERE / "programs/panels.npz"
CONTROL = KEELSON / "physics/control.csv"
WINDOW = tuple(range(31, 39))

cv.setNumThreads(1)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_video(path: Path) -> list[np.ndarray]:
    capture = cv.VideoCapture(str(path))
    assert capture.isOpened(), path
    assert (int(capture.get(cv.CAP_PROP_FRAME_WIDTH)),
            int(capture.get(cv.CAP_PROP_FRAME_HEIGHT))) == (1344, 624)
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    assert len(frames) == 96, (path, len(frames))
    return frames


def ranks(values: np.ndarray) -> np.ndarray:
    order = np.argsort(values, kind="stable")
    result = np.empty(len(values), dtype="f4")
    result[order] = np.arange(len(values), dtype="f4")
    return result


def tube(shape: tuple[int, int], points: np.ndarray, width: int) -> np.ndarray:
    mask = np.zeros(shape, dtype="u1")
    cv.polylines(mask, [np.rint(points).astype("i4")], False, 255, width, cv.LINE_AA)
    return mask


def fit_motion(anchor: np.ndarray, target: np.ndarray, support: np.ndarray) -> dict | None:
    old = cv.goodFeaturesToTrack(anchor, 240, .008, 5, mask=support,
                                 blockSize=7, useHarrisDetector=False)
    if old is None or len(old) < 18:
        return None
    options = dict(winSize=(25, 25), maxLevel=3,
                   criteria=(cv.TERM_CRITERIA_COUNT | cv.TERM_CRITERIA_EPS, 30, .01))
    new, forward, _ = cv.calcOpticalFlowPyrLK(anchor, target, old, None, **options)
    back, reverse, _ = cv.calcOpticalFlowPyrLK(target, anchor, new, None, **options)
    error = np.linalg.norm(old - back, axis=2).ravel()
    keep = (forward.ravel() > 0) & (reverse.ravel() > 0) & (error < 1.5)
    a, b = old[keep, 0], new[keep, 0]
    if len(a) < 14:
        return None
    affine, affine_inliers = cv.estimateAffine2D(a, b, method=cv.RANSAC,
                                                 ransacReprojThreshold=2.2,
                                                 maxIters=2000, confidence=.995,
                                                 refineIters=10)
    homography, projective_inliers = cv.findHomography(a, b, cv.RANSAC, 2.2,
                                                       maxIters=2000, confidence=.995)
    if affine is None or affine_inliers is None:
        return None
    affine_h = np.vstack((affine, [0.0, 0.0, 1.0]))

    def residual(matrix: np.ndarray, selected: np.ndarray) -> float:
        source = np.c_[a, np.ones(len(a))] @ matrix.T
        source = source[:, :2] / source[:, 2:].clip(1e-6)
        return float(np.median(np.linalg.norm(source[selected] - b[selected], axis=1)))

    ai = affine_inliers.ravel().astype(bool)
    affine_error = residual(affine_h, ai)
    chosen, kind, inliers, fit_error = affine_h, "affine", ai, affine_error
    if homography is not None and projective_inliers is not None:
        hi = projective_inliers.ravel().astype(bool)
        projective_error = residual(homography, hi)
        # Perspective must give a material gain.  This avoids an unnecessary
        # 8-parameter fit absorbing the very surface change being measured.
        if hi.sum() >= 14 and projective_error < .82 * affine_error:
            chosen, kind, inliers, fit_error = homography, "projective", hi, projective_error
    return {"matrix": chosen, "kind": kind, "features": int(len(old)),
            "tracked": int(len(a)), "inliers": int(inliers.sum()),
            "inlier_fraction": float(inliers.mean()), "fit_median_px": fit_error,
            "fb_median_px": float(np.median(error[keep]))}


def compare(anchor: np.ndarray, target: np.ndarray, anchor_line: np.ndarray,
            target_line: np.ndarray) -> dict:
    ag = cv.cvtColor(anchor, cv.COLOR_BGR2GRAY)
    tg = cv.cvtColor(target, cv.COLOR_BGR2GRAY)
    core = tube(ag.shape, anchor_line, 31)
    outer = tube(ag.shape, anchor_line, 83)
    support = cv.subtract(outer, tube(ag.shape, anchor_line, 37))
    motion = fit_motion(ag, tg, support)
    if motion is None:
        return {"usable": False, "reason": "fewer than 14 consistent support features"}
    matrix = motion.pop("matrix")
    aligned = cv.warpPerspective(tg, matrix, ag.shape[::-1],
                                 flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP,
                                 borderMode=cv.BORDER_CONSTANT)
    target_core = tube(ag.shape, target_line, 31)
    aligned_core = cv.warpPerspective(target_core, matrix, ag.shape[::-1],
                                      flags=cv.INTER_NEAREST | cv.WARP_INVERSE_MAP,
                                      borderMode=cv.BORDER_CONSTANT)
    valid = (core > 0) & (aligned_core > 0)
    ah = cv.cvtColor(anchor, cv.COLOR_BGR2HSV)
    th = cv.cvtColor(target, cv.COLOR_BGR2HSV)
    aligned_h = cv.warpPerspective(th, matrix, ag.shape[::-1],
                                   flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP,
                                   borderMode=cv.BORDER_CONSTANT)
    # White glare, coloured emergency lights and large chroma changes are not
    # evidence of sheet-metal growth.
    glare = ((ah[..., 2] > 232) | (aligned_h[..., 2] > 232) |
             ((ah[..., 1] > 175) & (ah[..., 2] > 145)) |
             ((aligned_h[..., 1] > 175) & (aligned_h[..., 2] > 145)) |
             (cv.absdiff(ah[..., 1], aligned_h[..., 1]) > 70))
    valid &= ~glare
    edge_a = cv.Canny(ag, 70, 145) > 0
    edge_b = cv.Canny(aligned, 70, 145) > 0
    edge_a &= valid
    edge_b &= valid
    count_a, count_b = int(edge_a.sum()), int(edge_b.sum())
    visible = int(valid.sum())
    if visible < 350 or min(count_a, count_b) < 24:
        return {"usable": False, "reason": "insufficient non-reflective edge support",
                "valid_pixels": visible, "edge_pixels": [count_a, count_b], **motion}
    distance_a = cv.distanceTransform((~edge_a).astype("u1"), cv.DIST_L2, 3)
    distance_b = cv.distanceTransform((~edge_b).astype("u1"), cv.DIST_L2, 3)
    distances = np.r_[distance_b[edge_a], distance_a[edge_b]]
    match_a = float((distance_b[edge_a] <= 2.5).mean())
    match_b = float((distance_a[edge_b] <= 2.5).mean())
    photo = cv.absdiff(ag, aligned)[valid]
    excluded = 1.0 - visible / max(1, int(((core > 0) & (aligned_core > 0)).sum()))
    return {"usable": True, **motion, "valid_pixels": visible,
            "excluded_fraction": float(excluded), "edge_pixels": [count_a, count_b],
            "edge_match_fraction": float((match_a + match_b) / 2),
            "edge_chamfer_median_px": float(np.median(distances)),
            "edge_chamfer_p90_px": float(np.percentile(distances, 90)),
            "photometric_median_255": float(np.median(photo))}


def assess(path: Path, xy: np.ndarray, confidence: np.ndarray) -> dict:
    frames = read_video(path)
    anchor = WINDOW[0]
    rows = []
    for frame in WINDOW[1:]:
        row = compare(frames[anchor], frames[frame], xy[anchor], xy[frame])
        row["anchor"] = anchor
        row["frame"] = frame
        row["seconds"] = round(frame / 24, 6)
        row["panel_confidence"] = float(min(confidence[anchor].mean(), confidence[frame].mean()))
        rows.append(row)
    usable = [row for row in rows if row["usable"] and row["inlier_fraction"] >= .50
              and row["excluded_fraction"] <= .58]
    decision = "inconclusive"
    reason = "fewer than five reliable anchor-to-frame comparisons"
    trend = None
    if len(usable) >= 5:
        frame = np.array([row["frame"] for row in usable], dtype="f4")
        chamfer = np.array([row["edge_chamfer_p90_px"] for row in usable], dtype="f4")
        match = np.array([row["edge_match_fraction"] for row in usable], dtype="f4")
        slope = float(np.polyfit(frame - frame[0], chamfer, 1)[0])
        monotonic = float(np.corrcoef(ranks(frame), ranks(chamfer))[0, 1])
        match_drop = float(match[0] - match[-1])
        trend = {"chamfer_slope_px_per_frame": slope,
                 "spearman_chamfer": monotonic, "edge_match_drop": match_drop,
                 "first_p90_px": float(chamfer[0]), "last_p90_px": float(chamfer[-1])}
        if slope > .25 and monotonic > .70 and match_drop > .12 and chamfer[-1] > 3.0:
            decision = "suspicious_growth"
            reason = "registered edge residual grows monotonically; image evidence cannot prove physical causality"
        elif abs(slope) <= .15 and abs(match_drop) <= .08 and chamfer[-1] <= 2.75:
            decision = "no_growth_detected"
            reason = "registered edge identity remains within the frozen visual threshold"
        else:
            reason = "registered residual changes, but not with enough monotonic edge loss to classify"
    return {"file": path.name, "sha256": sha256(path), "window": list(WINDOW),
            "decision": decision, "reason": reason, "trend": trend,
            "usable_comparisons": len(usable), "comparisons": rows}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage")
    parser.add_argument("parent")
    parser.add_argument("candidate")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    run = FOUNDRY / args.stage
    panels = np.load(PANELS)
    names = panels["names"].tolist()
    index = names.index("old_damage_door")
    xy = panels["xy"][:, index]
    confidence = panels["confidence"][:, index]
    control = np.genfromtxt(CONTROL, names=True, delimiter=",")
    side = control["side_damage_history_m"][np.array(WINDOW) * 5]
    assert float(np.ptp(side)) < 1e-7, side
    result = {
        "schema": "old-surface-freeze-v1",
        "role": "auxiliary visual diagnostic; not a force or material measurement",
        "inputs": {"panels": sha256(PANELS), "control": sha256(CONTROL)},
        "frozen_physics_proxy": {"frames": list(WINDOW), "side_damage_range_m":
                                 [float(side.min()), float(side.max())]},
        "filters": {"motion": "support-ring affine or materially better homography",
                    "excluded": ["white glare", "emergency-light saturation",
                                 "large chroma change", "forward-backward inconsistent tracks"],
                    "minimum": "five comparisons, 50% RANSAC inliers, 42% retained pixels"},
        "parent": assess(run / "outputs" / f"{args.parent}.mp4", xy, confidence),
        "candidate": assess(run / "outputs" / f"{args.candidate}.mp4", xy, confidence),
    }
    result["comparison"] = {
        "candidate_better": (result["candidate"]["decision"] == "no_growth_detected" and
                             result["parent"]["decision"] == "suspicious_growth"),
        "warning": "different or inconclusive classifications require visual review",
    }
    output = args.output or run / "evidence/old-surface.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"output": str(output), "parent": result["parent"]["decision"],
                      "candidate": result["candidate"]["decision"],
                      "candidate_better": result["comparison"]["candidate_better"]}))


if __name__ == "__main__":
    main()
