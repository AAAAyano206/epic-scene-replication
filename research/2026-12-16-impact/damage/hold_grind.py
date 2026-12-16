#!/usr/bin/env python3
"""Carry the established right-door damage into the frontal tunnel take."""
from __future__ import annotations

import hashlib
import json
import subprocess as sp
from pathlib import Path

import cv2
import numpy as np

from hold_damage import adapt_light, opening_damage

cv2.setNumThreads(1)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = HERE.parent / "outputs/grind.mp4"
REFERENCE = HERE.parent / "outputs/quay.mp4"
OUTPUT = HERE / "grind-held.mp4"
REPORT = HERE / "grind-tracking.json"

# The contact-side door is strongly foreshortened.  The quadrilateral follows
# the red surface below the broken mirror/window and ends before the headlamp.
KEYS = {
    98: ((704, 355), (825, 398), (820, 420), (711, 390)),
    105: ((716, 352), (835, 399), (829, 422), (723, 387)),
    120: ((741, 346), (854, 395), (847, 420), (748, 383)),
    140: ((766, 337), (876, 391), (867, 416), (771, 377)),
    157: ((779, 330), (888, 388), (878, 412), (784, 370)),
}

# Use the long door rub only.  The large rear-quarter paint loss seen in the
# more lateral quay shot would become an implausible flat patch at this angle.
REFERENCE_DOOR = np.float32(((790, 410), (1055, 382), (1050, 430), (797, 475)))


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def quad(frame: int) -> np.ndarray:
    keys = sorted(KEYS)
    if frame <= keys[0]:
        return np.float32(KEYS[keys[0]])
    if frame >= keys[-1]:
        return np.float32(KEYS[keys[-1]])
    right = next(value for value in keys if value >= frame)
    left = keys[keys.index(right) - 1]
    amount = (frame - left) / (right - left)
    return np.float32(KEYS[left]) * (1 - amount) + np.float32(KEYS[right]) * amount


def red_visibility(frame: np.ndarray) -> np.ndarray:
    """Return only exposed red paint, excluding the grey car and torn glass."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    b, g, r = cv2.split(frame.astype(np.int16))
    red = (r > 112) & (r - np.maximum(b, g) > 42) & (hsv[:, :, 1] > 88)
    mask = np.uint8(red) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    return cv2.GaussianBlur(mask, (0, 0), 0.72).astype(np.float32) / 255.0


def load(path: Path) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    frames = []
    while True:
        ok, image = cap.read()
        if not ok:
            break
        frames.append(image)
    cap.release()
    return frames


def main() -> None:
    frames = load(SOURCE)
    reference = load(REFERENCE)
    assert len(frames) == len(reference) == 158 and frames[0].shape == (768, 1344, 3)
    texture, source_alpha = opening_damage(reference[0])
    door_only = np.zeros(source_alpha.shape, np.uint8)
    cv2.fillConvexPoly(door_only, np.int32(REFERENCE_DOOR), 255)
    source_alpha *= door_only.astype(np.float32) / 255.0
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
        "-pix_fmt", "bgr24", "-s", "1344x768", "-r", "24", "-i", "-", "-an",
        "-c:v", "libx264", "-threads", "2", "-filter_threads", "1", "-preset", "fast",
        "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUTPUT),
    ]
    encoder = sp.Popen(command, stdin=sp.PIPE)
    records = []
    for index, image in enumerate(frames):
        target = quad(index)
        matrix = cv2.getPerspectiveTransform(REFERENCE_DOOR, target)
        warped = cv2.warpPerspective(texture, matrix, (1344, 768), flags=cv2.INTER_CUBIC)
        alpha = cv2.warpPerspective(source_alpha, matrix, (1344, 768), flags=cv2.INTER_LINEAR)
        # Damage is created during frames 74–97.  It is only drawn from frame
        # 98, when the contact-side panel starts to emerge from behind the grey
        # car.  The red-paint visibility mask supplies the per-pixel occlusion.
        reveal = float(np.clip((index - 97) / 13.0, 0.0, 1.0))
        alpha = np.clip(alpha * red_visibility(image) * reveal * 0.72, 0.0, 1.0)
        relit = adapt_light(warped, image)
        result = np.uint8(image * (1 - alpha[:, :, None]) + relit * alpha[:, :, None] + 0.5)
        assert encoder.stdin is not None
        encoder.stdin.write(result.tobytes())
        points = np.argwhere(alpha > 0.04)
        records.append({
            "frame": index,
            "reveal": round(reveal, 4),
            "quad": np.round(target, 2).tolist(),
            "visible_damage_pixels": int(len(points)),
            "bbox": None if not len(points) else [int(points[:, 1].min()), int(points[:, 0].min()), int(points[:, 1].max() + 1), int(points[:, 0].max() + 1)],
        })
    assert encoder.stdin is not None
    encoder.stdin.close()
    assert encoder.wait() == 0
    REPORT.write_text(json.dumps({
        "source": {"path": SOURCE.relative_to(ROOT).as_posix(), "sha256": digest(SOURCE), "frames": 158, "fps": 24},
        "damage_reference": {"path": REFERENCE.relative_to(ROOT).as_posix(), "sha256": digest(REFERENCE)},
        "output": {"path": OUTPUT.relative_to(ROOT).as_posix(), "sha256": digest(OUTPUT), "bytes": OUTPUT.stat().st_size},
        "method": "foreshortened local homography clipped by exposed-red visibility",
        "frames": records,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
