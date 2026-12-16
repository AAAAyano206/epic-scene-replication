#!/usr/bin/env python3
"""Hold the right-side concrete wall through the rollover without touching the car."""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-impact/fragments/outputs/pin-fragments.mp4"
OUTPUT = HERE / "held.mp4"
REPORT = HERE / "metrics.json"
FPS = 24
FRAME_COUNT = 226
ACTIVE_FIRST = 96
FULL_HOLD = 120
PLATE_FIRST = 0
PLATE_LAST = 4


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def smoothstep(value: np.ndarray | float) -> np.ndarray | float:
    value = np.clip(value, 0.0, 1.0)
    return value * value * (3.0 - 2.0 * value)


def read_frames(path: Path) -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    assert int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)) == 1344
    assert int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)) == 768
    assert int(round(capture.get(cv2.CAP_PROP_FPS))) == FPS
    assert int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) == FRAME_COUNT
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    assert len(frames) == FRAME_COUNT
    return frames


def build_wall_plate(frames: list[np.ndarray]) -> np.ndarray:
    """Build a sharp, perspective-correct wall tail from the clean opening."""
    stack = np.stack(frames[PLATE_FIRST : PLATE_LAST + 1]).astype(np.float32)
    clean = np.uint8(np.median(stack, axis=0))
    # Only the clean yellow face is used. Map its original trapezoid to the
    # late-shot wall tail. This gives the repair a vanishing-point join at the
    # native curb and a diagonal base instead of a vertical curtain edge.
    source = np.float32(((1030, 420), (1343, 420), (1180, 767), (1343, 767)))
    target = np.float32(((980, 430), (1343, 430), (1204, 767), (1343, 767)))
    transform = cv2.getPerspectiveTransform(source, target)
    return cv2.warpPerspective(
        clean,
        transform,
        (clean.shape[1], clean.shape[0]),
        flags=cv2.INTER_LANCZOS4,
        borderMode=cv2.BORDER_REPLICATE,
    )


