#!/usr/bin/env python3
"""Remove one untraceable generated fragment from rollover shot 89.

The source plate has a stable camera after the rollover.  A large dark object
first becomes visible from behind the overturned vehicle without any earlier
attachment or fracture state.  This program replaces only that object's
screen-space footprint with road structure from the same frame.  It does not
change the vehicle, the wall, small glass particles, timing, or other debris.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-contact/transfer/roll.mp4"
EXPECTED_SOURCE_SHA256 = "a039a30860c5f5ff387555331c68850c25a3ccf2a2e7fc15083406246ecfc034"
OUTPUT = HERE / "roll.mp4"
RECORD = HERE / "build.json"
WIDTH = 1638
HEIGHT = 768
FPS = 24
FRAME_COUNT = 226
FIRST_CHANGED_FRAME = 132
DONOR_OFFSET_X = 180


@dataclass(frozen=True)
class Footprint:
    frame: int
    center_x: float
    center_y: float
    radius_x: float
    radius_y: float
    angle_deg: float


# The footprint was measured from the continuous source.  The small footprint
# at frame 132 follows the first visible edge.  It expands only as the same
# object becomes visible and then stays fixed after the object stops sliding.
KEYFRAMES = (
    Footprint(132, 530.0, 590.0, 18.0, 19.0, -13.0),
    Footprint(134, 532.0, 596.0, 26.0, 27.0, -12.0),
    Footprint(136, 526.0, 602.0, 34.0, 31.0, -11.0),
    Footprint(140, 512.0, 618.0, 36.0, 34.0, -8.0),
    Footprint(144, 505.0, 614.0, 37.0, 35.0, -5.0),
    Footprint(152, 503.0, 616.0, 39.0, 37.0, -2.0),
    Footprint(160, 505.0, 629.0, 47.0, 35.0, 0.0),
    Footprint(180, 505.0, 635.0, 55.0, 34.0, 0.0),
    Footprint(225, 505.0, 635.0, 55.0, 34.0, 0.0),
)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def probe(path: Path) -> dict[str, object]:
    result = json.loads(
        subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height,r_frame_rate,nb_frames,duration",
                "-of", "json", str(path),
            ],
            text=True,
        )
    )["streams"][0]
    return result


def verify_input() -> None:
    if sha256(SOURCE) != EXPECTED_SOURCE_SHA256:
        raise ValueError("shot 89 source hash changed")
    specification = probe(SOURCE)
    expected = {
        "width": WIDTH,
        "height": HEIGHT,
        "r_frame_rate": f"{FPS}/1",
        "nb_frames": str(FRAME_COUNT),
        "duration": f"{FRAME_COUNT / FPS:.6f}",
    }
    if specification != expected:
        raise ValueError(f"unexpected source specification: {specification}")


def decode() -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(SOURCE), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if len(frames) != FRAME_COUNT:
        raise RuntimeError(f"decoded {len(frames)} source frames")
    return frames


def interpolate(frame: int) -> Footprint:
    if frame <= KEYFRAMES[0].frame:
        return KEYFRAMES[0]
    if frame >= KEYFRAMES[-1].frame:
        return KEYFRAMES[-1]
    upper = next(index for index, key in enumerate(KEYFRAMES) if key.frame >= frame)
    first = KEYFRAMES[upper - 1]
    second = KEYFRAMES[upper]
    amount = (frame - first.frame) / (second.frame - first.frame)

    def mix(left: float, right: float) -> float:
        return left * (1.0 - amount) + right * amount

    return Footprint(
        frame,
        mix(first.center_x, second.center_x),
        mix(first.center_y, second.center_y),
        mix(first.radius_x, second.radius_x),
        mix(first.radius_y, second.radius_y),
        mix(first.angle_deg, second.angle_deg),
    )


def fragment_mask(current: np.ndarray, frame: int) -> np.ndarray:
    """Segment the dark fragment inside a measured, interpolated search gate."""
    mask = np.zeros((HEIGHT, WIDTH), np.uint8)
    if frame < FIRST_CHANGED_FRAME:
        return mask
    footprint = interpolate(frame)
    gray = cv2.cvtColor(current, cv2.COLOR_BGR2GRAY)
    dark = np.uint8(gray < 62) * 255
    dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(dark, 8)
    points: list[tuple[int, int]] = []
    for component in range(1, count):
        if stats[component, cv2.CC_STAT_AREA] < 12:
            continue
        center_x, center_y = centroids[component]
        distance_x = (center_x - footprint.center_x) / (footprint.radius_x + 17.0)
        distance_y = (center_y - footprint.center_y) / (footprint.radius_y + 13.0)
        if distance_x * distance_x + distance_y * distance_y > 1.0:
            continue
        rows, columns = np.nonzero(labels == component)
        points.extend(zip(columns.tolist(), rows.tolist()))
    if not points:
        raise RuntimeError(f"fragment segmentation failed at frame {frame}")
    hull = cv2.convexHull(np.asarray(points, np.int32))
    cv2.fillConvexPoly(mask, hull, 255, cv2.LINE_AA)
    return cv2.dilate(mask, np.ones((9, 9), np.uint8))


def reconstruct_road(current: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Reconstruct low frequency locally, then restore same-frame road texture."""
    low_frequency = cv2.inpaint(current, mask, 5.0, cv2.INPAINT_TELEA).astype(np.float32)
    donor = np.empty_like(current)
    donor[:, DONOR_OFFSET_X:] = current[:, :-DONOR_OFFSET_X]
    donor[:, :DONOR_OFFSET_X] = current[:, :1]
    high_frequency = donor.astype(np.float32)
    high_frequency -= cv2.GaussianBlur(donor, (0, 0), 5.5).astype(np.float32)
    return np.uint8(np.clip(low_frequency + high_frequency * 0.78, 0, 255))


