#!/usr/bin/env python3
"""Extract only the blue foreground car from link-final frames 0..26."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-impact/stripe/link-final.mp4"
OUTPUT = HERE / "blue.npz"
CHECK = HERE / "blue.jpg"
FRAME_COUNT = 46
LAST_VISIBLE = 26

# Hand-checked left edge of the visible blue car. Linear interpolation is used
# between keys only to reject the black pursuit car from GrabCut's search area.
LEFT_KEYS = ((0, 0), (6, 0), (10, 45), (15, 285), (20, 635), (24, 1050), (26, 1235))

# Directly marked outer envelopes. They are deliberately a few pixels outside
# the visible paint because they only clip GrabCut; they never create foreground.
OUTLINE_KEYS = {
    0: ((25, 305), (160, 300), (275, 245), (650, 235), (930, 375), (1343, 415), (1343, 767), (0, 767), (0, 420), (25, 305)),
    5: ((0, 305), (180, 285), (350, 235), (720, 220), (1040, 385), (1343, 430), (1343, 767), (0, 767), (0, 430), (0, 305)),
    10: ((40, 290), (235, 275), (410, 220), (770, 205), (1120, 250), (1343, 250), (1343, 767), (35, 767), (35, 430), (40, 290)),
    15: ((270, 300), (585, 285), (720, 215), (1080, 165), (1343, 165), (1343, 165), (1343, 767), (270, 767), (270, 560), (270, 300)),
    20: ((620, 340), (850, 315), (980, 255), (1280, 195), (1343, 195), (1343, 195), (1343, 767), (620, 767), (620, 620), (620, 340)),
    24: ((1050, 285), (1260, 270), (1343, 270), (1343, 270), (1343, 270), (1343, 767), (1030, 767), (1030, 660), (1070, 450), (1050, 285)),
    26: ((1230, 340), (1343, 325), (1343, 325), (1343, 325), (1343, 325), (1343, 767), (1215, 767), (1215, 710), (1240, 520), (1230, 340)),
}

REAR_WHEEL_KEYS = ((0, 80, 575, 62, 112), (5, 82, 675, 72, 112), (10, 230, 700, 96, 125), (15, 600, 755, 130, 165), (20, 980, 775, 148, 175), (24, 1300, 780, 150, 178), (26, 1450, 780, 150, 178))
FRONT_WHEEL_KEYS = ((0, 720, 735, 135, 175), (5, 1100, 780, 150, 185), (10, 1460, 790, 155, 190), (26, 2000, 790, 155, 190))


def expected_left(frame_number: int) -> int:
    for (fa, xa), (fb, xb) in zip(LEFT_KEYS, LEFT_KEYS[1:]):
        if fa <= frame_number <= fb:
            t = (frame_number - fa) / (fb - fa)
            return int(round(xa * (1.0 - t) + xb * t))
    return LEFT_KEYS[-1][1]


def interpolate_keys(keys, frame_number: int) -> np.ndarray:
    ordered = sorted(keys.items()) if isinstance(keys, dict) else [(row[0], row[1:]) for row in keys]
    if frame_number <= ordered[0][0]:
        return np.asarray(ordered[0][1], np.float32)
    for (fa, va), (fb, vb) in zip(ordered, ordered[1:]):
        if fa <= frame_number <= fb:
            t = (frame_number - fa) / (fb - fa)
            return np.asarray(va, np.float32) * (1.0 - t) + np.asarray(vb, np.float32) * t
    return np.asarray(ordered[-1][1], np.float32)


def manual_envelope(frame_number: int) -> np.ndarray:
    mask = np.zeros((768, 1344), np.uint8)
    points = np.rint(interpolate_keys(OUTLINE_KEYS, frame_number)).astype(np.int32)
    cv2.fillPoly(mask, [points], 255)
    return mask


def wheel_mask(frame_number: int) -> np.ndarray:
    mask = np.zeros((768, 1344), np.uint8)
    for keys in (REAR_WHEEL_KEYS, FRONT_WHEEL_KEYS):
        x, y, rx, ry = interpolate_keys(keys, frame_number)
        cv2.ellipse(mask, (round(x), round(y)), (round(rx), round(ry)), 0, 0, 360, 255, -1, cv2.LINE_AA)
    return mask


def paint_seed(frame: np.ndarray, frame_number: int) -> np.ndarray:
    blue, green, red = cv2.split(frame.astype(np.int16))
    yy, xx = np.indices(frame.shape[:2])
    left = expected_left(frame_number)
    seed = (
        (blue - red > 18)
        & (blue > 105)
        & (green > 85)
        & (yy > 235)
        & (xx >= max(0, left - 20))
    )
    seed = np.uint8(seed) * 255
    seed = cv2.morphologyEx(seed, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(seed, 8)
    candidates = [index for index in range(1, count) if stats[index, 4] > 500]
    if not candidates:
        raise RuntimeError(f"blue paint not found in frame {frame_number}")
    # The paint is the largest cyan component inside the hand-checked motion gate.
    winner = max(candidates, key=lambda index: stats[index, 4])
    return np.uint8(labels == winner) * 255


def extract_alpha(frame: np.ndarray, frame_number: int) -> np.ndarray:
    seed = paint_seed(frame, frame_number)
    points = np.column_stack(np.where(seed > 0))[:, ::-1].astype(np.int32)
    hull = cv2.convexHull(points)
    rough = np.zeros(seed.shape, np.uint8)
    cv2.fillConvexPoly(rough, hull, 255)
    rough = cv2.dilate(rough, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (81, 81)))
    # The car can leave through every frame edge, so mask-mode initialization is
    # used instead of GrabCut's inset rectangle mode.
    mask = np.full(seed.shape, cv2.GC_BGD, np.uint8)
    mask[rough > 0] = cv2.GC_PR_FGD
    mask[cv2.erode(seed, np.ones((5, 5), np.uint8)) > 0] = cv2.GC_FGD
    background_model = np.zeros((1, 65), np.float64)
    foreground_model = np.zeros((1, 65), np.float64)
    cv2.grabCut(frame, mask, None, background_model, foreground_model, 4, cv2.GC_INIT_WITH_MASK)
    alpha = np.uint8((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD)) * 255
    # Retain only components connected to the verified blue paint. This removes
    # the old black pursuit car, road, sky and reflections even when colors meet.
    count, labels, stats, _ = cv2.connectedComponentsWithStats(alpha, 8)
    keep = np.zeros(alpha.shape, np.uint8)
    touched = np.unique(labels[seed > 0])
    for component in touched:
        if component and stats[component, 4] > 80:
            keep[labels == component] = 255
    keep = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    keep[rough == 0] = 0
    keep[manual_envelope(frame_number) == 0] = 0
    keep = np.maximum(keep, wheel_mask(frame_number))
    return cv2.GaussianBlur(keep, (0, 0), 1.15)


def make_check(frames: list[np.ndarray], alpha: np.ndarray) -> None:
    tiles = []
    for index in range(30):
        if index < len(frames):
            matte = alpha[index].astype(np.float32)[..., None] / 255.0
            gray = np.full_like(frames[index], 112)
            composite = np.uint8(frames[index] * matte + gray * (1.0 - matte))
        else:
            composite = np.full((768, 1344, 3), 112, np.uint8)
        tile = cv2.resize(composite, (224, 128), interpolation=cv2.INTER_AREA)
        cv2.putText(tile, str(index), (5, 18), 0, 0.55, (250, 250, 250), 1, cv2.LINE_AA)
        tiles.append(tile)
    board = np.vstack([np.hstack(tiles[row : row + 6]) for row in range(0, 30, 6)])
    cv2.imwrite(str(CHECK), board, [cv2.IMWRITE_JPEG_QUALITY, 94])


def main() -> None:
    cv2.setNumThreads(1)
    capture = cv2.VideoCapture(str(SOURCE), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    assert len(frames) == FRAME_COUNT
    alpha = np.zeros((FRAME_COUNT, 768, 1344), np.uint8)
    for frame_number in range(LAST_VISIBLE + 1):
        alpha[frame_number] = extract_alpha(frames[frame_number], frame_number)
    assert not np.any(alpha[LAST_VISIBLE + 1 :])
    np.savez_compressed(OUTPUT, alpha=alpha)
    make_check(frames, alpha)
    print({"shape": alpha.shape, "dtype": str(alpha.dtype), "last_visible": LAST_VISIBLE})


if __name__ == "__main__":
    main()