def car_right_edge(frame: np.ndarray) -> int:
    """Find the right silhouette in the upper body/wheel band, away from the road."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    yy, xx = np.indices(gray.shape)
    dark = np.uint8(
        (gray < 110)
        & (yy > 20)
        & (yy < 330)
        & (xx > 200)
        & (xx < 1100)
    ) * 255
    dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    _, _, stats, _ = cv2.connectedComponentsWithStats(dark, 8)
    components = [stat for stat in stats[1:] if stat[4] > 1000]
    if not components:
        raise RuntimeError("car silhouette not found")
    component = max(components, key=lambda stat: stat[4])
    return int(component[0] + component[2])


def safe_edges(frames: list[np.ndarray]) -> list[int]:
    """Use a five-frame maximum plus margin so motion blur is never overpainted."""
    raw = [car_right_edge(frame) for frame in frames]
    held = []
    for index in range(len(raw)):
        neighborhood = raw[max(0, index - 2) : min(len(raw), index + 3)]
        held.append(min(1060, max(neighborhood) + 30))
    return held


def color_adapted_plate(plate: np.ndarray, frame: np.ndarray) -> tuple[np.ndarray, list[float]]:
    """Match the held wall to the yellow surviving on the current low curb."""
    roi = np.s_[438:492, 1100:1330]
    plate_hsv = cv2.cvtColor(plate[roi], cv2.COLOR_BGR2HSV)
    frame_hsv = cv2.cvtColor(frame[roi], cv2.COLOR_BGR2HSV)
    plate_yellow = (plate_hsv[..., 0] > 15) & (plate_hsv[..., 0] < 45) & (plate_hsv[..., 1] > 70)
    frame_yellow = (frame_hsv[..., 0] > 15) & (frame_hsv[..., 0] < 45) & (frame_hsv[..., 1] > 70)
    if np.count_nonzero(frame_yellow) < 100:
        ratios = np.ones(3, np.float32)
    else:
        plate_median = np.median(plate[roi][plate_yellow], axis=0).astype(np.float32)
        frame_median = np.median(frame[roi][frame_yellow], axis=0).astype(np.float32)
        ratios = np.clip(frame_median / np.maximum(plate_median, 1.0), 0.88, 1.12)
    adapted = np.uint8(np.clip(plate.astype(np.float32) * ratios, 0, 255))
    return adapted, [round(float(value), 4) for value in ratios]


def hold_frame(
    frame: np.ndarray,
    plate: np.ndarray,
    frame_number: int,
    protected_right: int,
) -> tuple[np.ndarray, dict[str, object]]:
    if frame_number < ACTIVE_FIRST:
        return frame.copy(), {"alpha_max": 0.0, "protected_right": protected_right}
    adapted, ratios = color_adapted_plate(plate, frame)
    height, width = frame.shape[:2]
    yy, xx = np.mgrid[:height, :width].astype(np.float32)
    top = smoothstep((yy - 426.0) / 15.0)
    perspective = np.clip((yy - 430.0) / (767.0 - 430.0), 0.0, 1.0)
    wall_tail = float(protected_right) + (1204.0 - float(protected_right)) * perspective
    side = smoothstep((xx - wall_tail) / 28.0)
    temporal = float(smoothstep((frame_number - ACTIVE_FIRST) / (FULL_HOLD - ACTIVE_FIRST)))
    alpha = top * side * temporal
    # The feather starts beyond a five-frame swept silhouette at the wall top,
    # then converges toward the foreground base. Thus all car pixels, motion
    # blur and road under the vehicle remain source pixels. The converging edge
    # also meets the native black-yellow curb at its vanishing point.
    result = frame.astype(np.float32) * (1.0 - alpha[..., None])
    result += adapted.astype(np.float32) * alpha[..., None]
    return np.uint8(np.clip(result, 0, 255)), {
        "alpha_max": round(float(alpha.max()), 4),
        "protected_right": protected_right,
        "color_ratio_bgr": ratios,
        "changed_pixels": int(np.count_nonzero(alpha > 0.01)),
    }


def encode(frames: list[np.ndarray], source: Path, output: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="wall-hold-", dir=HERE) as temporary:
        silent = Path(temporary) / "silent.mp4"
        process = subprocess.Popen(
            [
                "ffmpeg", "-nostdin", "-v", "error", "-y",
                "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1344x768",
                "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
                "-threads", "2", "-preset", "fast", "-crf", "12",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(silent),
            ],
            stdin=subprocess.PIPE,
        )
        assert process.stdin is not None
        for frame in frames:
            process.stdin.write(frame.tobytes())
        process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError("video encoding failed")
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-v", "error", "-y",
                "-i", str(silent), "-i", str(source),
                "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "copy",
                "-movflags", "+faststart", str(output),
            ],
            check=True,
        )


def main() -> None:
    cv2.setNumThreads(1)
    frames = read_frames(SOURCE)
    plate = build_wall_plate(frames)
    edges = safe_edges(frames)
    output_frames = []
    observations = []
    for index, frame in enumerate(frames):
        held, observation = hold_frame(frame, plate, index, edges[index])
        output_frames.append(held)
        if index >= ACTIVE_FIRST:
            observations.append({"frame": index, **observation})
    encode(output_frames, SOURCE, OUTPUT)
    report = {
        "question": "Can the tall right-side yellow wall remain world-fixed through all 226 frames without altering the vehicle or deleting time?",
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": digest(SOURCE),
        "output": str(OUTPUT.relative_to(ROOT)),
        "output_sha256": digest(OUTPUT),
        "size": [1344, 768],
        "fps": FPS,
        "frames": FRAME_COUNT,
        "plate_frames_inclusive": [PLATE_FIRST, PLATE_LAST],
        "active_first": ACTIVE_FIRST,
        "full_hold_from": FULL_HOLD,
        "protection": "five-frame max of upper car silhouette plus 30 px; every pixel left of that edge is unchanged",
        "observations": observations,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("output", "output_sha256", "frames")}, indent=2))


if __name__ == "__main__":
    main()
