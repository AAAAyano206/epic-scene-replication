#!/usr/bin/env python3
"""Build a cut-safe quarter-speed collision study with bidirectional dense flow.

Every decoded source frame is emitted. Three motion-compensated frames are
inserted between adjacent frames in the same shot. At a cut, the last frame is
held for the remaining three display intervals instead of estimating motion
between unrelated camera views.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DEFAULT_SOURCE = ROOT / "research/2026-12-16-contact/outputs/guard.mp4"
DEFAULT_OUTPUT = HERE / "collision-quarter.mp4"
FPS = 24
SIZE = (1920, 900)
SHOTS = ((4602, 4759), (4760, 4805), (4806, 5031))
FLOW_SIZE = (960, 450)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def display_path(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def probe(path: Path) -> dict[str, object]:
    payload = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,r_frame_rate,nb_frames,duration",
            "-of",
            "json",
            str(path),
        ],
        text=True,
    )
    return json.loads(payload)["streams"][0]


def dis_flow(gray_a: np.ndarray, gray_b: np.ndarray) -> np.ndarray:
    estimator = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    estimator.setFinestScale(0)
    estimator.setGradientDescentIterations(18)
    estimator.setPatchSize(8)
    estimator.setPatchStride(4)
    estimator.setUseMeanNormalization(True)
    estimator.setUseSpatialPropagation(True)
    return estimator.calc(gray_a, gray_b, None)


def sample(field: np.ndarray, map_x: np.ndarray, map_y: np.ndarray) -> np.ndarray:
    return cv2.remap(
        field,
        map_x,
        map_y,
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )


def confidence(flow_ab: np.ndarray, flow_ba: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    height, width = flow_ab.shape[:2]
    grid_x, grid_y = np.meshgrid(
        np.arange(width, dtype=np.float32), np.arange(height, dtype=np.float32)
    )
    ba_at_b = sample(flow_ba, grid_x + flow_ab[..., 0], grid_y + flow_ab[..., 1])
    ab_at_a = sample(flow_ab, grid_x + flow_ba[..., 0], grid_y + flow_ba[..., 1])
    error_a = np.linalg.norm(flow_ab + ba_at_b, axis=2)
    error_b = np.linalg.norm(flow_ba + ab_at_a, axis=2)
    scale_a = 1.5 + 0.05 * np.linalg.norm(flow_ab, axis=2)
    scale_b = 1.5 + 0.05 * np.linalg.norm(flow_ba, axis=2)
    return np.exp(-np.square(error_a / scale_a)), np.exp(-np.square(error_b / scale_b))


def interpolate(
    frame_a: np.ndarray,
    frame_b: np.ndarray,
    flow_ab: np.ndarray,
    flow_ba: np.ndarray,
    conf_a: np.ndarray,
    conf_b: np.ndarray,
    amount: float,
) -> np.ndarray:
    width, height = SIZE
    flow_a = cv2.resize(flow_ab, SIZE, interpolation=cv2.INTER_LINEAR) * 2.0
    flow_b = cv2.resize(flow_ba, SIZE, interpolation=cv2.INTER_LINEAR) * 2.0
    confidence_a = cv2.resize(conf_a, SIZE, interpolation=cv2.INTER_LINEAR)
    confidence_b = cv2.resize(conf_b, SIZE, interpolation=cv2.INTER_LINEAR)
    grid_x, grid_y = np.meshgrid(
        np.arange(width, dtype=np.float32), np.arange(height, dtype=np.float32)
    )
    warped_a = sample(frame_a, grid_x - amount * flow_a[..., 0], grid_y - amount * flow_a[..., 1])
    warped_b = sample(
        frame_b,
        grid_x + (1.0 - amount) * flow_b[..., 0],
        grid_y + (1.0 - amount) * flow_b[..., 1],
    )

    # Consistency confidence suppresses the view whose correspondence is
    # unreliable. The small floor prevents hard seams in doubly occluded areas.
    weight_a = (1.0 - amount) * np.maximum(confidence_a, 0.035)
    weight_b = amount * np.maximum(confidence_b, 0.035)
    denominator = np.maximum(weight_a + weight_b, 1e-6)
    mixed = (
        warped_a.astype(np.float32) * weight_a[..., None]
        + warped_b.astype(np.float32) * weight_b[..., None]
    ) / denominator[..., None]
    return np.clip(mixed + 0.5, 0, 255).astype(np.uint8)


def writer(output: Path) -> subprocess.Popen:
    return subprocess.Popen(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            "1920x900",
            "-r",
            str(FPS),
            "-i",
            "pipe:0",
            "-an",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-filter_threads",
            "1",
            "-preset",
            "slow",
            "-crf",
            "14",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(output),
        ],
        stdin=subprocess.PIPE,
    )


def build(
    source: Path,
    output: Path,
    offset: int,
    report_path: Path,
    source_label: str | None,
) -> dict[str, object]:
    cv2.setNumThreads(2)
    source_probe = probe(source)
    local_shots = tuple((start - offset, end - offset) for start, end in SHOTS)
    if any(start < 0 or end < start for start, end in local_shots):
        raise RuntimeError(f"offset {offset} does not contain all requested ranges")
    if (
        int(source_probe["width"]) != SIZE[0]
        or int(source_probe["height"]) != SIZE[1]
        or source_probe["r_frame_rate"] != "24/1"
        or int(source_probe["nb_frames"]) < local_shots[-1][1] + 1
    ):
        raise RuntimeError(f"unexpected source stream: {source_probe}")

    output.parent.mkdir(parents=True, exist_ok=True)
    process = writer(output)
    if process.stdin is None:
        raise RuntimeError("cannot open encoder input")
    capture = cv2.VideoCapture(str(source), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    if not capture.isOpened():
        raise RuntimeError(f"cannot decode {source}")

    expected = sum(4 * (end - start + 1) for start, end in SHOTS)
    written = 0
    pair_metrics: list[dict[str, object]] = []
    started = time.monotonic()
    try:
        for shot_number, (start, end) in enumerate(local_shots, 87):
            capture.set(cv2.CAP_PROP_POS_FRAMES, start)
            if int(capture.get(cv2.CAP_PROP_POS_FRAMES)) != start:
                raise RuntimeError(f"cannot seek to frame {start}")
            ok, frame_a = capture.read()
            if not ok or frame_a.shape != (SIZE[1], SIZE[0], 3):
                raise RuntimeError(f"cannot decode frame {start}")

            for source_frame in range(start, end):
                ok, frame_b = capture.read()
                if not ok or frame_b.shape != frame_a.shape:
                    raise RuntimeError(f"cannot decode frame {source_frame + 1}")
                process.stdin.write(frame_a.tobytes())
                written += 1

                small_a = cv2.resize(frame_a, FLOW_SIZE, interpolation=cv2.INTER_AREA)
                small_b = cv2.resize(frame_b, FLOW_SIZE, interpolation=cv2.INTER_AREA)
                gray_a = cv2.cvtColor(small_a, cv2.COLOR_BGR2GRAY)
                gray_b = cv2.cvtColor(small_b, cv2.COLOR_BGR2GRAY)
                flow_ab = dis_flow(gray_a, gray_b)
                flow_ba = dis_flow(gray_b, gray_a)
                conf_a, conf_b = confidence(flow_ab, flow_ba)
                for amount in (0.25, 0.5, 0.75):
                    process.stdin.write(
                        interpolate(frame_a, frame_b, flow_ab, flow_ba, conf_a, conf_b, amount).tobytes()
                    )
                    written += 1

                if source_frame % 24 == 0 or source_frame + 1 == end:
                    pair_metrics.append(
                        {
                            "shot": shot_number,
                            "source_pair": [source_frame + offset, source_frame + offset + 1],
                            "flow_magnitude_p95_low_resolution_pixels": round(
                                float(np.percentile(np.linalg.norm(flow_ab, axis=2), 95)), 4
                            ),
                            "forward_backward_confidence_mean": round(float(conf_a.mean()), 4),
                        }
                    )
                frame_a = frame_b

            # The source frame occupies four display intervals at quarter speed.
            # Repeating only the terminal frame avoids estimating across a cut.
            for _ in range(4):
                process.stdin.write(frame_a.tobytes())
                written += 1
    finally:
        capture.release()
        process.stdin.close()
        status = process.wait()
    if status != 0:
        raise RuntimeError(f"ffmpeg exited with {status}")
    if written != expected:
        raise RuntimeError(f"wrote {written} frames, expected {expected}")

    output_probe = probe(output)
    if int(output_probe["nb_frames"]) != expected or output_probe["r_frame_rate"] != "24/1":
        raise RuntimeError(f"unexpected output stream: {output_probe}")
    report = {
        "source": {
            "path": source_label or display_path(source),
            "sha256": sha256(source),
            "frames": int(source_probe["nb_frames"]),
            "fps": source_probe["r_frame_rate"],
            "size": [int(source_probe["width"]), int(source_probe["height"])],
        },
        "source_ranges_inclusive": [list(shot) for shot in SHOTS],
        "source_timeline_offset": offset,
        "source_local_ranges_inclusive": [list(shot) for shot in local_shots],
        "source_selected_frames": sum(end - start + 1 for start, end in SHOTS),
        "output": {
            "path": display_path(output),
            "sha256": sha256(output),
            "frames": expected,
            "fps": output_probe["r_frame_rate"],
            "duration_s": float(output_probe["duration"]),
            "size": [int(output_probe["width"]), int(output_probe["height"])],
            "audio": False,
        },
        "method": {
            "name": "OpenCV DIS bidirectional dense optical flow",
            "flow_size": list(FLOW_SIZE),
            "render_size": list(SIZE),
            "intermediate_times": [0.25, 0.5, 0.75],
            "occlusion_weight": "forward-backward consistency confidence",
            "cut_policy": "no interpolation across cuts; hold each terminal source frame for four output frames",
            "encoder": "libx264 slow CRF 14 yuv420p",
        },
        "elapsed_s": round(time.monotonic() - started, 3),
        "sampled_pair_metrics": pair_metrics,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--offset",
        type=int,
        default=0,
        help="absolute timeline frame represented by source frame zero",
    )
    parser.add_argument("--report", type=Path)
    parser.add_argument(
        "--source-label",
        help="sanitized source description stored in the public report",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    output = args.output.resolve()
    report = args.report.resolve() if args.report else output.with_suffix(".build.json")
    result = build(args.source.resolve(), output, args.offset, report, args.source_label)
    print(json.dumps(result["output"], indent=2))
