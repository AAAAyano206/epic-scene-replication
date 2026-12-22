#!/usr/bin/env python3
"""Frozen image-space diagnostics for the four-second collision experiment.

The output deliberately separates measurable continuity cues from semantic and
physical claims.  Optical flow can reject a shot, but it never proves identity,
contact force, crush, or material behaviour.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np

cv.setNumThreads(1)

FPS = 24.0
FRAMES = 96
SIZE = (1344, 624)
WINDOWS = {
    "rear_identity": ((260, 295, 300, 160), 36, 55),
    "roof_contact": ((330, 270, 330, 220), 36, 56),
    "old_damage": ((690, 300, 245, 170), 55, 95),
    "wheel_structure": ((395, 205, 440, 260), 30, 56),
}
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_LIGHT = PROJECT_ROOT / "research/2026-12-22-negative/outputs/final.mp4"


def digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def decode(path: Path) -> list[np.ndarray]:
    cap = cv.VideoCapture(str(path))
    fps = float(cap.get(cv.CAP_PROP_FPS))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    if len(frames) != FRAMES or abs(fps - FPS) > 0.01:
        raise ValueError(f"expected {FRAMES} frames at {FPS} fps, got {len(frames)} at {fps}")
    if any((frame.shape[1], frame.shape[0]) != SIZE for frame in frames):
        raise ValueError(f"expected {SIZE[0]}x{SIZE[1]} video")
    return frames


def feature_track(frames: list[np.ndarray], box: tuple[int, int, int, int], start: int, stop: int) -> dict:
    """Track local texture and measure departure from one affine structure."""
    x, y, w, h = box
    grays = [cv.cvtColor(frame, cv.COLOR_BGR2GRAY) for frame in frames]
    mask = np.zeros_like(grays[start])
    mask[y:y + h, x:x + w] = 255
    points = cv.goodFeaturesToTrack(grays[start], 160, 0.008, 5, mask=mask, blockSize=5)
    if points is None or len(points) < 12:
        return {"features": 0, "samples": 0, "expected": stop - start,
                "coverage": 0.0, "median_p90_residual_px": None,
                "max_p90_residual_px": None, "series": []}
    origin = points.reshape(-1, 2).astype(np.float32)
    current = origin.copy()
    alive = np.ones(len(origin), dtype=bool)
    series = []
    previous = grays[start]
    for frame_number in range(start + 1, stop + 1):
        forward, ok1, _ = cv.calcOpticalFlowPyrLK(
            previous, grays[frame_number], current[:, None, :], None,
            winSize=(25, 25), maxLevel=3,
            criteria=(cv.TERM_CRITERIA_EPS | cv.TERM_CRITERIA_COUNT, 24, 0.01),
        )
        backward, ok2, _ = cv.calcOpticalFlowPyrLK(
            grays[frame_number], previous, forward, None,
            winSize=(25, 25), maxLevel=3,
            criteria=(cv.TERM_CRITERIA_EPS | cv.TERM_CRITERIA_COUNT, 24, 0.01),
        )
        fb = np.linalg.norm(backward.reshape(-1, 2) - current, axis=1)
        q = forward.reshape(-1, 2)
        alive &= ok1.ravel().astype(bool) & ok2.ravel().astype(bool) & (fb < 1.5)
        alive &= (q[:, 0] >= 0) & (q[:, 0] < SIZE[0]) & (q[:, 1] >= 0) & (q[:, 1] < SIZE[1])
        retained = int(alive.sum())
        coverage = retained / len(origin)
        if retained < 8 or coverage < 0.25:
            break
        transform, inliers = cv.estimateAffinePartial2D(
            origin[alive], q[alive], method=cv.RANSAC, ransacReprojThreshold=3.0,
            maxIters=500, confidence=0.99,
        )
        if transform is None:
            break
        expected = origin[alive] @ transform[:, :2].T + transform[:, 2]
        residual = np.linalg.norm(q[alive] - expected, axis=1)
        p90 = float(np.percentile(residual, 90))
        series.append({"frame": frame_number, "retained": retained,
                       "coverage": round(coverage, 5), "p90_residual_px": round(p90, 4)})
        current = q
        previous = grays[frame_number]
    values = [row["p90_residual_px"] for row in series]
    worst = sorted(series, key=lambda row: row["p90_residual_px"], reverse=True)[:5]
    return {
        "features": len(origin), "samples": len(series), "expected": stop - start,
        "coverage": round(len(series) / max(stop - start, 1), 5),
        "endpoint_feature_fraction": round(series[-1]["coverage"] if series else 0.0, 5),
        "median_p90_residual_px": round(float(np.median(values)), 4) if values else None,
        "max_p90_residual_px": round(max(values), 4) if values else None,
        "worst_frames": [row["frame"] for row in worst],
        "series": series,
    }


def cue_severity(track: dict, residual_scale: float) -> float:
    """Coverage loss is always a penalty and can never improve the score."""
    lost_time = 1.0 - float(track["coverage"])
    lost_features = 1.0 - float(track.get("endpoint_feature_fraction", 0.0))
    residual = track["median_p90_residual_px"]
    motion = 1.0 if residual is None else min(float(residual) / residual_scale, 1.0)
    return round(100.0 * min(1.0, 0.45 * lost_time + 0.25 * lost_features + 0.30 * motion), 2)


def ground_orange(frames: list[np.ndarray]) -> dict:
    rows = []
    for index in range(36, 57):
        roi = frames[index][420:580, 250:910]
        hsv = cv.cvtColor(roi, cv.COLOR_BGR2HSV)
        mask = ((hsv[:, :, 0] >= 3) & (hsv[:, :, 0] <= 30) &
                (hsv[:, :, 1] >= 115) & (hsv[:, :, 2] >= 150))
        yy, xx = np.where(mask)
        rows.append({"frame": index, "pixels": int(mask.sum()),
                     "center_x": None if len(xx) < 12 else int(np.median(xx) + 250),
                     "center_y": None if len(yy) < 12 else int(np.median(yy) + 420)})
    active = [r for r in rows if r["pixels"] >= 12]
    jumps = [abs(a["center_x"] - b["center_x"]) for a, b in zip(active, active[1:])
             if a["center_x"] is not None and b["center_x"] is not None]
    return {"first_active_frame": active[0]["frame"] if active else None,
            "active_frame_count": len(active), "max_center_jump_px": max(jumps, default=None),
            "series": rows,
            "limitation": "orange pixels are only an image cue and do not establish contact or force"}


def integrity(frames: list[np.ndarray]) -> dict:
    small = [cv.resize(frame, (448, 208), interpolation=cv.INTER_AREA) for frame in frames]
    gray = [cv.cvtColor(frame, cv.COLOR_BGR2GRAY) for frame in small]
    duplicate, near_duplicate, adjacent, blur, luma = [], [], [], [], []
    for i, mono in enumerate(gray):
        blur.append(float(cv.Laplacian(mono, cv.CV_32F).var()))
        luma.append(float(mono.mean()))
        if i:
            mae = float(cv.absdiff(small[i - 1], small[i]).mean())
            adjacent.append(mae)
            if np.array_equal(frames[i - 1], frames[i]):
                duplicate.append(i)
            elif 0.0 < mae < 0.025:
                near_duplicate.append(i)
    blur_ratio = np.asarray(blur) / max(float(np.median(blur)), 1e-6)
    exposure = np.abs(np.diff(np.asarray(luma), prepend=luma[0]))
    return {"exact_duplicate_frames": duplicate,
            "near_duplicate_frames": near_duplicate,
            "severe_blur_frames": np.flatnonzero(blur_ratio < 0.28).tolist(),
            "exposure_step_frames": np.flatnonzero(exposure > 10.0).tolist(),
            "adjacent_mae_median": round(float(np.median(adjacent)), 5)}


def appearance(frames: list[np.ndarray], light: list[np.ndarray]) -> dict:
    """Distribution distance to Light, not a claim of photorealism."""
    def features(seq: list[np.ndarray]) -> np.ndarray:
        rows = []
        for frame in seq:
            tile = cv.resize(frame, (224, 104), interpolation=cv.INTER_AREA)
            lab = cv.cvtColor(tile, cv.COLOR_BGR2LAB)
            mono = cv.cvtColor(tile, cv.COLOR_BGR2GRAY)
            rows.append([*lab.reshape(-1, 3).mean(0), *lab.reshape(-1, 3).std(0),
                         cv.Laplacian(mono, cv.CV_32F).var() ** 0.5,
                         np.percentile(mono, 5), np.percentile(mono, 95)])
        return np.asarray(rows, dtype=np.float32)
    a, b = features(frames), features(light)
    scale = np.maximum(np.std(b, axis=0), np.array([3, 3, 3, 2, 2, 2, 3, 3, 3]))
    distance = np.abs(a - b) / scale
    return {"normalized_feature_distance_median": round(float(np.median(distance)), 4),
            "normalized_feature_distance_p90": round(float(np.percentile(distance, 90)), 4),
            "dimensions": ["lab_l", "lab_a", "lab_b", "lab_l_std", "lab_a_std",
                           "lab_b_std", "edge_rms", "luma_p05", "luma_p95"],
            "limitation": "global appearance statistics cannot certify photographic realism"}


def event(code: str, label: str, window: tuple[int, int], track: dict,
          scale: float, claim: str) -> dict:
    severity = cue_severity(track, scale)
    return {"code": code, "object": label, "frame_window": list(window),
            "seconds": [round(window[0] / FPS, 3), round(window[1] / FPS, 3)],
            "severity": severity, "status": "fail" if severity >= 45 else "needs_visual_review",
            "metrics": track, "evidence_scope": claim,
            "not_proven": "identity, geometry, force, material damage and physical correctness"}


def diagnose(video: Path, output: Path, light_path: Path) -> dict:
    frames = decode(video)
    light = decode(light_path)
    tracks = {name: feature_track(frames, box, start, stop)
              for name, (box, start, stop) in WINDOWS.items()}
    events = [
        event("rear_identity_continuity", "rear panel, plate and lamps", (36, 55),
              tracks["rear_identity"], 8.0, "image-space structural continuity cue"),
        event("roof_contact_readability", "roof contact region", (36, 56),
              tracks["roof_contact"], 10.0, "trackability around the expected landing"),
        event("old_damage_continuity", "visible side damage", (55, 95),
              tracks["old_damage"], 5.0, "image-space persistence cue after separation"),
        event("wheel_structure_continuity", "visible wheels and underbody", (30, 56),
              tracks["wheel_structure"], 8.0, "image-space wheel/underbody continuity cue"),
    ]
    appearance_result = appearance(frames, light)
    appearance_score = round(min(100.0, appearance_result["normalized_feature_distance_p90"] * 22.0), 2)
    events.append({
        "code": "light_appearance_distance", "object": "whole frame appearance",
        "frame_window": [0, 95], "seconds": [0.0, round(95 / FPS, 3)],
        "severity": appearance_score,
        "status": "fail" if appearance_score >= 45 else "needs_visual_review",
        "metrics": appearance_result,
        "evidence_scope": "distance of global colour, contrast, edge and luma distributions from Light",
        "not_proven": "photographic realism, material correctness or observer preference",
    })
    basic = integrity(frames)
    if basic["exact_duplicate_frames"] or basic["near_duplicate_frames"] or basic["severe_blur_frames"]:
        severity = 100.0
    else:
        severity = max(item["severity"] for item in events)
    experiment_targets = {
        "rear_identity_continuity": "provide one projected rear structure and keep plate/lamp topology bound to it",
        "roof_contact_readability": "provide a visible target contact contour and post-load roof shape, including occlusion order",
        "old_damage_continuity": "freeze unloaded damage in vehicle coordinates and expose only newly loaded regions",
        "wheel_structure_continuity": "bind wheel centres, axles and underbody visibility to one projected 3D structure",
        "light_appearance_distance": "preserve Light colour, contrast, edge and luma distributions while changing geometry",
    }
    failing = [item for item in sorted(events, key=lambda item: item["severity"], reverse=True)
               if item["status"] == "fail"]
    report = {
        "schema": "foundry-diagnosis-v1", "frozen_revision": "1",
        "media": {"file": video.name, "sha256": digest(video), "frames": FRAMES,
                  "fps": FPS, "width": SIZE[0], "height": SIZE[1]},
        "reference": {"role": "Light appearance baseline", "sha256": digest(light_path)},
        "overall_severity": severity,
        "disposition": "fail" if severity >= 45 else "needs_visual_review",
        "ranked_problems": sorted(events, key=lambda item: item["severity"], reverse=True),
        "integrity": basic, "landing_image_cue": ground_orange(frames),
        "appearance_distance_to_light": appearance_result,
        "actionable_feedback": [
            {"rank": rank, "code": item["code"], "severity": item["severity"],
             "worst_frames": item["metrics"].get("worst_frames", []),
             "next_observable": experiment_targets[item["code"]],
             "must_hold_fixed": "camera, timing, Light appearance source, evaluator and four-second duration"}
            for rank, item in enumerate(failing, 1)
        ],
        "decision_rule": "coverage loss increases severity; optical flow never certifies semantics or physics",
        "mandatory_visual_review": [
            "one vehicle remains one vehicle", "one continuous load-bearing roof contact is visible",
            "damage changes only under a new local load", "wheel and underbody topology remains coherent",
            "the result retains Light's photographic appearance",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--light", type=Path, default=DEFAULT_LIGHT)
    args = parser.parse_args()
    if not args.video.is_file() or not args.light.is_file():
        parser.error("video and Light reference must exist")
    report = diagnose(args.video, args.output, args.light)
    print(json.dumps({"disposition": report["disposition"],
                      "overall_severity": report["overall_severity"],
                      "worst": report["ranked_problems"][0]["code"]}))


if __name__ == "__main__":
    main()
