#!/usr/bin/env python3
"""Keep the opening-frame door damage attached to the same moving body panel.

The source video already contains a stable car and camera move.  This script
extracts only the non-red damage pixels from frame zero, maps them through a
piecewise planar body-panel model, and adapts their luminance to every target
frame.  Manual panel anchors prevent long optical-flow drift.  Sparse LK flow
between anchors supplies a small translation correction for generated-frame
motion that is not captured by linear interpolation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess as sp
from pathlib import Path

import cv2
import numpy as np

cv2.setNumThreads(1)

FPS = 24
SOURCE_QUAD = np.float32(((672, 407), (1056, 374), (1037, 461), (686, 501)))

# Four landmarks describe the visible passenger-side surface, ordered
# rear-upper, front-upper, front-lower, rear-lower.  These are deliberate
# corrections at changes in perspective.  Intermediate frames are continuous.
PANEL_KEYFRAMES = {
    0: ((672, 407), (1056, 374), (1037, 461), (686, 501)),
    20: ((683, 404), (1048, 366), (1025, 456), (697, 497)),
    40: ((742, 392), (1042, 354), (1019, 448), (754, 487)),
    50: ((749, 386), (1021, 347), (995, 444), (758, 483)),
    60: ((744, 380), (1005, 342), (979, 442), (750, 480)),
    80: ((712, 374), (992, 337), (966, 440), (718, 478)),
    100: ((684, 370), (983, 334), (957, 439), (691, 477)),
    120: ((665, 368), (976, 332), (951, 438), (674, 477)),
    140: ((653, 367), (973, 331), (948, 438), (664, 477)),
    157: ((647, 366), (971, 330), (947, 438), (659, 477)),
}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def interpolate_quad(frame: int) -> np.ndarray:
    keys = sorted(PANEL_KEYFRAMES)
    if frame <= keys[0]:
        return np.float32(PANEL_KEYFRAMES[keys[0]])
    if frame >= keys[-1]:
        return np.float32(PANEL_KEYFRAMES[keys[-1]])
    right = next(key for key in keys if key >= frame)
    left = keys[keys.index(right) - 1]
    amount = (frame - left) / (right - left)
    return np.float32(PANEL_KEYFRAMES[left]) * (1 - amount) + np.float32(PANEL_KEYFRAMES[right]) * amount


def opening_damage(frame: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return the source colour and a feathered mask for actual damaged paint."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    red_excess = frame[:, :, 2].astype(np.int16) - np.maximum(frame[:, :, 0], frame[:, :, 1]).astype(np.int16)
    region = np.zeros(frame.shape[:2], np.uint8)
    # Rear-quarter gouge and long door gouge.  The polygons avoid the wheel,
    # intake, window, mirror, and undamaged upper shoulder highlight.
    cv2.fillPoly(region, [np.int32(((682, 432), (726, 416), (789, 420), (820, 441), (797, 481), (719, 491), (681, 466)))], 255)
    cv2.fillPoly(region, [np.int32(((793, 416), (1055, 382), (1050, 423), (797, 475)))], 255)
    non_red = ((red_excess < 66) | (hsv[:, :, 1] < 92)) & (hsv[:, :, 2] < 242)
    mask = np.uint8((region > 0) & non_red) * 255
    # Keep the large physical gouge connected while rejecting isolated red
    # compression pixels.  Feathering is sub-pixel only and does not blur the
    # source detail itself.
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8), iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    # These dark lines belong to the original door construction.  The target
    # frame already has its own seam and black waist trim, so copying either
    # one would create a doubled, sliding line that reads as a compositing bug.
    cv2.line(mask, (794, 374), (838, 515), 0, 11, cv2.LINE_AA)
    cv2.line(mask, (670, 496), (1058, 437), 0, 7, cv2.LINE_AA)
    alpha = cv2.GaussianBlur(mask, (0, 0), 0.85).astype(np.float32) / 255.0
    return frame.copy(), alpha


def anchor_features(gray: np.ndarray, quad: np.ndarray) -> np.ndarray:
    mask = np.zeros(gray.shape, np.uint8)
    expanded = cv2.convexHull(np.int32(quad + np.float32(((-28, -34), (20, -30), (20, 25), (-20, 25)))))
    cv2.fillConvexPoly(mask, expanded, 255)
    # Damage itself and spinning wheels are unsuitable tracking surfaces.
    cv2.fillConvexPoly(mask, np.int32(quad), 0)
    points = cv2.goodFeaturesToTrack(gray, 80, 0.012, 7, mask=mask, blockSize=7)
    if points is None or len(points) < 8:
        return np.empty((0, 1, 2), np.float32)
    return points


def flow_translation(anchor: np.ndarray, current: np.ndarray, quad: np.ndarray) -> tuple[float, float, int]:
    """Estimate a bounded residual after the manual homography prediction."""
    ga = cv2.cvtColor(anchor, cv2.COLOR_BGR2GRAY)
    gc = cv2.cvtColor(current, cv2.COLOR_BGR2GRAY)
    points = anchor_features(ga, quad)
    if len(points) < 8:
        return 0.0, 0.0, 0
    found, status, error = cv2.calcOpticalFlowPyrLK(
        ga, gc, points, None, winSize=(27, 27), maxLevel=3,
        criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01),
    )
    valid = (status[:, 0] == 1) & (error[:, 0] < 18)
    if valid.sum() < 7:
        return 0.0, 0.0, int(valid.sum())
    delta = found[valid, 0] - points[valid, 0]
    median = np.median(delta, axis=0)
    # Manual points encode the dominant move.  LK is used only for the small,
    # generated-frame residual, so a strict cap prevents background lock-on.
    return float(np.clip(median[0], -2.5, 2.5)), float(np.clip(median[1], -2.5, 2.5)), int(valid.sum())


def adapt_light(texture: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Retain scratch colour while following the target panel's illumination."""
    tex = texture.astype(np.float32) / 255.0
    tgt = target.astype(np.float32) / 255.0
    source_luma = cv2.cvtColor(texture, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    target_luma = cv2.cvtColor(target, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    gain = np.clip((0.38 + 0.82 * target_luma) / (0.48 + 0.52 * source_luma), 0.65, 1.38)
    result = tex * gain[:, :, None]
    # Silver and bare-metal regions stay neutral under the changing sunrise.
    neutral = np.mean(result, axis=2, keepdims=True)
    result = result * 0.72 + neutral * 0.28
    return np.uint8(np.clip(result * 255.0 + 0.5, 0, 255))


def render(source: Path, output: Path, report: Path) -> None:
    repository = Path(__file__).resolve().parents[3]
    cap = cv2.VideoCapture(str(source), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    assert count == 158 and round(cap.get(cv2.CAP_PROP_FPS)) == FPS and (width, height) == (1344, 768)
    frames = []
    while True:
        ok, image = cap.read()
        if not ok:
            break
        frames.append(image)
    cap.release()
    assert len(frames) == count

    texture, source_alpha = opening_damage(frames[0])
    key_images = {key: frames[key] for key in PANEL_KEYFRAMES}
    ffmpeg = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", str(FPS), "-i", "-",
        "-an", "-c:v", "libx264", "-threads", "2", "-filter_threads", "1",
        "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    process = sp.Popen(ffmpeg, stdin=sp.PIPE)
    records = []
    keys = sorted(PANEL_KEYFRAMES)
    for index, image in enumerate(frames):
        quad = interpolate_quad(index)
        anchor_index = min(keys, key=lambda value: abs(value - index))
        dx, dy, tracked = flow_translation(key_images[anchor_index], image, np.float32(PANEL_KEYFRAMES[anchor_index]))
        # Flow measured from a non-identical anchor contains the interval's
        # expected motion.  Its bounded contribution is deliberately small.
        if anchor_index != index:
            quad += np.float32((dx * 0.28, dy * 0.28))
        matrix = cv2.getPerspectiveTransform(SOURCE_QUAD, quad)
        warped_texture = cv2.warpPerspective(texture, matrix, (width, height), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
        warped_alpha = cv2.warpPerspective(source_alpha, matrix, (width, height), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        # Preserve the generated opening exactly and crossfade before its own
        # disappearing damage becomes visible.
        takeover = float(np.clip((index - 39) / 15.0, 0.0, 1.0))
        alpha = np.clip(warped_alpha * takeover * 0.96, 0.0, 1.0)
        relit = adapt_light(warped_texture, image)
        composed = np.uint8(image.astype(np.float32) * (1.0 - alpha[:, :, None]) + relit.astype(np.float32) * alpha[:, :, None] + 0.5)
        visible = np.argwhere(alpha > 0.05)
        if len(visible):
            y0, x0 = visible.min(axis=0)
            y1, x1 = visible.max(axis=0)
            centroid = visible.mean(axis=0)
            alpha_bbox = [int(x0), int(y0), int(x1 + 1), int(y1 + 1)]
            alpha_centroid = [round(float(centroid[1]), 3), round(float(centroid[0]), 3)]
        else:
            alpha_bbox, alpha_centroid = None, None
        assert process.stdin is not None
        process.stdin.write(composed.tobytes())
        records.append({
            "frame": index,
            "takeover": round(takeover, 4),
            "tracked_points": tracked,
            "flow_residual": [round(dx, 3), round(dy, 3)],
            "panel_quad": np.round(quad, 2).tolist(),
            "active_pixels": int(np.count_nonzero(alpha > 0.05)),
            "alpha_bbox": alpha_bbox,
            "alpha_centroid": alpha_centroid,
        })
    assert process.stdin is not None
    process.stdin.close()
    assert process.wait() == 0
    report.write_text(json.dumps({
        "source": {"path": source.resolve().relative_to(repository).as_posix(), "sha256": sha256(source), "frames": count, "fps": FPS, "size": [width, height]},
        "output": {"path": output.resolve().relative_to(repository).as_posix(), "sha256": sha256(output), "bytes": output.stat().st_size},
        "method": "manual planar anchors + bounded sparse LK translation + local homography + luminance-adaptive damage texture",
        "frames": records,
    }, ensure_ascii=False, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path(__file__).parents[1] / "outputs/quay.mp4")
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "quay-held.mp4")
    parser.add_argument("--report", type=Path, default=Path(__file__).parent / "tracking.json")
    args = parser.parse_args()
    render(args.source, args.output, args.report)


if __name__ == "__main__":
    main()
