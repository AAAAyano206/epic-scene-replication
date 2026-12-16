#!/usr/bin/env python3
"""Add continuity stripes to frames 91..136 of the source shot.

The effect is deliberately limited to two hand-calibrated vehicle planes.  The
windshield, grille, lamps and bodywork outside those planes are never sampled
into the matte.  The hood layer begins only after the foreground car has cleared
the calibrated surface.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "calibration.json"
OUTPUT_PATH = HERE / "link-final.mp4"


def load_config(path: Path = CONFIG_PATH) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    data["source"] = (path.parent / data["source"]).resolve()
    return data


def interpolated_quad(keyframes: dict[str, list[list[float]]], frame_no: int) -> np.ndarray:
    keys = sorted(int(key) for key in keyframes)
    if frame_no <= keys[0]:
        return np.asarray(keyframes[str(keys[0])], np.float32)
    if frame_no >= keys[-1]:
        return np.asarray(keyframes[str(keys[-1])], np.float32)
    right = next(key for key in keys if key >= frame_no)
    left = max(key for key in keys if key <= frame_no)
    if right == left:
        return np.asarray(keyframes[str(left)], np.float32)
    amount = (frame_no - left) / (right - left)
    a = np.asarray(keyframes[str(left)], np.float32)
    b = np.asarray(keyframes[str(right)], np.float32)
    return a * (1.0 - amount) + b * amount


def foreground_blue_keepout(frame: np.ndarray) -> np.ndarray:
    """Return a conservative matte for the cyan foreground coupe."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    # The car is cyan/blue; the high saturation requirement excludes overcast sky.
    matte = cv2.inRange(hsv, np.array([78, 42, 70]), np.array([112, 255, 255]))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    matte = cv2.morphologyEx(matte, cv2.MORPH_CLOSE, kernel)
    return cv2.dilate(matte, kernel, iterations=1)


def canonical_stripes(width: int, height: int, fractions: list[list[float]]) -> np.ndarray:
    matte = np.zeros((height, width), np.float32)
    for left, right in fractions:
        x0 = int(round(left * width))
        x1 = int(round(right * width))
        matte[:, x0:x1] = 1.0
    # Less than a pixel in output space: paint edge, not a glow.
    return cv2.GaussianBlur(matte, (0, 0), 0.65)


def warp_surface_matte(shape: tuple[int, int], quad: np.ndarray, fractions: list[list[float]]) -> np.ndarray:
    source_width, source_height = 400, 120
    canonical = canonical_stripes(source_width, source_height, fractions)
    source_quad = np.float32(
        [[0, 0], [source_width - 1, 0], [source_width - 1, source_height - 1], [0, source_height - 1]]
    )
    transform = cv2.getPerspectiveTransform(source_quad, quad.astype(np.float32))
    height, width = shape
    return cv2.warpPerspective(
        canonical,
        transform,
        (width, height),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    )


def apply_stripes(frame: np.ndarray, frame_no: int, config: dict) -> np.ndarray:
    if frame_no < int(config["reveal_frame"]):
        return frame.copy()

    height, width = frame.shape[:2]
    combined = np.zeros((height, width), np.float32)
    for keyframes in config["surfaces"].values():
        if frame_no < min(int(key) for key in keyframes):
            continue
        quad = interpolated_quad(keyframes, frame_no)
        combined = np.maximum(combined, warp_surface_matte((height, width), quad, config["stripe_fractions"]))

    # The hood is not enabled until frame 112, when the blue coupe has cleared
    # the calibrated black-car surface.  A colour-key matte would mistake the
    # hood's blue sky reflections for foreground and break the bands apart.
    combined = np.clip(combined * 0.92, 0.0, 0.92)

    # Cool off-white paint, modulated by the original surface to retain wet-road
    # reflections and hood/roof curvature instead of producing flat stickers.
    source = frame.astype(np.float32)
    luma = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
    light = np.clip(177.0 + 0.19 * luma, 177.0, 219.0)
    paint = np.dstack((light + 4.0, light + 2.0, light))
    textured_paint = 0.18 * source + 0.82 * paint
    alpha = combined[..., None]
    result = source * (1.0 - alpha) + textured_paint * alpha
    return np.clip(result, 0, 255).astype(np.uint8)


def encode_video(config: dict, output: Path) -> None:
    source = Path(config["source"])
    first = int(config["first_frame"])
    last = int(config["last_frame"])
    fps = int(config["fps"])
    cap = cv2.VideoCapture(str(source))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open source: {source}")
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, first)

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="stripe-", dir=output.parent) as temp_dir:
        silent = Path(temp_dir) / "silent.mp4"
        command = [
            "ffmpeg", "-v", "error", "-threads", "1", "-f", "rawvideo",
            "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", str(fps),
            "-i", "-", "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "13",
            "-pix_fmt", "yuv420p", "-threads", "1", "-y", str(silent),
        ]
        process = subprocess.Popen(command, stdin=subprocess.PIPE)
        assert process.stdin is not None
        written = 0
        try:
            for frame_no in range(first, last + 1):
                ok, frame = cap.read()
                if not ok:
                    raise RuntimeError(f"source ended at frame {frame_no}")
                process.stdin.write(apply_stripes(frame, frame_no, config).tobytes())
                written += 1
        finally:
            cap.release()
            process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError("video encoder failed")
        expected = last - first + 1
        if written != expected:
            raise RuntimeError(f"wrote {written} frames, expected {expected}")

        start_seconds = first / fps
        duration_seconds = expected / fps
        mux = [
            "ffmpeg", "-v", "error", "-threads", "1", "-i", str(silent),
            "-ss", f"{start_seconds:.9f}", "-t", f"{duration_seconds:.9f}", "-i", str(source),
            "-map", "0:v:0", "-map", "1:a:0?", "-c:v", "copy", "-c:a", "aac",
            "-b:a", "192k", "-t", f"{duration_seconds:.9f}",
            "-movflags", "+faststart", "-y", str(output),
        ]
        subprocess.run(mux, check=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    config = load_config(args.config)
    encode_video(config, args.output.resolve())


if __name__ == "__main__":
    main()
