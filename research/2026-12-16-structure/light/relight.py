#!/usr/bin/env python3
"""Repair the missing wet-road response and over-cyan stripes in the 01:00 shot."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-15-crossing/outputs/takes/pair.mp4"
OUTPUT = HERE / "pair-relit.mp4"
REPORT = HERE / "metrics.json"
FPS = 24
ACTIVE_FIRST = 62
ACTIVE_LAST = 126


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def detect_headlights(frame: np.ndarray) -> tuple[tuple[float, float], tuple[float, float]]:
    """Locate the two low-saturation white headlamps on the left SUV."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    yy, xx = np.indices(gray.shape)
    matte = np.uint8(
        (gray > 145)
        & (hsv[..., 1] < 115)
        & (yy > 400)
        & (yy < 650)
        & (xx < 730)
    )
    _, _, stats, centers = cv2.connectedComponentsWithStats(matte, 8)
    found = [
        (float(x), float(y), int(stat[4]))
        for (x, y), stat in zip(centers[1:], stats[1:])
        if stat[4] > 180
    ]
    found.sort(key=lambda value: value[0])
    if len(found) >= 2 and found[-1][0] - found[0][0] >= 220:
        left, right = found[0], found[-1]
    elif found:
        # At the end of the selected range the near lamp has left frame and
        # specular pieces of the remaining lamp form multiple components.
        right = max(found, key=lambda value: value[2])
        # The near lamp has left the frame. Its continuation is used only for
        # the road reflection and stripe coordinate system, never painted back.
        distance = 262.0 + max(0.0, right[1] - 463.0) * 5.0
        left = (right[0] - distance, right[1], 0)
    else:
        raise RuntimeError("white SUV headlamps were not found")
    if right[0] - left[0] < 220 or abs(right[1] - left[1]) > 28:
        raise RuntimeError(f"implausible headlamp pair: {left}, {right}")
    return (left[0], left[1]), (right[0], right[1])


def detect_reference_headlights(frame: np.ndarray) -> tuple[tuple[float, float], tuple[float, float]]:
    """Locate the two white main lamps on the adjacent, correctly lit SUV."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    yy, xx = np.indices(gray.shape)
    matte = np.uint8(
        (gray > 145)
        & (hsv[..., 1] < 115)
        & (yy > 400)
        & (yy < 520)
        & (xx > 700)
        & (xx < 1200)
    )
    _, _, stats, centers = cv2.connectedComponentsWithStats(matte, 8)
    found = sorted(
        [
            (float(x), float(y), int(stat[4]))
            for (x, y), stat in zip(centers[1:], stats[1:])
            if stat[4] > 350
        ],
        key=lambda value: value[0],
    )
    if len(found) != 2 or found[1][0] - found[0][0] < 220:
        raise RuntimeError(f"reference headlamps were not found: {found}")
    return (found[0][0], found[0][1]), (found[1][0], found[1][1])


def smoothstep(values: np.ndarray) -> np.ndarray:
    values = np.clip(values, 0.0, 1.0)
    return values * values * (3.0 - 2.0 * values)


def reflection_field(
    frame: np.ndarray,
    lamps: tuple[tuple[float, float], tuple[float, float]],
    reference_lamps: tuple[tuple[float, float], tuple[float, float]],
) -> np.ndarray:
    """Transfer the adjacent SUV's real broken wet-road response to the left SUV."""
    height, width = frame.shape[:2]
    yy, xx = np.mgrid[:height, :width].astype(np.float32)
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    blue, _, red = cv2.split(frame.astype(np.float32))
    # Warm reflected energy is measured from the already photographed amber
    # pools. Geometry comes from the same road, camera and exposure.
    warm = np.clip((red - blue - 6.0) / 150.0, 0.0, 1.0)
    warm *= ((hsv[..., 0] > 4) & (hsv[..., 0] < 40) & (hsv[..., 1] > 55) & (yy > 580)).astype(np.float32)
    field = np.zeros((height, width), np.float32)
    for (target_x, _), (reference_x, _) in zip(lamps, reference_lamps):
        component = warm * np.exp(-0.5 * ((xx - reference_x) / 92.0) ** 2)
        shifted = cv2.warpAffine(
            component,
            np.float32(((1.0, 0.0, target_x - reference_x), (0.0, 1.0, 0.0))),
            (width, height),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
        )
        field = np.maximum(field, shifted)
    # A small halo joins the photographed specular fragments without replacing
    # the asphalt texture or inventing a smooth synthetic cone.
    halo = cv2.GaussianBlur(field, (0, 0), 4.2)
    field = np.maximum(field * 0.92, halo * 0.44)
    field *= smoothstep((yy - 610.0) / 38.0)
    field *= smoothstep((height - 1.0 - yy) / 5.0)
    return np.clip(field, 0.0, 1.0)


