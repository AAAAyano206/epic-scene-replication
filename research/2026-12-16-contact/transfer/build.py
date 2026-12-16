#!/usr/bin/env python3
"""Carry a restrained yellow paint transfer from shot 87 into shots 88 and 89."""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCES = {
    "entry": ROOT / "research/2026-12-16-structure/tail/entry-wide.mp4",
    "roll": ROOT / "research/2026-12-16-contact/roll/roll.mp4",
}
FRAME_COUNTS = {"entry": 46, "roll": 226}
FPS = 24
WIDTH = 1638
HEIGHT = 768

# Screen-space coordinates are the same physical right-front outer corner.
# The transfer is omitted while too distant and faded out once rollover hides
# the fender behind the tyre and bumper.
TRACKS = {
    "entry": {
        0: (0.0, 0.0, 0.0, 0.0),
        28: (611.0, 416.0, 4.0, -5.0),
        30: (598.0, 416.0, 5.0, -5.0),
        35: (556.0, 416.0, 7.5, -4.0),
        40: (500.0, 420.0, 10.5, -3.0),
        45: (424.0, 424.0, 13.0, -2.0),
    },
    "roll": {
        0: (403.0, 424.0, 13.2, -2.0),
        8: (424.0, 430.0, 14.0, 0.0),
        16: (502.0, 448.0, 15.0, 4.0),
        24: (544.0, 468.0, 15.5, 10.0),
        30: (554.0, 488.0, 15.0, 17.0),
        34: (563.0, 500.0, 12.0, 24.0),
        39: (590.0, 530.0, 0.0, 31.0),
        225: (0.0, 0.0, 0.0, 0.0),
    },
}


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def smoothstep(value: np.ndarray | float) -> np.ndarray | float:
    value = np.clip(value, 0.0, 1.0)
    return value * value * (3.0 - 2.0 * value)


def track(name: str, frame_number: int) -> tuple[float, float, float, float]:
    values = TRACKS[name]
    keys = sorted(values)
    if frame_number <= keys[0]:
        return values[keys[0]]
    if frame_number >= keys[-1]:
        return values[keys[-1]]
    upper = next(key for key in keys if key >= frame_number)
    lower = keys[keys.index(upper) - 1]
    amount = float(smoothstep((frame_number - lower) / (upper - lower)))
    first = np.asarray(values[lower], np.float32)
    second = np.asarray(values[upper], np.float32)
    return tuple((first * (1.0 - amount) + second * amount).tolist())


