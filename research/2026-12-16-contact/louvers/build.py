#!/usr/bin/env python3
"""Keep the same-car rear-window louvers present through arrival shot 108."""

from __future__ import annotations

import hashlib
import sys
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-contact/hinge/arrival.mp4"
GUARD = "--guard" in sys.argv
FOLDER = HERE.parent / "wing" if GUARD else HERE
FOLDER.mkdir(exist_ok=True)
OUTPUT = FOLDER / "arrival.mp4"


def spoiler(index):
    """Top edge of the foreground wing at x=342, measured on the clean plate."""
    y = np.interp(index, (0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44),
                  (341, 340, 339, 337, 335, 333, 329, 330, 330, 330, 330, 329))
    yy, xx = np.ogrid[0:768, 0:1344]
    # The projected edge crosses the lower-left end of the louver mask.
    # Keep the wing and its support from the current frame, including the highlight.
    return np.clip((y + .222 * (xx-342) - yy - 1) / 2., 0., 1.).astype(np.float32)

FPS = 24
COUNT = 136
SIZE = (1344, 768)
REFERENCE_FRAME = 44
REFERENCE_QUAD = np.float32(((371, 297), (650, 300), (613, 372), (383, 365)))
KEY_QUADS = {
    0: ((345, 312), (655, 294), (594, 365), (374, 383)),
    12: ((350, 310), (655, 293), (598, 367), (375, 381)),
    24: ((356, 306), (657, 292), (602, 368), (378, 378)),
    35: ((365, 301), (655, 296), (608, 370), (380, 371)),
    44: tuple(map(tuple, REFERENCE_QUAD)),
}


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def quad(index: int) -> np.ndarray:
    keys = sorted(KEY_QUADS)
    if index <= keys[0]:
        return np.float32(KEY_QUADS[keys[0]])
    if index >= keys[-1]:
        return np.float32(KEY_QUADS[keys[-1]])
    right = next(key for key in keys if key >= index)
    left = keys[keys.index(right) - 1]
    amount = (index - left) / (right - left)
    return np.float32(KEY_QUADS[left]) * (1.0 - amount) + np.float32(KEY_QUADS[right]) * amount


def load_reference() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    capture = cv2.VideoCapture(str(SOURCE), cv2.CAP_FFMPEG)
    capture.set(cv2.CAP_PROP_POS_FRAMES, REFERENCE_FRAME)
    ok, frame = capture.read()
    capture.release()
    if not ok:
        raise RuntimeError("cannot decode reference frame")
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    region = np.zeros(gray.shape, np.uint8)
    cv2.fillPoly(region, [np.int32(((438, 296), (629, 307), (590, 342), (376, 357), (370, 335)))], 255)
    candidate = np.uint8((gray < 104) & (region > 0)) * 255
    candidate = cv2.morphologyEx(candidate, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(candidate)
    mask = np.zeros_like(candidate)
    for label in range(1, count):
        x, y, width, height, area = stats[label]
        if area >= 24 and width >= 14 and height >= 3 and width / max(height, 1) >= 1.5:
            mask[labels == label] = 255
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
    alpha = cv2.GaussianBlur(mask, (5, 5), 0.8).astype(np.float32) / 255.0
    region_alpha = cv2.GaussianBlur(region, (9, 9), 1.8).astype(np.float32) / 255.0
    return frame, alpha, region_alpha


def main() -> None:
    cv2.setNumThreads(2)
    reference, reference_alpha, reference_region = load_reference()
    capture = cv2.VideoCapture(str(SOURCE), cv2.CAP_FFMPEG)
    if int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) != COUNT:
        raise RuntimeError("source is not 136 frames")
    process = subprocess.Popen([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1344x768", "-r", "24", "-i", "pipe:0",
        "-an", "-c:v", "libx264", "-threads", "2", "-filter_threads", "1", "-preset", "fast", "-crf", "14",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUTPUT),
    ], stdin=subprocess.PIPE)
    assert process.stdin is not None
    selected = (0, 8, 16, 24, 28, 32, 36, 44)
    before: dict[int, np.ndarray] = {}
    after: dict[int, np.ndarray] = {}
    records = []
    for index in range(COUNT):
        ok, frame = capture.read()
        if not ok:
            raise RuntimeError(f"source ended at {index}")
        if index <= 43:
            matrix = cv2.getPerspectiveTransform(REFERENCE_QUAD, quad(index))
            texture = cv2.warpPerspective(reference, matrix, SIZE, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
            alpha = cv2.warpPerspective(reference_alpha, matrix, SIZE, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            # Source louvers are already established by frame 36; fade the
            # held texture off while the original image takes over.
            takeover = 1.0 if index <= 35 else (44 - index) / 9.0
            alpha = alpha * takeover * 0.96
            # Frames 28–43 contain the generated louvers emerging at a
            # different phase. Cover that transition with the same-car glass,
            # then hand back to the original reference frame.
            if index >= 28:
                region = cv2.warpPerspective(reference_region, matrix, SIZE, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
                region_takeover = 0.94 if index <= 35 else 0.94 * (44 - index) / 9.0
                alpha = np.maximum(alpha, region * region_takeover)
            alpha = np.clip(alpha, 0.0, 1.0)
            if GUARD:
                alpha *= spoiler(index)
            result = np.uint8(frame.astype(np.float32) * (1.0 - alpha[..., None]) + texture.astype(np.float32) * alpha[..., None] + 0.5)
            active = alpha > 0.001
            result[~active] = frame[~active]
        else:
            alpha = np.zeros(frame.shape[:2], np.float32)
            result = frame.copy()
            takeover = 0.0
        # Explicitly protect the previous hinge repair and the whole door.
        if not np.array_equal(result[285:410, 880:1060], frame[285:410, 880:1060]):
            raise RuntimeError(f"right mirror changed at {index}")
        if not np.array_equal(result[390:540, 560:1080], frame[390:540, 560:1080]):
            raise RuntimeError(f"door changed at {index}")
        if GUARD and index < 44:
            protected = spoiler(index) == 0
            assert np.array_equal(frame[protected], result[protected]), index
        process.stdin.write(np.ascontiguousarray(result).tobytes())
        if index in selected:
            before[index], after[index] = frame.copy(), result.copy()
        records.append({"frame": index, "takeover": round(float(takeover), 4), "active_pixels": int(np.count_nonzero(alpha > 0.05))})
    capture.release()
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("ffmpeg encode failed")

    rows = []
    for label, images in (("OLD", before), ("NEW", after)):
        cells = []
        for index in selected:
            crop = images[index][270:400, 340:680]
            crop = cv2.resize(crop, (510, 195), interpolation=cv2.INTER_CUBIC)
            cv2.putText(crop, f"{label} {index:03d}", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (245, 245, 245), 1, cv2.LINE_AA)
            cells.append(crop)
        rows.append(np.hstack(cells))
    cv2.imwrite(str(FOLDER / "review.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 95])
    (FOLDER / "metrics.json").write_text(json.dumps({
        "source": {"path": SOURCE.relative_to(ROOT).as_posix(), "sha256": sha(SOURCE)},
        "output": {"path": OUTPUT.relative_to(ROOT).as_posix(), "sha256": sha(OUTPUT), "frames": COUNT, "fps": FPS, "size": list(SIZE)},
        "reference_frame": REFERENCE_FRAME,
        "method": "same-car frame-44 dark louver texture, manual window homography, original reflection preserved outside slat alpha",
        "protected": ["right mirror", "right door and damage"] + (["spoiler and support"] if GUARD else []),
        "frames": records,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
