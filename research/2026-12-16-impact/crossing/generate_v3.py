#!/usr/bin/env python3
"""Generate V3 by reconnecting to the source composition before train overlap."""

from pathlib import Path
import json
import math

import cv2
import numpy as np

import generate


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "brake-v3.mp4"
RECONNECT_FRAME = 67


def target_front(index: int) -> float:
    if index <= 45:
        return 1275.0 - 9.0 * index
    s = (index - 45) / (RECONNECT_FRAME - 45)
    s = np.clip(s, 0.0, 1.0)
    ease = s * s * (3.0 - 2.0 * s)
    return (1.0 - ease) * 870.0 + ease * generate._original_front(index)


def pitch(index: int) -> float:
    down = 6.0 * math.exp(-((index - 50.0) / 9.0) ** 2)
    rebound = 1.8 * math.exp(-((index - 62.0) / 5.0) ** 2)
    return down - rebound


def main() -> None:
    cv2.setNumThreads(2)
    frames = generate._load()
    shifts = generate._tracking(frames)
    drift = max(math.hypot(x, y) for x, y in shifts)
    if drift > 2.0:
        raise RuntimeError(f"stable-patch drift {drift:.3f}px exceeds stop condition")

    alpha_full = generate._reference_alpha(frames[-1])
    x0, y0, x1, y1 = generate.CROP
    sprite = frames[-1][y0:y1, x0:x1].copy()
    sprite_alpha = alpha_full[y0:y1, x0:x1].copy()
    removal_kernel = np.ones((41, 41), np.uint8)
    output = []
    wheel_degrees = 0.0
    previous_front = target_front(0)

    for index, frame in enumerate(frames):
        if index >= RECONNECT_FRAME:
            # The source already contains the correct same-frame train/SUV
            # depth order.  Preserve it byte-for-pixel instead of estimating a
            # foreground mask through the train roof.
            output.append(frame.copy())
            continue

        original_dx = generate._original_front(index) - generate.REF_FRONT_X
        removal = generate._translated_mask(alpha_full, original_dx)
        removal = cv2.dilate(np.uint8(removal > 16) * 255, removal_kernel)
        clean = generate._clean_road(frame, removal, index + 20261217)

        front = target_front(index)
        travel = previous_front - front
        wheel_degrees += math.degrees(travel / 42.0)
        previous_front = front
        moving = generate._rotate_wheels(sprite, sprite_alpha, wheel_degrees)
        moving, moving_alpha = generate._pitched(moving, sprite_alpha, pitch(index))
        left = int(round(front - (generate.REF_FRONT_X - x0)))
        generate._composite(clean, moving, moving_alpha, left, generate.REF_Y)

        output.append(clean)

    generate.OUTPUT = OUTPUT
    generate._encode(output)
    report = {
        "source_frames_inclusive": [generate.FIRST, generate.LAST],
        "output_frames": len(output),
        "fps": generate.FPS,
        "resolution": [frames[0].shape[1], frames[0].shape[0]],
        "stable_patch_max_translation_px": drift,
        "fast_approach_end_frame": 45,
        "reconnect_frames": [64, RECONNECT_FRAME],
        "untouched_source_from_frame": RECONNECT_FRAME,
        "front_x_at_reconnect": target_front(RECONNECT_FRAME),
        "source_front_x_at_reconnect": generate._original_front(RECONNECT_FRAME),
        "full_frame_warp": False,
        "color_transform": False,
        "crop": False,
    }
    (HERE / "metrics-v3.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
