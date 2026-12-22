"""Build synchronized review films and audit every media artifact in an RSI round.

Usage
-----
python media.py g12 base12 seams
python media.py g15 base15 revise

The detail comparison follows motion measured only from the parent take, then
uses the exact same crop for the child at each timestamp.  It therefore cannot
give the candidate a more favourable framing and never interpolates frames.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont


PROJECT = Path(__file__).resolve().parents[1]
ROUNDS = Path(os.environ.get("FOUNDRY_ROOT", PROJECT))
FRAME_COUNT = 96
SOURCE_SIZE = (1344, 624)
cv.setNumThreads(1)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source(stage: str, name: str) -> Path:
    if stage == "light":
        return PROJECT.parent / "2026-12-22-negative/outputs/final.mp4"
    if stage == "g4" and name == "base":
        return PROJECT / "g4/outputs/base.mp4"
    return ROUNDS / stage / "outputs" / f"{name}.mp4"


def font() -> ImageFont.FreeTypeFont:
    candidates = [
        os.environ.get("FONT"),
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return ImageFont.truetype(candidate, 22)
    raise FileNotFoundError("No font capable of rendering review labels")


def open_video(path: Path) -> cv.VideoCapture:
    capture = cv.VideoCapture(str(path))
    assert capture.isOpened(), path
    assert int(capture.get(cv.CAP_PROP_FRAME_WIDTH)) == SOURCE_SIZE[0], path
    assert int(capture.get(cv.CAP_PROP_FRAME_HEIGHT)) == SOURCE_SIZE[1], path
    return capture


def encode_slow(path: Path) -> Path:
    destination = path.with_name(f"{path.stem}-slow.mp4")
    sp.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-threads",
            "2",
            "-i",
            str(path),
            "-an",
            "-vf",
            "setpts=4*PTS",
            "-r",
            "6",
            "-threads",
            "2",
            "-c:v",
            "libx264",
            "-crf",
            "14",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(destination),
        ],
        check=True,
    )
    return destination


def label_bar(width: int, text: str, highlight: bool) -> np.ndarray:
    image = Image.new("RGB", (width, 42), "#111920")
    ImageDraw.Draw(image).text(
        (16, 7), text, font=font(), fill="#ffca79" if highlight else "#f1f6f8"
    )
    return np.asarray(image)[:, :, ::-1]


class MotionCrop:
    """Follow the shot motion with a bounded, robust optical-flow estimate."""

    width = 832
    height = 464

    def __init__(self) -> None:
        self.center = np.array([SOURCE_SIZE[0] * 0.47, SOURCE_SIZE[1] * 0.574])
        self.previous: np.ndarray | None = None

    def bounds(self, frame: np.ndarray) -> tuple[int, int, int, int]:
        gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
        if self.previous is not None:
            x0, y0, x1, y1 = self._clamped()
            mask = np.zeros_like(gray)
            inset_x, inset_y = 80, 45
            mask[y0 + inset_y : y1 - inset_y, x0 + inset_x : x1 - inset_x] = 255
            points = cv.goodFeaturesToTrack(
                self.previous,
                maxCorners=180,
                qualityLevel=0.025,
                minDistance=9,
                mask=mask,
                blockSize=7,
            )
            if points is not None and len(points) >= 12:
                moved, status, _ = cv.calcOpticalFlowPyrLK(
                    self.previous,
                    gray,
                    points,
                    None,
                    winSize=(21, 21),
                    maxLevel=3,
                    criteria=(cv.TERM_CRITERIA_EPS | cv.TERM_CRITERIA_COUNT, 20, 0.02),
                )
                valid = status.reshape(-1).astype(bool)
                shift = moved[valid, 0] - points[valid, 0]
                if len(shift) >= 8:
                    median = np.median(shift, axis=0)
                    distance = np.linalg.norm(shift - median, axis=1)
                    robust = shift[distance <= max(2.0, float(np.median(distance) * 2.5))]
                    if len(robust) >= 6:
                        delta = np.median(robust, axis=0)
                        self.center += np.clip(delta, (-10.0, -6.0), (10.0, 6.0))
        self.previous = gray
        return self._clamped()

    def _clamped(self) -> tuple[int, int, int, int]:
        half = np.array([self.width / 2, self.height / 2])
        limit = np.array(SOURCE_SIZE) - half
        self.center = np.clip(self.center, half, limit)
        x0, y0 = np.rint(self.center - half).astype(int)
        return x0, y0, x0 + self.width, y0 + self.height


def writer(path: Path, width: int, height: int, rate: int) -> sp.Popen[bytes]:
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-s",
        f"{width}x{height}",
        "-r",
        str(rate),
        "-pix_fmt",
        "bgr24",
        "-i",
        "-",
        "-an",
        "-threads",
        "2",
        "-c:v",
        "libx264",
        "-crf",
        "16",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(path),
    ]
    return sp.Popen(command, stdin=sp.PIPE)


def put_timestamp(tile: np.ndarray, frame: int) -> None:
    cv.putText(
        tile,
        f"F{frame:02d}   {frame / 24:.3f}s",
        (tile.shape[1] - 158, 28),
        cv.FONT_HERSHEY_SIMPLEX,
        0.53,
        (204, 210, 219),
        1,
        cv.LINE_AA,
    )


def compose_overview(
    destination: Path, stage: str, parent: str, child: str
) -> Path:
    videos = [
        source("light", "final"),
        source("g10", "motion"),
        source(stage, parent),
        source(stage, child),
    ]
    labels = [
        "Light · 实拍质感参考",
        "G10 motion · 连续时钟基线",
        f"{stage.upper()} {parent} · 父版对照",
        f"{stage.upper()} {child} · 本代候选",
    ]
    captures = [open_video(path) for path in videos]
    bars = [label_bar(768, text, index == 3) for index, text in enumerate(labels)]
    output = destination / "outputs/comparison.mp4"
    process = writer(output, 1536, 796, 24)
    assert process.stdin is not None
    try:
        for index in range(FRAME_COUNT):
            tiles = []
            for capture, bar in zip(captures, bars):
                ok, frame = capture.read()
                assert ok and frame.shape[:2] == SOURCE_SIZE[::-1]
                tile = np.vstack(
                    [bar, cv.resize(frame, (768, 356), interpolation=cv.INTER_AREA)]
                )
                put_timestamp(tile, index)
                tiles.append(tile)
            process.stdin.write(
                np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:])]).tobytes()
            )
    finally:
        process.stdin.close()
        for capture in captures:
            capture.release()
    assert process.wait() == 0
    encode_slow(output)
    return output


def compose_detail(
    destination: Path, stage: str, parent: str, child: str
) -> Path:
    paths = [source(stage, parent), source(stage, child)]
    labels = [
        f"{stage.upper()} {parent} · 父版同刻",
        f"{stage.upper()} {child} · 候选同刻",
    ]
    captures = [open_video(path) for path in paths]
    bars = [label_bar(832, text, index == 1) for index, text in enumerate(labels)]
    cropper = MotionCrop()
    crops = []
    output = destination / "outputs/detail-slow.mp4"
    process = writer(output, 1664, 506, 6)
    assert process.stdin is not None
    try:
        for index in range(FRAME_COUNT):
            frames = []
            for capture in captures:
                ok, frame = capture.read()
                assert ok and frame.shape[:2] == SOURCE_SIZE[::-1]
                frames.append(frame)
            x0, y0, x1, y1 = cropper.bounds(frames[0])
            crops.append(
                {
                    "frame": index,
                    "x": int(x0),
                    "y": int(y0),
                    "width": int(x1 - x0),
                    "height": int(y1 - y0),
                }
            )
            tiles = []
            for frame, bar in zip(frames, bars):
                tile = np.vstack([bar, frame[y0:y1, x0:x1]])
                put_timestamp(tile, index)
                tiles.append(tile)
            process.stdin.write(np.hstack(tiles).tobytes())
    finally:
        process.stdin.close()
        for capture in captures:
            capture.release()
    assert process.wait() == 0
    (destination / "evidence/detail-crops.json").write_text(
        json.dumps(
            {
                "source": parent,
                "applied_to": [parent, child],
                "method": "parent-only robust optical flow",
                "crops": crops,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    return output


def probe(path: Path) -> dict[str, str]:
    payload = json.loads(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,avg_frame_rate,nb_frames,duration,codec_name",
                "-of",
                "json",
                str(path),
            ]
        )
    )
    stream, = payload["streams"]
    capture = cv.VideoCapture(str(path))
    decoded = 0
    while capture.grab():
        decoded += 1
    capture.release()
    assert decoded == int(stream["nb_frames"]), path
    return stream


def audit(destination: Path, parent: str, child: str) -> None:
    expected = {
        f"outputs/{parent}.mp4",
        f"outputs/{child}.mp4",
        f"outputs/{parent}-slow.mp4",
        f"outputs/{child}-slow.mp4",
        "outputs/comparison.mp4",
        "outputs/comparison-slow.mp4",
        "outputs/detail-slow.mp4",
        f"takes/{parent}.mp4",
        f"takes/{child}.mp4",
    }
    found = {str(path.relative_to(destination)) for part in ["outputs","takes"] for path in (destination/part).glob("*.mp4")}
    assert found == expected, (found - expected, expected - found)
    media = {}
    for relative in sorted(found):
        path = destination / relative
        info = probe(path)
        raw = relative.startswith("takes/")
        assert int(info["nb_frames"]) == (107 if raw else FRAME_COUNT), path
        if raw:
            assert abs(float(info["duration"]) - 107 / 24) < 0.001, path
        else:
            duration = 16 if "slow" in path.stem else 4
            assert abs(float(info["duration"]) - duration) < 0.001, path
        media[relative] = {
            **info,
            "sha256": sha256(path),
            "bytes": path.stat().st_size,
        }
    (destination / "evidence/media.json").write_text(
        json.dumps(media, ensure_ascii=False, indent=2) + "\n"
    )
    print(f"verified {len(media)} media files for {destination.name}")


def main(argv: list[str]) -> None:
    if len(argv) != 4:
        raise SystemExit("usage: media.py STAGE PARENT CHILD")
    _, stage, parent, child = argv
    if not all(name.replace("-", "").isalnum() for name in (stage, parent, child)):
        raise SystemExit("stage and take names may contain only letters, digits, and hyphens")
    destination = ROUNDS / stage
    assert (destination / "outputs").is_dir(), destination
    assert (destination / "takes").is_dir(), destination
    (destination / "evidence").mkdir(exist_ok=True)
    encode_slow(source(stage, parent))
    encode_slow(source(stage, child))
    compose_detail(destination, stage, parent, child)
    compose_overview(destination, stage, parent, child)
    audit(destination, parent, child)


if __name__ == "__main__":
    main(sys.argv)
