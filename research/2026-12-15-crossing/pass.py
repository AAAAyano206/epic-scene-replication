#!/usr/bin/env python3
"""Add the V2 white identity stripe to the continuous overtake take.

The stripe is hand-keyed against the source take.  Its corners are interpolated
per frame so the modification follows the actual vehicle and never replaces the
source motion with a still or synthetic camera move.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np


SOURCE_WIDTH = 1344
SOURCE_HEIGHT = 768
SOURCE_FRAMES = 144

# Each six-frame key was checked against the source pixels.  A value stores the
# painted-panel centre line and its projected width.  The hood fades out at 90
# because that surface is no longer visible from the rear three-quarter view.
# The roof remains visible throughout.
Line = tuple[tuple[float, float], tuple[float, float], float]
KEYS: dict[int, dict[str, Line]] = {
    0: {'roof': ((979, 236), (1041, 208), 15), 'hood': ((914, 317), (950, 293), 18)},
    6: {'roof': ((966, 238), (1035, 210), 15), 'hood': ((902, 324), (937, 296), 18)},
    12: {'roof': ((966, 238), (1041, 211), 15), 'hood': ((895, 321), (940, 295), 18)},
    18: {'roof': ((967, 229), (1053, 203), 15), 'hood': ((887, 316), (934, 289), 18)},
    24: {'roof': ((968, 203), (1067, 181), 15), 'hood': ((868, 305), (929, 277), 17)},
    30: {'roof': ((961, 184), (1089, 158), 14), 'hood': ((835, 290), (914, 265), 17)},
    36: {'roof': ((973, 167), (1123, 138), 12), 'hood': ((810, 268), (913, 244), 15)},
    42: {'roof': ((974, 133), (1152, 116), 11), 'hood': ((790, 234), (911, 218), 14)},
    48: {'roof': ((930, 144), (1170, 141), 10), 'hood': ((733, 225), (858, 210), 13)},
    54: {'roof': ((864, 128), (1165, 149), 10), 'hood': ((668, 203), (784, 195), 11)},
    60: {'roof': ((824, 120), (1061, 156), 11), 'hood': ((623, 194), (748, 192), 10)},
    66: {'roof': ((761, 110), (1004, 154), 10), 'hood': ((594, 171), (695, 175), 9)},
    72: {'roof': ((726, 107), (945, 143), 10), 'hood': ((586, 167), (651, 170), 8)},
    78: {'roof': ((704, 126), (887, 151), 9), 'hood': ((580, 162), (626, 169), 6)},
    84: {'roof': ((682, 143), (858, 167), 8), 'hood': ((571, 188), (606, 191), 5)},
    90: {'roof': ((647, 150), (829, 169), 7), 'hood': ((540, 196), (562, 197), 3)},
    96: {'roof': ((580, 150), (726, 160), 7)},
    102: {'roof': ((518, 153), (647, 158), 6)},
    108: {'roof': ((473, 164), (602, 170), 6)},
    114: {'roof': ((451, 179), (566, 180), 5)},
    120: {'roof': ((456, 192), (530, 194), 5)},
    126: {'roof': ((453, 200), (510, 201), 4)},
    132: {'roof': ((444, 215), (495, 216), 4)},
    138: {'roof': ((447, 232), (485, 233), 3)},
    143: {'roof': ((463, 241), (501, 241), 3)},
}


def _run(command: list[str]) -> None:
    subprocess.run(command, check=True)


def _line_to_polygon(line: Line) -> np.ndarray:
    start, end, width = line
    start_point = np.asarray(start, dtype=np.float32)
    end_point = np.asarray(end, dtype=np.float32)
    direction = end_point - start_point
    length = float(np.linalg.norm(direction))
    if length == 0:
        raise RuntimeError("zero-length stripe key")
    normal = np.asarray((-direction[1], direction[0]), dtype=np.float32) / length
    offset = normal * (width / 2.0)
    return np.rint((start_point + offset, start_point - offset, end_point - offset, end_point + offset)).astype(np.int32)


def _polygon(frame_number: int, panel: str) -> tuple[np.ndarray, float] | None:
    keyframes = sorted(key for key, values in KEYS.items() if panel in values)
    if not keyframes:
        return None
    if frame_number <= keyframes[0]:
        line = KEYS[keyframes[0]][panel]
    elif frame_number >= keyframes[-1]:
        if panel == "hood" and frame_number > keyframes[-1]:
            return None
        line = KEYS[keyframes[-1]][panel]
    else:
        right_index = next(i for i, key in enumerate(keyframes) if key >= frame_number)
        right = keyframes[right_index]
        left = keyframes[right_index - 1]
        mix = (frame_number - left) / (right - left)
        a_points = np.asarray(KEYS[left][panel][:2], dtype=np.float32)
        b_points = np.asarray(KEYS[right][panel][:2], dtype=np.float32)
        points = a_points * (1.0 - mix) + b_points * mix
        a_width = KEYS[left][panel][2]
        b_width = KEYS[right][panel][2]
        line = tuple(map(tuple, points)) + (float(a_width * (1.0 - mix) + b_width * mix),)
    opacity = 1.0
    if panel == "hood" and frame_number >= 84:
        opacity = max(0.0, (90 - frame_number) / 6.0)
    return _line_to_polygon(line), opacity


def _paint_stripe(frame: np.ndarray, points: np.ndarray, opacity: float) -> np.ndarray:
    mask = np.zeros(frame.shape[:2], dtype=np.uint8)
    cv2.fillConvexPoly(mask, points, 255, lineType=cv2.LINE_AA)
    mask = cv2.GaussianBlur(mask, (0, 0), 1.15)

    # Retain some source luminance so rain, reflections and motion blur remain
    # legible inside the stripe instead of looking like an opaque sticker.
    luminance = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
    target = np.empty_like(frame, dtype=np.float32)
    # Wet paint reads as a cool off-white under this overcast blue-hour grade.
    # A restrained opacity lets the panel shading and the camera's motion blur
    # continue through the mark.
    shade = np.clip(168.0 + luminance[..., None] * 0.22, 168.0, 218.0)
    target[:] = shade * np.array([1.05, 1.01, .85], dtype=np.float32)
    alpha = (mask.astype(np.float32) / 255.0)[..., None] * 0.78 * opacity
    return np.clip(frame.astype(np.float32) * (1.0 - alpha) + target * alpha, 0, 255).astype(np.uint8)


def render(source: Path, output: Path) -> None:
    capture = cv2.VideoCapture(str(source))
    if not capture.isOpened():
        raise RuntimeError(f"cannot open source video: {source}")
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = capture.get(cv2.CAP_PROP_FPS)
    count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    if (width, height, count) != (SOURCE_WIDTH, SOURCE_HEIGHT, SOURCE_FRAMES):
        raise RuntimeError(
            f"unexpected source geometry: {width}x{height}, {count} frames; "
            f"expected {SOURCE_WIDTH}x{SOURCE_HEIGHT}, {SOURCE_FRAMES} frames"
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    cv2.setNumThreads(1)
    with subprocess.Popen([
        "ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", "1344x768", "-r", "24", "-i", "-", "-i", str(source),
        "-map", "0:v:0", "-map", "1:a?", "-c:v", "libx264", "-threads", "3",
        "-preset","veryfast","-crf","13","-pix_fmt","yuv420p","-c:a","copy",
        "-movflags","+faststart",str(output)],stdin=subprocess.PIPE) as writer:
        for frame_number in range(SOURCE_FRAMES):
            ok, frame=capture.read()
            assert ok and writer.stdin
            for panel in ("hood","roof"):
                keyed=_polygon(frame_number,panel)
                if keyed is not None:
                    frame=_paint_stripe(frame,*keyed)
            writer.stdin.write(frame.tobytes())
        writer.stdin.close()
        capture.release()
        assert not writer.wait()


def contact_sheet(video: Path, destination: Path) -> None:
    _run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(video),
            "-vf",
            "select='not(mod(n,6))',scale=448:-2,tile=3x8",
            "-fps_mode",
            "passthrough",
            "-frames:v",
            "1",
            str(destination),
        ]
    )


def comparison_sheet(source: Path, painted: Path, destination: Path) -> None:
    _run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(source),
            "-i",
            str(painted),
            "-filter_complex",
            "[0:v]select='not(mod(n,6))',scale=336:-2,setpts=N/FRAME_RATE/TB[a];"
            "[1:v]select='not(mod(n,6))',scale=336:-2,setpts=N/FRAME_RATE/TB[b];"
            "[a][b]hstack=inputs=2[pair];[pair]tile=3x8[out]",
            "-map",
            "[out]",
            "-fps_mode",
            "passthrough",
            "-frames:v",
            "1",
            str(destination),
        ]
    )


def parse_args() -> argparse.Namespace:
    default_source = Path(__file__).parents[1] / "2026-12-15-redline/outputs/takes/17-corner.mp4"
    default_output = Path(__file__).parent / "outputs/pass/17-corner-white-stripe.mp4"
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=default_source)
    parser.add_argument("--output", type=Path, default=default_output)
    return parser.parse_args()


def main() -> None:
    arguments = parse_args()
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg is required")
    render(arguments.source.resolve(), arguments.output.resolve())
    contact_sheet(
        arguments.output.resolve(),
        arguments.output.resolve().with_name("17-corner-white-stripe-every-6.jpg"),
    )
    comparison_sheet(
        arguments.source.resolve(),
        arguments.output.resolve(),
        arguments.output.resolve().with_name("17-corner-white-stripe-every-6-compare.jpg"),
    )


if __name__ == "__main__":
    main()
