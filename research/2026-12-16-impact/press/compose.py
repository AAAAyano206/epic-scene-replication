#!/usr/bin/env python3
"""Track a restrained paint-transfer mark across the revealed G-Class door."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile

import cv2
import numpy as np

cv2.setNumThreads(1)
HERE = Path(__file__).resolve().parent
FPS = 24
CANONICAL_SIZE = (320, 140)


def interpolate_quad(frame: int, values: dict[str, list[list[int]]]) -> np.ndarray:
    keys = sorted(int(k) for k in values)
    if frame <= keys[0]:
        return np.asarray(values[str(keys[0])], np.float32)
    if frame >= keys[-1]:
        return np.asarray(values[str(keys[-1])], np.float32)
    high = next(key for key in keys if key >= frame)
    low = keys[keys.index(high) - 1]
    amount = (frame - low) / (high - low)
    return (
        np.asarray(values[str(low)], np.float32) * (1.0 - amount)
        + np.asarray(values[str(high)], np.float32) * amount
    )


def canonical_decal(seed: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    width, height = CANONICAL_SIZE
    transfer = np.zeros((height, width), np.uint8)
    crease_dark = np.zeros_like(transfer)
    crease_light = np.zeros_like(transfer)

    # Separate imperfect strokes read as paint transfer rather than a sticker.
    # Keep the damage short and centred on the front/rear door seam. The
    # canonical surface intentionally excludes both wheel arches and tail lamp.
    x = np.arange(122, 204, dtype=np.int32)
    center = 75 + 2.6 * np.sin(x / 21.0) + 1.2 * np.sin(x / 7.7)
    center += rng.normal(0.0, 0.55, len(x))
    points = np.c_[x, center.astype(np.int32)]
    cv2.polylines(transfer, [points], False, 190, 5, cv2.LINE_AA)
    cv2.polylines(transfer, [points + (0, 7)], False, 108, 2, cv2.LINE_AA)
    for start, length in ((132, 8), (155, 6), (181, 7)):
        transfer[:, start:start + length] = np.uint8(transfer[:, start:start + length] * 0.23)
    transfer = cv2.GaussianBlur(transfer, (3, 3), 0.62)

    crease = np.c_[x, (center + 10.0).astype(np.int32)]
    cv2.polylines(crease_dark, [crease], False, 122, 3, cv2.LINE_AA)
    cv2.polylines(crease_light, [crease - (0, 2)], False, 70, 1, cv2.LINE_AA)
    return transfer, crease_dark, crease_light


def yellow_occlusion(frame: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (16, 92, 82), (42, 255, 255))
    mask = cv2.dilate(mask, np.ones((7, 7), np.uint8), iterations=1)
    return mask


def tracked_layers(
    frame: np.ndarray,
    frame_number: int,
    config: dict,
    layers: tuple[np.ndarray, np.ndarray, np.ndarray],
) -> np.ndarray:
    reveal = int(config["reveal_frame"])
    if frame_number < reveal:
        return frame
    width, height = CANONICAL_SIZE
    source = np.float32([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]])
    target = interpolate_quad(frame_number, config["surface_quads"])
    matrix = cv2.getPerspectiveTransform(source, target)
    shape = (frame.shape[1], frame.shape[0])
    transfer, crease_dark, crease_light = (
        cv2.warpPerspective(layer, matrix, shape, flags=cv2.INTER_LINEAR,
                            borderMode=cv2.BORDER_CONSTANT)
        for layer in layers
    )
    visible = cv2.bitwise_not(yellow_occlusion(frame))
    fade = np.clip((frame_number - reveal + 1) / max(1, int(config["full_reveal_frame"]) - reveal), 0.0, 1.0)
    transfer = cv2.bitwise_and(transfer, visible).astype(np.float32) / 255.0 * fade
    crease_dark = cv2.bitwise_and(crease_dark, visible).astype(np.float32) / 255.0 * fade
    crease_light = cv2.bitwise_and(crease_light, visible).astype(np.float32) / 255.0 * fade

    # Mix reflected scene luminance into the yellow so wet moving highlights survive.
    base = frame.astype(np.float32)
    luma = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    yellow = np.empty_like(base)
    yellow[:, :, 0] = 20 + 48 * luma
    yellow[:, :, 1] = 104 + 58 * luma
    yellow[:, :, 2] = 151 + 62 * luma
    alpha = (transfer * 0.24)[:, :, None]
    result = base * (1.0 - alpha) + yellow * alpha
    result *= (1.0 - (crease_dark * 0.20)[:, :, None])
    result += (crease_light * 20.0)[:, :, None]
    return np.uint8(np.clip(result, 0, 255))


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def render(config_path: Path) -> None:
    config = json.loads(config_path.read_text())
    source = (config_path.parent / config["input"]).resolve()
    output = (config_path.parent / config["output"]).resolve()
    capture = cv2.VideoCapture(str(source), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    if not capture.isOpened():
        raise RuntimeError(f"cannot open {source.name}")
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = capture.get(cv2.CAP_PROP_FPS)
    if (width, height, frames, round(fps)) != (1344, 768, 158, FPS):
        raise ValueError(f"unexpected input format {(width, height, frames, fps)}")
    layers = canonical_decal(int(config["seed"]))
    ffmpeg = os.environ.get("FFMPEG", "ffmpeg")
    with tempfile.TemporaryDirectory(prefix="press-", dir=str(output.parent)) as temp_dir:
        silent = Path(temp_dir) / "silent.mp4"
        encoder = sp.Popen(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
             "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}",
             "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-threads", "1",
             "-preset", "fast", "-crf", "13", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(silent)],
            stdin=sp.PIPE,
        )
        for number in range(frames):
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError(f"decode ended at {number}")
            result = tracked_layers(frame, number, config, layers)
            assert encoder.stdin is not None
            encoder.stdin.write(result.tobytes())
        capture.release()
        assert encoder.stdin is not None
        encoder.stdin.close()
        if encoder.wait() != 0:
            raise RuntimeError("encode failed")
        partial = output.with_suffix(".tmp.mp4")
        partial.unlink(missing_ok=True)
        mux = sp.run(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
             "-i", str(silent), "-i", str(source), "-map", "0:v:0", "-map", "1:a:0?",
             "-c:v", "copy", "-c:a", "copy", "-map_metadata", "-1",
             "-movflags", "+faststart", str(partial)],
            check=False,
        )
        if mux.returncode:
            raise RuntimeError("mux failed")
        partial.replace(output)
    record = {
        "input": source.name,
        "input_sha256": file_hash(source),
        "output": output.name,
        "output_sha256": file_hash(output),
        "frames": frames,
        "fps": FPS,
        "size": [width, height],
        "reveal_frame": int(config["reveal_frame"]),
        "plastic_fragments_added": 0,
    }
    (HERE / "render.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path, nargs="?", default=HERE / "calibration.json")
    render(parser.parse_args().config.resolve())