def repair(frames: list[np.ndarray]) -> tuple[list[np.ndarray], list[dict[str, object]]]:
    output: list[np.ndarray] = []
    records: list[dict[str, object]] = []
    for index, frame in enumerate(frames):
        if index < FIRST_CHANGED_FRAME:
            output.append(frame)
            records.append({"frame": index, "changed_pixels": 0})
            continue
        hard_mask = fragment_mask(frame, index)
        alpha = cv2.GaussianBlur(hard_mask, (0, 0), 2.0).astype(np.float32) / 255.0
        clean = reconstruct_road(frame, hard_mask)
        composed = frame.astype(np.float32) * (1.0 - alpha[..., None])
        composed += clean.astype(np.float32) * alpha[..., None]
        output.append(np.uint8(np.clip(composed + 0.5, 0, 255)))
        footprint = interpolate(index)
        records.append(
            {
                "frame": index,
                "changed_pixels": int(np.count_nonzero(hard_mask)),
                "center": [round(footprint.center_x, 3), round(footprint.center_y, 3)],
                "radii": [round(footprint.radius_x, 3), round(footprint.radius_y, 3)],
                "angle_deg": round(footprint.angle_deg, 3),
            }
        )
    return output, records


def encode(frames: list[np.ndarray], output: Path) -> None:
    partial = output.with_suffix(".tmp.mp4")
    process = subprocess.Popen(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}",
            "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-threads", "2",
            "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-map_metadata", "-1", "-movflags", "+faststart", str(partial),
        ],
        stdin=subprocess.PIPE,
    )
    if process.stdin is None:
        raise RuntimeError("encoder input is unavailable")
    for frame in frames:
        process.stdin.write(frame.tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("video encoding failed")
    partial.replace(output)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    verify_input()
    frames = decode()
    repaired, records = repair(frames)
    encode(repaired, args.output)
    report = {
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": sha256(SOURCE),
        "output": str(args.output.relative_to(ROOT)),
        "output_sha256": sha256(args.output),
        "specification": probe(args.output),
        "first_changed_frame": FIRST_CHANGED_FRAME,
        "last_changed_frame": FRAME_COUNT - 1,
        "same_frame_texture_offset_x": DONOR_OFFSET_X,
        "records": records,
    }
    RECORD.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "records"}, indent=2))


if __name__ == "__main__":
    main()
