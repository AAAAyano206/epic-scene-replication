"""Time-locked review reel, no retiming or optical-flow interpolation."""

import argparse
import os
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

DIR = Path(__file__).resolve().parent / "outputs"
FONT = os.getenv("CJK_FONT", "/System/Library/Fonts/STHeiti Medium.ttc")
SUB = ImageFont.truetype(FONT, 19)
TEXT = ImageFont.truetype(FONT, 22)
W = 1216
H = 532
BG = (15, 21, 29)
INK = (239, 244, 248)
DIM = (168, 182, 195)
ACC = (102, 226, 207)
HIT = (255, 186, 94)


def band(i, label, upper):
    bg = Image.new("RGB", (W, 48), BG)
    d = ImageDraw.Draw(bg)
    d.rectangle((16, 13, 19, 35), fill=ACC if upper else HIT)
    d.text((31, 12), label, font=TEXT, fill=INK)
    if upper:
        d.text(
            (W - 20, 12),
            f"{51 + i / 24:06.3f} s     /     {i + 1:02d}  ·  96",
            font=SUB,
            fill=DIM,
            anchor="rt",
        )
    else:
        d.text((W - 20, 12), "原速   24 帧 / 秒", font=SUB, fill=DIM, anchor="rt")
    return np.asarray(bg)


def ruler(i):
    bg = Image.new("RGB", (W, 58), BG)
    d = ImageDraw.Draw(bg)

    def pos(t):
        return round(20 + (W - 40) * t / 4)

    d.line((20, 16, W - 20, 16), fill=(74, 85, 95), width=3)
    d.line((20, 16, pos(i / 24), 16), fill=ACC, width=3)
    for j, t in enumerate((1.1667, 2.0583)):
        x = pos(t)
        d.line((x, 7, x, 24), fill=HIT, width=3)
        d.text(
            (x, 29),
            ("首撞  52.167 s", "次撞  53.058 s")[j],
            font=SUB,
            fill=HIT if t <= i / 24 + 0.001 else DIM,
            anchor="mt",
        )
    d.text((20, 29), "51 s", fill=DIM, font=SUB, anchor="lt")
    d.text((W - 20, 29), "55 s", fill=DIM, font=SUB, anchor="rt")
    return np.asarray(bg)


def reel(src, label, out, third=None):
    sources = [DIR / "base.mp4", src]
    if third is not None:
        sources.append(third[0])
    streams = [cv2.VideoCapture(str(p)) for p in sources]
    assert all(
        x.get(cv2.CAP_PROP_FPS) == 24 and x.get(cv2.CAP_PROP_FRAME_COUNT) == 96
        for x in streams
    )
    size = f"{W}x{(H + 48) * len(sources) + 58}"
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-nostdin",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        size,
        "-r",
        "24",
        "-i",
        "-",
        "-i",
        str(DIR / "base.mp4"),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-map_metadata",
        "1",
        "-metadata",
        "title=Switchyard | 51-55 s | " + label,
        "-vf",
        "scale=out_color_matrix=bt709,format=yuv420p",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-color_primaries",
        "bt709",
        "-c:v",
        "libx264",
        "-threads",
        "3",
        "-crf",
        "15",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        str(out),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as ff:
        for i in range(96):
            frames = []
            for stream in streams:
                ok, pix = stream.read()
                assert ok and pix.shape == (588, 1344, 3)
                frames.append(
                    cv2.resize(pix, (W, H), interpolation=cv2.INTER_AREA)[:, :, ::-1]
                )
            pixels = np.vstack(
                [
                    band(i, "双索 · 十字封锁     /     原版主机位", True),
                    frames[0],
                    band(i, label, False),
                    frames[1],
                    *(
                        [band(i, third[1], False), frames[2]]
                        if third is not None
                        else []
                    ),
                    ruler(i),
                ]
            )
            ff.stdin.write(pixels.tobytes())
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError("FFmpeg failed")
    for s in streams:
        s.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DIR / "low.mp4")
    parser.add_argument(
        "--label", default="原版低机位     /     同步基线，未使用 Atlas"
    )
    parser.add_argument("--out", type=Path, default=DIR / "sync.mp4")
    parser.add_argument("--three", action="store_true")
    args = parser.parse_args()
    if args.three:
        reel(
            DIR / "splat.mp4",
            "B     /     Atlas 三维高斯重拍",
            DIR / "three.mp4",
            (DIR / "path.mp4", "C     /     Atlas 连续视角"),
        )
        raise SystemExit
    reel(args.source, args.label, args.out)
