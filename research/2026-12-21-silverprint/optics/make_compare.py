#!/usr/bin/env python3
"""Build a full-speed comparison without interpolation or respeeding."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont


WIDTH, HEIGHT = 1344, 624


def frames(path: Path):
    capture = cv.VideoCapture(str(path))
    assert capture.isOpened() and round(capture.get(cv.CAP_PROP_FPS)) == 24
    for index in range(96):
        ok, image = capture.read()
        assert ok, (path, index)
        yield image
    assert not capture.read()[0]
    capture.release()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--exposure", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)

    font = ImageFont.truetype("/System/Library/Fonts/STHeiti Medium.ttc", 28)
    process = subprocess.Popen(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
            "-pix_fmt", "bgr24", "-s", "1920x1008", "-r", "24", "-i", "-",
            "-an", "-c:v", "libx264", "-threads", "3", "-crf", "15",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(args.output),
        ],
        stdin=subprocess.PIPE,
    )
    assert process.stdin is not None
    sources = [frames(args.base), frames(args.exposure)]
    labels = ["原生成画面    无新增曝光积分", "120 Hz 轨迹曝光    144°快门"]
    for index in range(96):
        canvas = Image.new("RGB", (1920, 1008), "#0e151d")
        draw = ImageDraw.Draw(canvas)
        for row, (source, label) in enumerate(zip(sources, labels)):
            image = next(source)
            tile = cv.resize(image, (950, 441), interpolation=cv.INTER_AREA)
            y = row * 504
            canvas.paste(Image.fromarray(tile[:, :, ::-1]), (8, y + 57))
            canvas.paste(Image.fromarray(tile[:, :, ::-1]), (962, y + 57))
            # Right side is a stable action crop at exactly the same time.
            crop = image[115:615, 250:1130]
            crop = cv.resize(crop, (950, 441), interpolation=cv.INTER_AREA)
            canvas.paste(Image.fromarray(crop[:, :, ::-1]), (962, y + 57))
            draw.text((22, y + 14), label, font=font, fill="#edf4f8")
            draw.text((1657, y + 14), f"F{index:02d}   {index / 24:05.2f} s", font=font, fill="#9db8c8")
        process.stdin.write(cv.cvtColor(np.asarray(canvas), cv.COLOR_RGB2BGR).tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("ffmpeg failed")


if __name__ == "__main__":
    cv.setNumThreads(1)
    main()
