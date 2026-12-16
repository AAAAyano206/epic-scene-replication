#!/usr/bin/env python3
"""Repair team identity and implausible highlights in the V4 G63 impact plates.

This is a conservative finishing pass.  It does not create deformation or
interpolate motion.  It projects the established split ivory team stripe onto
the hit plate, tones down generated orange flashes, and darkens the silver
wheel faces that appear only after the cut to the roll plate.
"""

from __future__ import annotations

import hashlib
import json
import subprocess as sp
from pathlib import Path

import cv2
import numpy as np


cv2.setNumThreads(1)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-15-blackbox/outputs/impact"
BANDED_ROLL = ROOT / "research/2026-12-15-blackbox/outputs/optics/banded-roll.mp4"
OUTPUT = HERE / "outputs"
RUNTIME = ROOT / ".runtime/recast-impact"
FPS = 24
SIZE = (1344, 768)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source_for(name: str) -> Path:
    return BANDED_ROLL if name == "roll" else SOURCE / f"{name}.mp4"


def interpolate(keys: list[tuple[int, tuple[float, ...]]], frame: int) -> np.ndarray:
    if frame <= keys[0][0]:
        return np.asarray(keys[0][1], dtype=np.float32)
    if frame >= keys[-1][0]:
        return np.asarray(keys[-1][1], dtype=np.float32)
    for (a_frame, a), (b_frame, b) in zip(keys, keys[1:]):
        if a_frame <= frame <= b_frame:
            amount = (frame - a_frame) / (b_frame - a_frame)
            return np.asarray(a) * (1 - amount) + np.asarray(b) * amount
    raise AssertionError(frame)


# Start point, end point and a transverse vector for the centre of the hood.
# The split band is deliberately narrow because this camera sees the G63
# nearly side-on.  Keys were fitted against frames 0, 30, 66 and 110.
HIT_STRIPE = [
    (0, (760, 417, 1037, 430, -1, 18)),
    (30, (744, 414, 1020, 431, -1, 19)),
    (66, (672, 421, 991, 443, -2, 19)),
    (110, (540, 429, 883, 449, -2, 18)),
    (143, (442, 432, 778, 450, -2, 17)),
]


# Four windshield corners.  The treatment ends before the strongest impact
# smoke reaches the glass; later frames already have real moving occlusion.
HIT_WINDSCREEN = [
    (0, (626, 278, 804, 287, 850, 397, 650, 387)),
    (30, (614, 275, 800, 286, 844, 390, 641, 383)),
    (66, (586, 268, 789, 279, 829, 387, 613, 382)),
]


# Centres and outer radii of the two visible wheels.  Before frame 84 the
# wheel faces are edge-on or hidden, so no correction is applied.
ROLL_WHEELS = [
    (84, (414, 83, 80, 875, 61, 69)),
    (96, (435, 112, 85, 901, 91, 78)),
    (118, (403, 169, 95, 946, 111, 83)),
    (135, (396, 188, 95, 965, 137, 82)),
    (143, (393, 194, 94, 971, 147, 80)),
]


def split_stripe(frame: np.ndarray, number: int) -> None:
    x0, y0, x1, y1, vx, vy = interpolate(HIT_STRIPE, number)
    start = np.array([x0, y0], np.float32)
    end = np.array([x1, y1], np.float32)
    vector = np.array([vx, vy], np.float32)
    mask = np.zeros(frame.shape[:2], np.uint8)
    for low, high in ((-0.52, -0.08), (0.08, 0.52)):
        polygon = np.array(
            [start + vector * low, start + vector * high,
             end + vector * high, end + vector * low],
            np.int32,
        )
        cv2.fillConvexPoly(mask, polygon, 255, lineType=cv2.LINE_AA)
    mask = cv2.GaussianBlur(mask, (0, 0), 0.75).astype(np.float32)[..., None] / 255
    # Preserve luminance variation and reflections in the panel.
    original = frame.astype(np.float32)
    ivory = np.clip(original * 0.35 + np.array([156, 163, 168]), 0, 246)
    frame[:] = np.clip(original + (ivory - original) * mask * 0.93, 0, 255).astype(np.uint8)


