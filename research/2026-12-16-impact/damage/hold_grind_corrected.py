#!/usr/bin/env python3
"""Correct the tunnel damage projection so it remains behind the front wheel."""
from __future__ import annotations

import json
import subprocess as sp
from pathlib import Path

import cv2
import numpy as np

from hold_damage import adapt_light, opening_damage
from hold_grind import REFERENCE_DOOR, SOURCE, REFERENCE, digest, load, red_visibility

cv2.setNumThreads(1)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUTPUT = HERE / "grind-corrected.mp4"
REPORT = HERE / "grind-corrected-tracking.json"

# These anchors stop at the trailing edge of the visible front wheel arch.
# The headlamp and bonnet begin to the right of this surface in every frame.
SIDE_KEYS = {
    98: ((696, 344), (775, 373), (772, 395), (703, 373)),
    105: ((701, 342), (781, 373), (778, 396), (708, 370)),
    120: ((707, 338), (790, 371), (786, 395), (714, 367)),
    140: ((716, 330), (797, 366), (793, 390), (723, 360)),
    157: ((723, 324), (802, 362), (798, 386), (730, 354)),
}

# A second hard matte describes the actual side surface.  It is independent
# from the damage homography, so an anchor error cannot leak onto the wheel,
# headlamp or bonnet.
CLIP_KEYS = {
    98: ((681, 311), (792, 345), (791, 431), (692, 419)),
    120: ((692, 306), (808, 340), (804, 438), (700, 424)),
    140: ((703, 300), (814, 334), (810, 438), (710, 420)),
    157: ((711, 295), (819, 331), (815, 436), (717, 415)),
}


def interpolate(values: dict[int, tuple], frame: int) -> np.ndarray:
    keys = sorted(values)
    if frame <= keys[0]:
        return np.float32(values[keys[0]])
    if frame >= keys[-1]:
        return np.float32(values[keys[-1]])
    right = next(value for value in keys if value >= frame)
    left = keys[keys.index(right) - 1]
    amount = (frame - left) / (right - left)
    return np.float32(values[left]) * (1 - amount) + np.float32(values[right]) * amount


def main() -> None:
    frames, reference = load(SOURCE), load(REFERENCE)
    assert len(frames) == len(reference) == 158
    texture, source_alpha = opening_damage(reference[0])
    door_only = np.zeros(source_alpha.shape, np.uint8)
    cv2.fillConvexPoly(door_only, np.int32(REFERENCE_DOOR), 255)
    source_alpha *= door_only.astype(np.float32) / 255.0
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", "1344x768", "-r", "24", "-i", "-", "-an", "-c:v", "libx264", "-threads", "2",
        "-filter_threads", "1", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(OUTPUT),
    ]
    encoder = sp.Popen(command, stdin=sp.PIPE)
    records = []
    for index, image in enumerate(frames):
        target = interpolate(SIDE_KEYS, index)
        matrix = cv2.getPerspectiveTransform(REFERENCE_DOOR, target)
        warped = cv2.warpPerspective(texture, matrix, (1344, 768), flags=cv2.INTER_CUBIC)
        alpha = cv2.warpPerspective(source_alpha, matrix, (1344, 768), flags=cv2.INTER_LINEAR)
        side_matte = np.zeros(alpha.shape, np.uint8)
        clip = interpolate(CLIP_KEYS, index)
        cv2.fillConvexPoly(side_matte, np.int32(np.round(clip)), 255, cv2.LINE_AA)
        side_matte = cv2.GaussianBlur(side_matte, (0, 0), 0.55).astype(np.float32) / 255.0
        reveal = float(np.clip((index - 97) / 13.0, 0.0, 1.0))
        alpha = np.clip(alpha * red_visibility(image) * side_matte * reveal * 0.66, 0.0, 1.0)
        relit = adapt_light(warped, image)
        result = np.uint8(image * (1 - alpha[:, :, None]) + relit * alpha[:, :, None] + 0.5)
        assert encoder.stdin is not None
        encoder.stdin.write(result.tobytes())
        points = np.argwhere(alpha > 0.04)
        records.append({
            "frame": index,
            "visible_damage_pixels": int(len(points)),
            "damage_quad": np.round(target, 2).tolist(),
            "side_clip": np.round(clip, 2).tolist(),
            "bbox": None if not len(points) else [int(points[:, 1].min()), int(points[:, 0].min()), int(points[:, 1].max() + 1), int(points[:, 0].max() + 1)],
        })
    assert encoder.stdin is not None
    encoder.stdin.close()
    assert encoder.wait() == 0
    REPORT.write_text(json.dumps({
        "source": {"path": SOURCE.relative_to(ROOT).as_posix(), "sha256": digest(SOURCE)},
        "output": {"path": OUTPUT.relative_to(ROOT).as_posix(), "sha256": digest(OUTPUT), "bytes": OUTPUT.stat().st_size},
        "constraint": "right side panel after front wheel trailing edge; hard exclusion of headlamp and bonnet",
        "frames": records,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