def paint_transfer(frame: np.ndarray, name: str, frame_number: int) -> tuple[np.ndarray, dict[str, float]]:
    center_x, center_y, length, angle_degrees = track(name, frame_number)
    if length < 1.5:
        return frame, {"x": center_x, "y": center_y, "length": length, "changed_pixels": 0.0}
    radians = math.radians(angle_degrees)
    tangent = np.array((math.cos(radians), math.sin(radians)), np.float32)
    normal = np.array((-tangent[1], tangent[0]), np.float32)
    center = np.array((center_x, center_y), np.float32)
    yellow = np.zeros((HEIGHT, WIDTH), np.uint8)
    abrasion = np.zeros_like(yellow)

    # Three interrupted micro-streaks preserve black gaps and photographed
    # texture.  Their position is deterministic and changes only by projection.
    segments = ((-0.48, -0.12), (-0.02, 0.27), (0.34, 0.50))
    for row, offset in enumerate((-0.24, 0.08, 0.31)):
        for start, end in segments:
            if (row + int((start + 0.5) * 10)) % 3 == 1:
                continue
            p0 = center + tangent * (length * start) + normal * (length * offset * 0.23)
            p1 = center + tangent * (length * end) + normal * (length * offset * 0.23)
            cv2.line(yellow, tuple(np.int32(np.round(p0))), tuple(np.int32(np.round(p1))), 255, 1, cv2.LINE_AA)
    p0 = center - tangent * length * 0.54 - normal * length * 0.08
    p1 = center + tangent * length * 0.50 + normal * length * 0.10
    cv2.line(abrasion, tuple(np.int32(np.round(p0))), tuple(np.int32(np.round(p1))), 210, 1, cv2.LINE_AA)
    yellow_f = cv2.GaussianBlur(yellow, (0, 0), 0.48).astype(np.float32) / 255.0
    abrasion_f = cv2.GaussianBlur(abrasion, (0, 0), 0.55).astype(np.float32) / 255.0

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
    black_paint = smoothstep((146.0 - gray) / 78.0)
    alpha_yellow = yellow_f * black_paint * 0.52
    alpha_abrasion = abrasion_f * black_paint * 0.22
    result = frame.astype(np.float32)
    # Neutral abrasion first, then a low-saturation yellow transfer.  Source
    # luminance remains dominant so the result reads as rubbed paint, not a decal.
    neutral = np.stack((gray * 0.90 + 16.0,) * 3, axis=-1)
    transfer = np.empty_like(result)
    transfer[..., 0] = gray * 0.35 + 20.0
    transfer[..., 1] = gray * 0.55 + 65.0
    transfer[..., 2] = gray * 0.62 + 90.0
    result = result * (1.0 - alpha_abrasion[..., None]) + neutral * alpha_abrasion[..., None]
    result = result * (1.0 - alpha_yellow[..., None]) + transfer * alpha_yellow[..., None]
    changed = np.count_nonzero(np.maximum(alpha_yellow, alpha_abrasion) > 0.01)
    return np.uint8(np.clip(result, 0, 255)), {
        "x": round(center_x, 3),
        "y": round(center_y, 3),
        "length": round(length, 3),
        "angle_degrees": round(angle_degrees, 3),
        "changed_pixels": float(changed),
    }


def render(name: str) -> dict[str, object]:
    source = SOURCES[name]
    output = HERE / f"{name}.mp4"
    capture = cv2.VideoCapture(str(source), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    observed = (int(capture.get(3)), int(capture.get(4)), round(capture.get(5)), int(capture.get(7)))
    expected = (WIDTH, HEIGHT, FPS, FRAME_COUNTS[name])
    if observed != expected:
        raise ValueError(f"unexpected {name} source {observed}")
    encoder = subprocess.Popen(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
            "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "-",
            "-an", "-c:v", "libx264", "-threads", "2", "-preset", "fast", "-crf", "12",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
        ],
        stdin=subprocess.PIPE,
    )
    observations = []
    for frame_number in range(FRAME_COUNTS[name]):
        ok, frame = capture.read()
        if not ok:
            raise RuntimeError(f"{name} decode ended at {frame_number}")
        result, observation = paint_transfer(frame, name, frame_number)
        if encoder.stdin is None:
            raise RuntimeError("encoder pipe unavailable")
        encoder.stdin.write(result.tobytes())
        observations.append({"frame": frame_number, **observation})
    if capture.read()[0]:
        raise RuntimeError(f"{name} source has extra frames")
    capture.release()
    if encoder.stdin is None:
        raise RuntimeError("encoder pipe unavailable")
    encoder.stdin.close()
    if encoder.wait() != 0:
        raise RuntimeError(f"{name} encode failed")
    return {
        "source": str(source.relative_to(ROOT)),
        "source_sha256": digest(source),
        "output": output.name,
        "output_sha256": digest(output),
        "size": [WIDTH, HEIGHT],
        "fps": FPS,
        "frames": FRAME_COUNTS[name],
        "painted_frames": [item["frame"] for item in observations if item["changed_pixels"] > 0],
        "observations": [item for item in observations if item["frame"] in (0, 28, 30, 35, 40, 45)],
    }


def main() -> None:
    cv2.setNumThreads(1)
    report = {name: render(name) for name in ("entry", "roll")}
    (HERE / "build.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({name: {key: values[key] for key in ("output", "output_sha256", "frames")} for name, values in report.items()}, indent=2))


if __name__ == "__main__":
    main()