def windscreen_reflection(frame: np.ndarray, number: int) -> None:
    if number > 40:
        return
    points = interpolate(HIT_WINDSCREEN, number).reshape(4, 2).astype(np.int32)
    mask = np.zeros(frame.shape[:2], np.uint8)
    cv2.fillConvexPoly(mask, points, 255, lineType=cv2.LINE_AA)
    # Fade the reflection at every edge, retaining the moving silhouette,
    # wipers and existing sky texture below it.
    mask = cv2.GaussianBlur(mask, (0, 0), 4.2).astype(np.float32)[..., None] / 255
    y = np.linspace(0.98, 0.42, frame.shape[0], dtype=np.float32)[:, None, None]
    alpha = mask * y * 0.29
    original = frame.astype(np.float32)
    reflection = original * 0.72 + np.array([44, 50, 52], np.float32)
    frame[:] = np.clip(original + (reflection - original) * alpha, 0, 255).astype(np.uint8)


def restrain_orange(frame: np.ndarray, number: int, roll: bool) -> int:
    """Reduce generated fire-like fields while retaining sparse contact sparks."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    hue, saturation, value = cv2.split(hsv)
    orange = ((hue <= 31) & (saturation >= 95) & (value >= 145)).astype(np.uint8) * 255
    region = np.zeros_like(orange)
    if roll:
        if number < 101:
            return 0
        region[315:720, 120:1165] = 255
        strength = 0.82
    else:
        if not 34 <= number <= 74:
            return 0
        # Keep the actual round lamps below the lifted hood.  The mask targets
        # the broad flash above and between them.
        region[260:555, 610:1140] = 255
        # Preserve two physical lamp lenses while suppressing the broad flash
        # around them.  Their positions follow the translating vehicle.
        amount = np.clip((number - 34) / 40, 0, 1)
        for start, end in (((852, 430), (815, 448)), ((944, 439), (905, 451))):
            centre = np.rint(np.asarray(start) * (1 - amount) + np.asarray(end) * amount).astype(int)
            cv2.circle(region, tuple(centre), 34, 0, -1, cv2.LINE_AA)
        strength = 0.88
    selected = cv2.bitwise_and(orange, region)
    selected = cv2.morphologyEx(selected, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    soft = cv2.GaussianBlur(selected, (0, 0), 3.2).astype(np.float32) / 255
    # A dim desaturated amber remains so impact energy is still readable.
    hsv_float = hsv.astype(np.float32)
    hsv_float[..., 1] *= 1 - strength * 0.62
    hsv_float[..., 2] *= 1 - strength
    toned = cv2.cvtColor(np.clip(hsv_float, 0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR)
    frame[:] = np.clip(frame * (1 - soft[..., None]) + toned * soft[..., None], 0, 255).astype(np.uint8)
    return int(np.count_nonzero(selected))


def darken_roll_wheels(frame: np.ndarray, number: int) -> int:
    if number < ROLL_WHEELS[0][0]:
        return 0
    x1, y1, r1, x2, y2, r2 = interpolate(ROLL_WHEELS, number)
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    correction = np.zeros(frame.shape[:2], np.uint8)
    for x, y, radius in ((x1, y1, r1), (x2, y2, r2)):
        circle = np.zeros_like(correction)
        cv2.circle(circle, (round(x), round(y)), round(radius * 0.72), 255, -1, cv2.LINE_AA)
        # Restrict the correction to bright, low-chroma alloy.  Tyres and dark
        # bodywork keep their original values.
        alloy = ((hsv[..., 1] < 82) & (hsv[..., 2] > 86)).astype(np.uint8) * 255
        correction = cv2.bitwise_or(correction, cv2.bitwise_and(circle, alloy))
    soft = cv2.GaussianBlur(correction, (0, 0), 1.15).astype(np.float32)[..., None] / 255
    original = frame.astype(np.float32)
    neutral = cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR).astype(np.float32)
    neutral *= 0.23
    frame[:] = np.clip(original + (neutral - original) * soft * 0.94, 0, 255).astype(np.uint8)
    return int(np.count_nonzero(correction))


def encode(name: str) -> dict[str, object]:
    source = source_for(name)
    destination = OUTPUT / f"{name}.mp4"
    capture = cv2.VideoCapture(str(source), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    if not capture.isOpened():
        raise RuntimeError(source)
    frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    if frames != 144 or round(capture.get(cv2.CAP_PROP_FPS)) != FPS:
        raise ValueError((frames, capture.get(cv2.CAP_PROP_FPS)))
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-threads", "2", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{SIZE[0]}x{SIZE[1]}", "-r", str(FPS), "-i", "-",
        "-an", "-c:v", "libx264", "-threads", "2", "-preset", "veryfast",
        "-crf", "12", "-pix_fmt", "yuv420p", str(destination),
    ]
    process = sp.Popen(command, stdin=sp.PIPE)
    orange_pixels: list[int] = []
    wheel_pixels: list[int] = []
    for number in range(frames):
        ok, frame = capture.read()
        if not ok:
            raise RuntimeError((name, number))
        if name == "hit":
            # The source's broad headlamp/hood flash has no recoverable panel
            # texture underneath it.  An attempted colour-only suppression
            # produced flat white lamp blobs, so the output keeps the source
            # there and the edit is required to leave before frame 36.
            orange_pixels.append(0)
            split_stripe(frame, number)
            windscreen_reflection(frame, number)
            wheel_pixels.append(0)
        elif name == "roll":
            orange_pixels.append(restrain_orange(frame, number, True))
            wheel_pixels.append(darken_roll_wheels(frame, number))
        else:
            raise ValueError(name)
        assert process.stdin is not None
        process.stdin.write(frame.tobytes())
    capture.release()
    assert process.stdin is not None
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError(command)
    return {
        "name": name,
        "input": str(source.relative_to(ROOT)),
        "input_sha256": sha256(source),
        "output": str(destination.relative_to(ROOT)),
        "output_sha256": sha256(destination),
        "frames": frames,
        "orange_pixels_modified": int(sum(orange_pixels)),
        "wheel_pixels_modified": int(sum(wheel_pixels)),
    }


def comparison() -> None:
    rows = []
    selections = (("hit", 30), ("hit", 42), ("hit", 58),
                  ("roll", 96), ("roll", 118), ("roll", 135))
    for name, frame_number in selections:
        images = []
        for path in (source_for(name), OUTPUT / f"{name}.mp4"):
            capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG,
                                       [cv2.CAP_PROP_N_THREADS, 2])
            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
            ok, frame = capture.read()
            capture.release()
            if not ok:
                raise RuntimeError((name, frame_number))
            images.append(cv2.resize(frame, (448, 256), interpolation=cv2.INTER_AREA))
        row = np.hstack(images)
        cv2.putText(row, f"{name} {frame_number:03d}  BEFORE", (8, 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (238, 238, 238), 1, cv2.LINE_AA)
        cv2.putText(row, "AFTER", (456, 22), cv2.FONT_HERSHEY_SIMPLEX,
                    0.55, (238, 238, 238), 1, cv2.LINE_AA)
        rows.append(row)
    cv2.imwrite(str(HERE / "comparison.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 93])


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    results = [encode("hit"), encode("roll")]
    comparison()
    report = {
        "fps": FPS,
        "size": list(SIZE),
        "method": "tracked split stripe, selective HSV flash restraint, wheel-face material correction",
        "outputs": results,
    }
    (HERE / "render.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