def stripe_matte(
    frame: np.ndarray, lamps: tuple[tuple[float, float], tuple[float, float]]
) -> np.ndarray:
    """Select bright cyan-biased paint only inside the tracked hood/roof region."""
    (left_x, left_y), (right_x, right_y) = lamps
    center_y = (left_y + right_y) * 0.5
    distance = right_x - left_x
    mask = np.zeros(frame.shape[:2], np.uint8)
    hood = np.float32(
        [
            [left_x + distance * 0.25, center_y - 130],
            [left_x + distance * 0.75, center_y - 130],
            [left_x + distance * 0.82, center_y - 30],
            [left_x + distance * 0.18, center_y - 30],
        ]
    )
    roof = np.float32(
        [
            [left_x + distance * 0.26, center_y - 218],
            [left_x + distance * 0.70, center_y - 218],
            [left_x + distance * 0.72, center_y - 170],
            [left_x + distance * 0.24, center_y - 170],
        ]
    )
    cv2.fillConvexPoly(mask, np.rint(hood).astype(np.int32), 255)
    cv2.fillConvexPoly(mask, np.rint(roof).astype(np.int32), 255)
    blue, green, red = cv2.split(frame.astype(np.float32))
    paint = (blue > 68) & (blue > red * 1.25) & (blue > green * 1.05)
    mask = np.uint8((mask > 0) & paint) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return cv2.GaussianBlur(mask, (0, 0), 1.15).astype(np.float32) / 255.0


def relight(frame: np.ndarray, lamps: tuple[tuple[float, float], tuple[float, float]]) -> tuple[np.ndarray, dict[str, float]]:
    source = frame.astype(np.float32)
    reference_lamps = detect_reference_headlights(frame)
    road = reflection_field(frame, lamps, reference_lamps)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
    # Slightly cool production headlamps under the existing blue-hour ambience.
    reflected_color = np.array([205.0, 188.0, 157.0], np.float32)
    result = 255.0 - (255.0 - source) * (1.0 - road[..., None] * reflected_color / 255.0 * 0.54)

    stripe = stripe_matte(frame, lamps)
    luma = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
    neutral = np.dstack(
        (
            np.clip(luma * 1.14, 0, 255),
            np.clip(luma * 1.03, 0, 255),
            np.clip(luma * 0.90, 0, 255),
        )
    )
    amount = stripe[..., None] * 0.42
    result = result * (1.0 - amount) + neutral * amount
    return np.uint8(np.clip(result, 0, 255)), {
        "reflection_energy": float(road.sum()),
        "stripe_pixels": int(np.count_nonzero(stripe > 0.12)),
    }


def encode(frames: list[np.ndarray], source: Path, output: Path) -> None:
    height, width = frames[0].shape[:2]
    with tempfile.TemporaryDirectory(prefix="relight-", dir=HERE) as temporary:
        silent = Path(temporary) / "silent.mp4"
        process = subprocess.Popen(
            [
                "ffmpeg", "-nostdin", "-v", "error", "-y",
                "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}",
                "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-threads", "2",
                "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                str(silent),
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
                "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(silent), "-i", str(source),
                "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "copy",
                "-movflags", "+faststart", str(output),
            ],
            check=True,
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    capture = cv2.VideoCapture(str(args.source), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    assert (int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))) == (1344, 768)
    assert int(round(capture.get(cv2.CAP_PROP_FPS))) == FPS and frame_count == 158
    frames: list[np.ndarray] = []
    observations: list[dict[str, object]] = []
    for index in range(frame_count):
        ok, frame = capture.read()
        if not ok:
            raise RuntimeError(f"source ended at frame {index}")
        if ACTIVE_FIRST <= index <= ACTIVE_LAST:
            lamps = detect_headlights(frame)
            frame, metrics = relight(frame, lamps)
            observations.append({"frame": index, "headlights": lamps, **metrics})
        frames.append(frame)
    assert not capture.read()[0]
    capture.release()
    encode(frames, args.source, args.output)
    report = {
        "question": "Can the 01:00 white-stripe SUV obey the same wet-road lighting as the adjacent SUV without cutting frames?",
        "source": str(args.source.relative_to(ROOT)),
        "source_sha256": sha256(args.source),
        "output": str(args.output.relative_to(ROOT)),
        "output_sha256": sha256(args.output),
        "frames": frame_count,
        "fps": FPS,
        "size": [1344, 768],
        "active_source_frames_inclusive": [ACTIVE_FIRST, ACTIVE_LAST],
        "edit_mapping": {"at": 1435, "source_first": 62, "source_count": 65, "output_frames": 42},
        "changed_full_frame_count": len(observations),
        "operations": ["tracked cool-white wet-road reflection", "localized stripe color-temperature correction"],
        "observations": observations,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("output", "output_sha256", "frames", "active_source_frames_inclusive")}, indent=2))


if __name__ == "__main__":
    main()
