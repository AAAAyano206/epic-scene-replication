#!/usr/bin/env python3
"""Calibrate a vehicle-motion continuity check with public HEE trajectories.

The source data stays in ``.runtime/rail-data``.  The repository receives only
aggregate statistics and this reproducible evaluator.  HEE positions are noisy
drone observations, so the detector learns conservative thresholds from one
recording and reports held-out false positives on another recording.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import time
from collections import defaultdict
from pathlib import Path

EARTH_RADIUS_M = 6_371_000.0
WINDOW = 150
OUTPUT_FRAMES = 144
MOVIE_FPS = 24.0


def sha256(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    position = fraction * (len(ordered) - 1)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def load_tracks(path: Path) -> tuple[dict[tuple[int, int], list[dict]], int]:
    tracks: dict[tuple[int, int], list[dict]] = defaultdict(list)
    malformed = 0
    with path.open(newline="") as source:
        for row in csv.DictReader(source, delimiter="\t"):
            try:
                item = {
                    "frame": int(row["frameid"]),
                    "lat": float(row["latitude"]),
                    "lon": float(row["longitude"]),
                    "speed_kmh": float(row["speed"]),
                }
                key = int(row["videoid"]), int(row["objectid"])
            except (KeyError, TypeError, ValueError):
                malformed += 1
                continue
            tracks[key].append(item)
    for values in tracks.values():
        values.sort(key=lambda item: item["frame"])
    return tracks, malformed


def is_consecutive(track: list[dict]) -> bool:
    return all(b["frame"] == a["frame"] + 1 for a, b in zip(track, track[1:]))


def metric_track(track: list[dict]) -> list[dict]:
    latitude0 = math.radians(track[0]["lat"])
    longitude0 = math.radians(track[0]["lon"])
    cosine = math.cos(latitude0)
    result = []
    for item in track:
        result.append(
            {
                "frame": item["frame"],
                "x": EARTH_RADIUS_M * (math.radians(item["lon"]) - longitude0) * cosine,
                "y": EARTH_RADIUS_M * (math.radians(item["lat"]) - latitude0),
                "speed_kmh": item["speed_kmh"],
            }
        )
    return result


def inferred_period(track: list[dict]) -> list[float]:
    periods = []
    metric = metric_track(track)
    for a, b in zip(metric, metric[1:]):
        speed = (a["speed_kmh"] + b["speed_kmh"]) / 7.2
        distance = math.hypot(b["x"] - a["x"], b["y"] - a["y"])
        if 5.0 < speed < 55.0 and 0.05 < distance < 3.0:
            periods.append(distance / speed)
    return periods


def median_step(points: list[tuple[float, float]]) -> float:
    distances = [math.dist(a, b) for a, b in zip(points, points[1:])]
    return max(statistics.median(distances), 0.02)


def features(points: list[tuple[float, float]]) -> list[dict]:
    """Return scale-free pace and acceleration residuals for every output frame."""
    nominal = median_step(points)
    steps = [(0.0, 0.0)] + [
        (b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:])
    ]
    output = []
    for index in range(len(points)):
        pace = abs(math.hypot(*steps[index]) / nominal - 1.0) if index else 0.0
        if index < 2:
            acceleration = 0.0
        else:
            acceleration = math.hypot(
                steps[index][0] - steps[index - 1][0],
                steps[index][1] - steps[index - 1][1],
            ) / nominal
        output.append({"frame": index, "pace": pace, "acceleration": acceleration})
    return output


def select_windows(tracks: dict, video: int, limit: int) -> list[tuple[tuple[int, int], list[dict]]]:
    candidates = []
    for key, raw in tracks.items():
        if key[0] != video or len(raw) < WINDOW or not is_consecutive(raw):
            continue
        start = max(0, (len(raw) - WINDOW) // 2)
        candidates.append((key, metric_track(raw[start : start + WINDOW])))
    candidates.sort(key=lambda item: item[0][1])
    if len(candidates) <= limit:
        return candidates
    return [candidates[round(i * (len(candidates) - 1) / (limit - 1))] for i in range(limit)]


def points(window: list[dict], mapping: list[int] | None = None) -> list[tuple[float, float]]:
    indices = mapping if mapping is not None else list(range(OUTPUT_FRAMES))
    return [(window[index]["x"], window[index]["y"]) for index in indices]


def add_lateral_spikes(source: list[tuple[float, float]], amount: float = 0.75) -> list[tuple[float, float]]:
    result = source.copy()
    for index in (48, 96):
        before, after = result[index - 2], result[index + 2]
        dx, dy = after[0] - before[0], after[1] - before[1]
        length = max(math.hypot(dx, dy), 1e-6)
        result[index] = (result[index][0] - dy / length * amount, result[index][1] + dx / length * amount)
    return result


def clusters(flags: list[int]) -> list[list[int]]:
    groups: list[list[int]] = []
    for frame in flags:
        if not groups or frame > groups[-1][-1] + 2:
            groups.append([frame])
        else:
            groups[-1].append(frame)
    return groups


def detect(sequence: list[tuple[float, float]], thresholds: dict[str, float]) -> list[list[int]]:
    flags = [
        item["frame"]
        for item in features(sequence)
        if item["pace"] > thresholds["pace"]
        or item["acceleration"] > thresholds["acceleration"]
    ]
    return clusters(flags)


def score_events(detected: list[list[int]], expected: list[int], tolerance: int = 2) -> tuple[int, int, int]:
    used: set[int] = set()
    true_positive = 0
    for target in expected:
        for index, cluster in enumerate(detected):
            if index in used:
                continue
            if any(abs(frame - target) <= tolerance for frame in cluster):
                used.add(index)
                true_positive += 1
                break
    return true_positive, len(expected) - true_positive, len(detected) - len(used)


def resample_world_track(window: list[dict], source_fps: float) -> list[dict]:
    """Create a 24 fps world-coordinate interface while retaining real timing."""
    duration = (len(window) - 1) / source_fps
    result = []
    for frame in range(OUTPUT_FRAMES):
        time_s = frame / MOVIE_FPS
        source = min(time_s * source_fps, len(window) - 1)
        low = int(source)
        high = min(low + 1, len(window) - 1)
        weight = source - low
        x = window[low]["x"] * (1.0 - weight) + window[high]["x"] * weight
        y = window[low]["y"] * (1.0 - weight) + window[high]["y"] * weight
        if result:
            dx, dy = x - result[-1]["x_m"], y - result[-1]["y_m"]
            yaw = math.atan2(dy, dx)
        else:
            yaw = 0.0
        result.append({"frame": frame, "time_s": round(time_s, 6), "x_m": x, "y_m": y, "yaw_rad": yaw})
    result[0]["yaw_rad"] = result[1]["yaw_rad"]
    assert result[-1]["time_s"] <= duration + 1.0 / source_fps
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path(".runtime/rail-data/hee-sample.csv"))
    parser.add_argument("--results", type=Path, default=Path("research/2026-12-16-rail/benchmark/results.json"))
    parser.add_argument("--world-output", type=Path, default=Path(".runtime/rail-data/world-track.json"))
    parser.add_argument(
        "--check-world",
        type=Path,
        help="Optional rail-world-track-v1 JSON to check with the calibrated thresholds",
    )
    args = parser.parse_args()
    started = time.monotonic()
    tracks, malformed = load_tracks(args.source)
    calibration = select_windows(tracks, video=2, limit=160)
    held_out = select_windows(tracks, video=3, limit=160)
    assert len(calibration) >= 100 and len(held_out) >= 100

    period_samples = []
    for _, raw in calibration + held_out:
        # Reconstruct the minimal row shape needed for the inference helper.
        step_distance = [math.dist((a["x"], a["y"]), (b["x"], b["y"])) for a, b in zip(raw, raw[1:])]
        for distance, item in zip(step_distance, raw):
            speed = item["speed_kmh"] / 3.6
            if 5.0 < speed < 55.0 and 0.05 < distance < 3.0:
                period_samples.append(distance / speed)
    period = statistics.median(period_samples)
    source_fps = 1.0 / period

    calibration_features = []
    for _, window in calibration:
        calibration_features.extend(features(points(window))[2:])
    thresholds = {
        "pace": percentile([item["pace"] for item in calibration_features], 0.999),
        "acceleration": percentile([item["acceleration"] for item in calibration_features], 0.999),
    }

    clean_flags = 0
    clean_frames = 0
    clean_events = 0
    skip_total = [0, 0, 0]
    lateral_total = [0, 0, 0]
    examples = []
    skip_mapping = [min(frame + frame // 24, WINDOW - 1) for frame in range(OUTPUT_FRAMES)]
    skip_expected = [24, 48, 72, 96, 120]
    lateral_expected = [48, 96]
    for key, window in held_out:
        clean = points(window)
        clean_detection = detect(clean, thresholds)
        clean_events += len(clean_detection)
        clean_flags += sum(len(group) for group in clean_detection)
        clean_frames += len(clean)

        skipped = detect(points(window, skip_mapping), thresholds)
        lateral = detect(add_lateral_spikes(clean), thresholds)
        skip_score = score_events(skipped, skip_expected)
        lateral_score = score_events(lateral, lateral_expected)
        skip_total = [a + b for a, b in zip(skip_total, skip_score)]
        lateral_total = [a + b for a, b in zip(lateral_total, lateral_score)]
        if len(examples) < 3:
            examples.append(
                {
                    "track": {"video": key[0], "object": key[1]},
                    "clean_events": clean_detection,
                    "skip_events": skipped,
                    "lateral_events": lateral,
                }
            )

    world_key, world_window = min(
        held_out,
        key=lambda item: abs(statistics.median(row["speed_kmh"] for row in item[1]) - 90.0),
    )
    world = {
        "schema": "rail-world-track-v1",
        "source": {"dataset": "HEE", "video": world_key[0], "object": world_key[1]},
        "coordinate_system": "local metric ENU-like plane, first sample at origin",
        "target_fps": MOVIE_FPS,
        "samples": resample_world_track(world_window, source_fps),
    }
    args.world_output.parent.mkdir(parents=True, exist_ok=True)
    args.world_output.write_text(json.dumps(world, indent=2) + "\n")

    checked_world = None
    if args.check_world:
        candidate = json.loads(args.check_world.read_text())
        if candidate.get("schema") != "rail-world-track-v1":
            raise ValueError("--check-world must use schema rail-world-track-v1")
        candidate_samples = candidate.get("samples", [])
        if len(candidate_samples) < 3:
            raise ValueError("--check-world needs at least three samples")
        candidate_points = [(float(item["x_m"]), float(item["y_m"])) for item in candidate_samples]
        candidate_events = detect(candidate_points, thresholds)
        checked_world = {
            "path": str(args.check_world),
            "sha256": sha256(args.check_world),
            "frames": len(candidate_points),
            "flagged_events": candidate_events,
            "passes_no_discontinuity_gate": not candidate_events,
        }

    def metrics(values: list[int]) -> dict:
        true_positive, false_negative, false_positive = values
        return {
            "true_positive": true_positive,
            "false_negative": false_negative,
            "false_positive": false_positive,
            "recall": true_positive / max(true_positive + false_negative, 1),
            "precision": true_positive / max(true_positive + false_positive, 1),
        }

    report = {
        "question": "Can thresholds calibrated on one HEE recording flag injected temporal skips and one-frame lateral shifts in a held-out recording?",
        "input": {
            "path": str(args.source),
            "sha256": sha256(args.source),
            "bytes": args.source.stat().st_size,
            "rows": sum(len(track) for track in tracks.values()),
            "tracks": len(tracks),
            "malformed_rows": malformed,
            "license": "CC BY-SA 4.0",
            "source_url": "https://github.com/boschresearch/hee_dataset",
            "full_source_lfs_bytes": 575_280_866,
            "sample_note": "Deterministic first-byte sample ending at the last complete row; source observations are noisy.",
        },
        "split": {
            "calibration_video": 2,
            "held_out_video": 3,
            "calibration_windows": len(calibration),
            "held_out_windows": len(held_out),
            "frames_per_window": OUTPUT_FRAMES,
        },
        "timing": {
            "median_observed_period_s": period,
            "inferred_fps": source_fps,
            "movie_fps": MOVIE_FPS,
        },
        "detector": {
            "calibration_quantile": 0.999,
            "thresholds": thresholds,
            "event_merge_gap_frames": 2,
            "match_tolerance_frames": 2,
            "clean_held_out": {
                "flagged_frames": clean_flags,
                "total_frames": clean_frames,
                "frame_false_positive_rate": clean_flags / clean_frames,
                "events": clean_events,
            },
            "skip_one_source_frame_each_second": metrics(skip_total),
            "single_frame_lateral_shift_0_75_m": metrics(lateral_total),
        },
        "injections": {
            "skip_frames": skip_expected,
            "skip_mapping": "source_index = output_index + floor(output_index / 24)",
            "lateral_shift_frames": lateral_expected,
            "lateral_shift_m": 0.75,
        },
        "world_interface": {
            "path": str(args.world_output),
            "sha256": sha256(args.world_output),
            "frames": len(world["samples"]),
            "track": world["source"],
            "median_speed_kmh": statistics.median(row["speed_kmh"] for row in world_window),
        },
        "checked_world": checked_world,
        "examples": examples,
        "limitations": [
            "HEE positions and map are explicitly described by the publisher as partially noisy or distorted.",
            "The detector is a continuity triage tool, not a collision, force, tire-slip, or camera-motion estimator.",
            "Injected defects are controlled synthetic edits and do not estimate failure prevalence in generated video.",
            "Only recordings 2 and 3 from a partial deterministic sample were used; cross-template performance is pending.",
        ],
        "wall_seconds": time.monotonic() - started,
    }
    args.results.parent.mkdir(parents=True, exist_ok=True)
    args.results.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["detector"], indent=2))


if __name__ == "__main__":
    main()
