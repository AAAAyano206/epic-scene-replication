#!/usr/bin/env python3
"""Create a synchronized visual/data diagnostic for the four-second experiment."""

from __future__ import annotations

import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASELINE = ROOT / "research/2026-12-21-ratchet/rigid/locked.mp4"
COUPLED = HERE / "coupled.mp4"
FONT_PATH = Path("/System/Library/Fonts/STHeiti Medium.ttc")
FPS = 24
FRAMES = 96
WIDTH, HEIGHT = 1920, 1080


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_PATH), size)


def label(canvas: np.ndarray, xy: tuple[int, int], text: str, size: int, fill) -> None:
    image = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(image)
    draw.text(xy, text, font=font(size), fill=fill)
    canvas[:] = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)


def plot_series(
    canvas: np.ndarray,
    box: tuple[int, int, int, int],
    time: np.ndarray,
    series: list[tuple[str, np.ndarray, tuple[int, int, int]]],
    frame: int,
    unit: str,
) -> None:
    x0, y0, x1, y1 = box
    cv2.rectangle(canvas, (x0, y0), (x1, y1), (38, 42, 48), -1)
    cv2.rectangle(canvas, (x0, y0), (x1, y1), (92, 98, 106), 1)
    all_values = np.concatenate([item[1] for item in series])
    low, high = float(all_values.min()), float(all_values.max())
    margin = max((high - low) * 0.12, 1.0)
    low -= margin
    high += margin
    for _, values, colour in series:
        points = []
        for index in range(frame + 1):
            x = x0 + int((x1 - x0) * time[index] / 4.0)
            y = y1 - int((y1 - y0) * (values[index] - low) / (high - low))
            points.append((x, y))
        if len(points) > 1:
            cv2.polylines(canvas, [np.asarray(points)], False, colour, 2, cv2.LINE_AA)
    cursor = x0 + int((x1 - x0) * time[frame] / 4.0)
    cv2.line(canvas, (cursor, y0), (cursor, y1), (245, 245, 245), 1)
    for index, (name, values, colour) in enumerate(series):
        value = values[frame]
        cv2.circle(canvas, (x0 + 12, y0 + 22 + index * 23), 5, colour, -1)
        label(canvas, (x0 + 24, y0 + 7 + index * 23), f"{name} {value:+.1f}{unit}", 17, (235, 235, 235))


def main() -> None:
    correction = np.load(HERE / "correction.npz")
    sample = np.arange(0, 480, 5)
    time = correction["time_s"][sample]
    body = correction["body_x_m"][sample] * 1000.0
    travel = correction["roll_rad"][sample] * 410.0
    curb = correction["curb_x_m"][sample] * 1000.0
    force = correction["force_n"][sample, :2] / 1000.0
    old = cv2.VideoCapture(str(BASELINE))
    new = cv2.VideoCapture(str(COUPLED))
    temporary = HERE / ".diagnostic.mp4"
    writer = cv2.VideoWriter(
        str(temporary), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (WIDTH, HEIGHT)
    )
    if not writer.isOpened():
        raise RuntimeError("cannot open diagnostic video writer")
    events = ((0.648, "轮胎接触"), (0.717, "抬升"), (1.033, "侧翻"), (1.475, "车顶触地"), (1.692, "翻覆"))
    for frame in range(FRAMES):
        ok0, view0 = old.read()
        ok1, view1 = new.read()
        if not ok0 or not ok1:
            raise RuntimeError(f"input ended at frame {frame}")
        canvas = np.full((HEIGHT, WIDTH, 3), (24, 27, 31), np.uint8)
        view0 = cv2.resize(view0, (920, 427), interpolation=cv2.INTER_AREA)
        view1 = cv2.resize(view1, (920, 427), interpolation=cv2.INTER_AREA)
        canvas[74:501, 25:945] = view0
        canvas[74:501, 975:1895] = view1
        label(canvas, (25, 18), "固定路墩基线（单向）", 30, (215, 215, 215))
        label(canvas, (975, 18), "双向接触：车体、悬架与可移动路墩", 30, (255, 224, 96))
        label(canvas, (25, 512), "480 Hz 求解 / 120 Hz 主底片 / 图中 24 Hz 同步诊断", 20, (178, 184, 191))
        plot_series(canvas, (25, 560, 945, 760), time, [("车体横移", body, (91, 196, 255))], frame, "mm")
        plot_series(
            canvas,
            (975, 560, 1895, 760),
            time,
            [("前悬", travel[:, 0], (82, 217, 129)), ("后悬", travel[:, 1], (255, 174, 66))],
            frame,
            "mm",
        )
        plot_series(
            canvas,
            (25, 790, 945, 990),
            time,
            [("墩A", curb[:, 0], (120, 170, 255)), ("墩B", curb[:, 1], (110, 230, 150)), ("墩C", curb[:, 2], (255, 140, 100))],
            frame,
            "mm",
        )
        plot_series(
            canvas,
            (975, 790, 1895, 990),
            time,
            [("前轮接触力", force[:, 0], (82, 217, 129)), ("后轮接触力", force[:, 1], (255, 174, 66))],
            frame,
            "kN",
        )
        now = frame / FPS
        event = next((name for stamp, name in reversed(events) if now >= stamp), "接触前")
        label(canvas, (25, 1012), f"t={now:05.3f}s  当前阶段：{event}", 22, (242, 242, 242))
        label(canvas, (1410, 1012), "工程假设减阶试验，不是实车标定", 22, (255, 156, 112))
        writer.write(canvas)
    writer.release()
    old.release()
    new.release()
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(temporary),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(HERE / "diagnostic.mp4"),
        ],
        check=True,
    )
    temporary.unlink()


if __name__ == "__main__":
    main()
