#!/usr/bin/env python3
"""Remove the generated mirror fan while preserving its short attached root."""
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
SOURCE = HERE.parent / "outputs/divide.mp4"
OUTPUT = HERE / "divide-held.mp4"
REPORT = HERE / "tracking.json"

# Distal part of the right mirror anomaly.  The attached 12–24 pixel root is
# intentionally outside these polygons and remains as a short folded shell.
POLYGONS = {
    92: ((979, 240), (1018, 242), (1021, 268), (978, 268)),
    96: ((987, 246), (1027, 250), (1026, 276), (986, 274)),
    104: ((1014, 270), (1067, 274), (1068, 302), (1014, 298)),
    112: ((1034, 285), (1091, 288), (1092, 318), (1033, 314)),
    120: ((1045, 305), (1108, 311), (1109, 342), (1045, 336)),
    128: ((1050, 329), (1115, 333), (1115, 364), (1049, 357)),
    136: ((1055, 359), (1132, 367), (1131, 399), (1054, 390)),
    140: ((1060, 377), (1139, 384), (1136, 417), (1059, 408)),
    144: ((1058, 396), (1137, 403), (1136, 439), (1057, 427)),
    147: ((1055, 413), (1135, 421), (1133, 457), (1054, 445)),
    152: ((1045, 436), (1129, 447), (1126, 483), (1044, 471)),
    157: ((1037, 461), (1124, 473), (1120, 510), (1036, 496)),
}


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def polygon(frame: int) -> np.ndarray:
    keys = sorted(POLYGONS)
    if frame <= keys[0]:
        return np.float32(POLYGONS[keys[0]])
    if frame >= keys[-1]:
        return np.float32(POLYGONS[keys[-1]])
    right = next(key for key in keys if key >= frame)
    left = keys[keys.index(right) - 1]
    amount = (frame - left) / (right - left)
    return np.float32(POLYGONS[left]) * (1 - amount) + np.float32(POLYGONS[right]) * amount


def remove_fan(frame: np.ndarray, index: int) -> tuple[np.ndarray, np.ndarray]:
    if index < min(POLYGONS):
        return frame, np.zeros(frame.shape[:2], np.float32)
    region = np.zeros(frame.shape[:2], np.uint8)
    cv2.fillConvexPoly(region, np.int32(np.round(polygon(index))), 255, cv2.LINE_AA)
    # Reconstruct the visible road plane from same-frame pixels above and to
    # the right of the blade.  Rejecting bright markings, dark seams and high
    # saturation prevents the car and lane stripe from bleeding into the fit.
    points = np.int32(np.round(polygon(index)))
    x0, y0 = points.min(axis=0)
    x1, y1 = points.max(axis=0)
    pad = 20
    yy, xx = np.mgrid[y0 - pad:y1 + pad + 1, x0 - pad:x1 + pad + 1]
    pixels = frame[yy, xx]
    hsv = cv2.cvtColor(pixels, cv2.COLOR_BGR2HSV)
    valid = (
        (region[yy, xx] == 0)
        & (hsv[:, :, 1] < 85)
        & (hsv[:, :, 2] > 65)
        & (hsv[:, :, 2] < 200)
        & ((yy < y0 + 3) | (xx > x1 - 3))
    )
    nx = (xx[valid] - x0) / 100.0
    ny = (yy[valid] - y0) / 100.0
    design = np.column_stack((np.ones(len(nx)), nx, ny, nx * ny, nx * nx, ny * ny))
    values = pixels[valid].astype(np.float64)
    keep = np.ones(len(nx), dtype=bool)
    for _ in range(3):
        coefficients = np.linalg.lstsq(design[keep], values[keep], rcond=None)[0]
        residual = np.max(np.abs(design @ coefficients - values), axis=1)
        median = np.median(residual[keep])
        deviation = np.median(np.abs(residual[keep] - median)) + 1.0
        keep = residual < median + 2.5 * deviation

    height, width = frame.shape[:2]
    full_y, full_x = np.mgrid[:height, :width]
    full_nx = (full_x - x0) / 100.0
    full_ny = (full_y - y0) / 100.0
    full_design = np.stack((
        np.ones_like(full_nx), full_nx, full_ny, full_nx * full_ny,
        full_nx * full_nx, full_ny * full_ny,
    ), axis=-1)
    surface = np.clip(full_design @ coefficients, 0, 255)

    # A clipped same-frame high-frequency residual keeps road grain while
    # excluding large translated structures.  There is no temporal borrowing.
    sample_x = np.minimum(full_x + 100, width - 1).astype(np.float32)
    sample_y = full_y.astype(np.float32)
    texture = cv2.remap(frame, sample_x, sample_y, cv2.INTER_LINEAR).astype(np.float64)
    low = cv2.GaussianBlur(texture, (0, 0), 1.2)
    surface = np.clip(surface + np.clip(texture - low, -4, 4), 0, 255)

    alpha = cv2.GaussianBlur(region, (0, 0), 1.8).astype(np.float64) / 255.0
    result = np.uint8(frame * (1 - alpha[:, :, None]) + surface * alpha[:, :, None] + 0.5)
    return result, alpha


def main() -> None:
    cap = cv2.VideoCapture(str(SOURCE), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == 158 and round(cap.get(cv2.CAP_PROP_FPS)) == 24
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", "1344x768", "-r", "24", "-i", "-", "-an", "-c:v", "libx264", "-threads", "2",
        "-filter_threads", "1", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(OUTPUT),
    ]
    encoder = sp.Popen(command, stdin=sp.PIPE)
    records = []
    for index in range(158):
        ok, frame = cap.read()
        assert ok
        result, alpha = remove_fan(frame, index)
        assert encoder.stdin is not None
        encoder.stdin.write(result.tobytes())
        points = np.argwhere(alpha > 0.05)
        records.append({
            "frame": index,
            "changed_pixels": int(len(points)),
            "bbox": None if not len(points) else [int(points[:, 1].min()), int(points[:, 0].min()), int(points[:, 1].max() + 1), int(points[:, 0].max() + 1)],
        })
    cap.release()
    assert encoder.stdin is not None
    encoder.stdin.close()
    assert encoder.wait() == 0
    REPORT.write_text(json.dumps({
        "source": {"path": SOURCE.relative_to(ROOT).as_posix(), "sha256": digest(SOURCE), "frames": 158, "fps": 24},
        "output": {"path": OUTPUT.relative_to(ROOT).as_posix(), "sha256": digest(OUTPUT), "bytes": OUTPUT.stat().st_size},
        "method": "same-frame robust road-plane reconstruction with clipped spatial grain; distal fan only; short mirror root retained",
        "frames": records,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
