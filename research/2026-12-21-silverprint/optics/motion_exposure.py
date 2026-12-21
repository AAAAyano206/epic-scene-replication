#!/usr/bin/env python3
"""Apply a 120 Hz trajectory-derived exposure to a matching 24 fps picture.

For every delivery frame, optical flow from the physical centre sample to the
adjacent 120 Hz samples supplies image-space motion.  The generated centre
frame is warped to those sample times and integrated.  Forward/backward flow
consistency rejects disocclusions, preventing the common multiple-edge ghost.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import cv2 as cv
import numpy as np


WIDTH, HEIGHT = 1344, 624
DELIVERY_FPS = 24
SOURCE_FPS = 120
SOURCE_FRAMES = 480
DELIVERY_FRAMES = 96


def open_video(path: Path, fps: int, frames: int) -> cv.VideoCapture:
    capture = cv.VideoCapture(str(path))
    if not capture.isOpened():
        raise RuntimeError(f"could not open {path}")
    assert int(round(capture.get(cv.CAP_PROP_FPS))) == fps, path
    assert int(capture.get(cv.CAP_PROP_FRAME_COUNT)) == frames, path
    assert int(capture.get(cv.CAP_PROP_FRAME_WIDTH)) == WIDTH, path
    assert int(capture.get(cv.CAP_PROP_FRAME_HEIGHT)) == HEIGHT, path
    return capture


def read_greys_half(path: Path) -> list[np.ndarray]:
    """Keep the 120 Hz source below 100 MiB on the local workstation."""
    capture = open_video(path, SOURCE_FPS, SOURCE_FRAMES)
    images = []
    for index in range(SOURCE_FRAMES):
        ok, image = capture.read()
        if not ok:
            raise RuntimeError(f"decode failed at frame {index}: {path}")
        images.append(grey_half(image))
    capture.release()
    return images


def grey_half(image: np.ndarray) -> np.ndarray:
    grey = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
    return cv.resize(grey, (WIDTH // 2, HEIGHT // 2), interpolation=cv.INTER_AREA)


def flow_pair(target: np.ndarray, centre: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    # The first field maps a target-time output pixel back into the centre image.
    target_to_centre = cv.calcOpticalFlowFarneback(target, centre, None, 0.5, 4, 25, 3, 7, 1.35, 0)
    centre_to_target = cv.calcOpticalFlowFarneback(centre, target, None, 0.5, 4, 25, 3, 7, 1.35, 0)
    hh, ww = target.shape
    gx, gy = np.meshgrid(np.arange(ww, dtype=np.float32), np.arange(hh, dtype=np.float32))
    cx = gx + target_to_centre[..., 0]
    cy = gy + target_to_centre[..., 1]
    reverse_x = cv.remap(centre_to_target[..., 0], cx, cy, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)
    reverse_y = cv.remap(centre_to_target[..., 1], cx, cy, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)
    error = np.hypot(target_to_centre[..., 0] + reverse_x, target_to_centre[..., 1] + reverse_y)
    confidence = np.clip(1.0 - error / 1.65, 0.0, 1.0)
    return target_to_centre, confidence, error


def warp_centre(image: np.ndarray, flow_half: np.ndarray) -> np.ndarray:
    flow = cv.resize(flow_half, (WIDTH, HEIGHT), interpolation=cv.INTER_LINEAR) * 2.0
    gx, gy = np.meshgrid(np.arange(WIDTH, dtype=np.float32), np.arange(HEIGHT, dtype=np.float32))
    return cv.remap(image, gx + flow[..., 0], gy + flow[..., 1], cv.INTER_CUBIC, borderMode=cv.BORDER_REPLICATE)


def writer(path: Path) -> subprocess.Popen:
    path.parent.mkdir(parents=True, exist_ok=True)
    return subprocess.Popen(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
            "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(DELIVERY_FPS),
            "-i", "-", "-an", "-c:v", "libx264", "-threads", "3", "-crf", "14",
            "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_trc", "bt709",
            "-color_primaries", "bt709", "-movflags", "+faststart", str(path),
        ],
        stdin=subprocess.PIPE,
    )


def integrate_physical_direct(path: Path, output: Path) -> None:
    """Integrate independently rendered 120 Hz colours with the same shutter."""
    capture = open_video(path, SOURCE_FPS, SOURCE_FRAMES)
    process = writer(output)
    assert process.stdin is not None
    cache: dict[int, np.ndarray] = {}
    for frame in range(DELIVERY_FRAMES):
        centre = frame * 5
        indices = [max(0, centre - 1), centre, min(SOURCE_FRAMES - 1, centre + 1)]
        images = []
        for index in indices:
            if index not in cache:
                capture.set(cv.CAP_PROP_POS_FRAMES, index)
                ok, image = capture.read()
                if not ok:
                    raise RuntimeError(f"decode failed at frame {index}: {path}")
                cache[index] = image
            images.append(cache[index])
        exposure = (
            images[0].astype(np.float32)
            + 4.0 * images[1].astype(np.float32)
            + images[2].astype(np.float32)
        ) / 6.0
        process.stdin.write(np.clip(exposure, 0, 255).astype(np.uint8).tobytes())
        # All future centres are at least five samples away.
        cache = {key: value for key, value in cache.items() if key >= centre + 1}
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    capture.release()


def integrate(physical_grey: list[np.ndarray], picture_path: Path, output: Path) -> dict:
    picture_capture = open_video(picture_path, DELIVERY_FPS, DELIVERY_FRAMES)
    process = writer(output)
    assert process.stdin is not None
    rows = []
    # Simpson quadrature at -1, 0 and +1 physical samples spans 16.667 ms,
    # equivalent to a 144-degree shutter at 24 fps.
    weights = ((-1, 1.0), (0, 4.0), (1, 1.0))
    for frame in range(DELIVERY_FRAMES):
        ok, picture = picture_capture.read()
        if not ok:
            raise RuntimeError(f"decode failed at frame {frame}: {picture_path}")
        centre_index = frame * 5
        centre_grey = physical_grey[centre_index]
        numerator = picture.astype(np.float32) * 4.0
        denominator = np.full((HEIGHT, WIDTH, 1), 4.0, np.float32)
        valid_fractions = []
        flow_p90 = []
        consistency_p90 = []
        for offset, weight in weights:
            if offset == 0:
                continue
            target_index = int(np.clip(centre_index + offset, 0, SOURCE_FRAMES - 1))
            if target_index == centre_index:
                continue
            flow, confidence_half, error = flow_pair(physical_grey[target_index], centre_grey)
            warped = warp_centre(picture, flow)
            confidence = cv.resize(confidence_half, (WIDTH, HEIGHT), interpolation=cv.INTER_LINEAR)[..., None]
            # Smooth confidence changes keep rejected occlusions from forming hard seams.
            confidence = cv.GaussianBlur(confidence, (0, 0), 0.9)[..., None] if confidence.ndim == 2 else cv.GaussianBlur(confidence, (0, 0), 0.9)
            if confidence.ndim == 2:
                confidence = confidence[..., None]
            numerator += warped.astype(np.float32) * confidence * weight
            denominator += confidence * weight
            magnitude = np.linalg.norm(flow, axis=2) * 2.0
            valid_fractions.append(float(np.mean(confidence_half > 0.25)))
            flow_p90.append(float(np.percentile(magnitude, 90)))
            consistency_p90.append(float(np.percentile(error, 90) * 2.0))
        integrated = np.clip(numerator / np.maximum(denominator, 1e-5), 0, 255).astype(np.uint8)
        process.stdin.write(integrated.tobytes())
        rows.append(
            {
                "frame": frame,
                "time_seconds": frame / DELIVERY_FPS,
                "valid_fraction": float(np.mean(valid_fractions)) if valid_fractions else 1.0,
                "flow_p90_full_resolution_px_per_8_33ms": float(np.mean(flow_p90)) if flow_p90 else 0.0,
                "roundtrip_error_p90_full_resolution_px": float(np.mean(consistency_p90)) if consistency_p90 else 0.0,
            }
        )
        if frame % 24 == 0:
            print(f"integrate {frame:02d}/{DELIVERY_FRAMES}", flush=True)
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    picture_capture.release()
    return {
        "schema": "silverprint-trajectory-exposure-v1",
        "source_fps": SOURCE_FPS,
        "delivery_fps": DELIVERY_FPS,
        "shutter_degrees": 144,
        "exposure_seconds": 1 / 60,
        "temporal_samples": [-1, 0, 1],
        "temporal_weights": [1, 4, 1],
        "method": "physical target-to-centre optical flow, Simpson integration, forward/backward occlusion rejection",
        "frames": rows,
        "summary": {
            "valid_fraction_mean": float(np.mean([row["valid_fraction"] for row in rows])),
            "flow_p90_mean": float(np.mean([row["flow_p90_full_resolution_px_per_8_33ms"] for row in rows])),
            "roundtrip_error_p90_mean": float(np.mean([row["roundtrip_error_p90_full_resolution_px"] for row in rows])),
        },
        "limits": [
            "The generated frame contains one appearance sample; subframes are trajectory-derived warps, not independently rendered materials.",
            "Disocclusions rejected by consistency fall back toward the centre sample.",
            "This is an image-space camera exposure model and does not alter vehicle dynamics.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--physical-120", type=Path, required=True)
    parser.add_argument("--picture-24", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--physical-output", type=Path)
    args = parser.parse_args()
    physical = read_greys_half(args.physical_120)
    report = integrate(physical, args.picture_24, args.output)
    if args.physical_output:
        integrate_physical_direct(args.physical_120, args.physical_output)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    cv.setNumThreads(1)
    main()
