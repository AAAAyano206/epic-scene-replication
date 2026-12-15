"""A synchronized, silent engineering view, separate from both narrative edits."""

from pathlib import Path
import subprocess as sp
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

cv2.setNumThreads(1)
here = Path(__file__).resolve().parent
out = here / "outputs"
src = np.load(here / "physics/impact-96.npz")
high = np.load(here / "physics/impact-high.npz")


def open_clip(p):
    cap = cv2.VideoCapture(str(out / p), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    assert cap.isOpened()
    return cap


main = open_clip("structure-final.mp4")
tire = open_clip("tire.mp4")
for _ in range(24):
    assert main.grab()


def frame(c, w, h):
    ok, im = c.read()
    assert ok
    return Image.fromarray(cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)[:, :, ::-1])


def font(s, b=False):
    path = "/System/Library/Fonts/" + ("STHeiti Medium.ttc" if b else "Hiragino Sans GB.ttc")
    if not Path(path).is_file():
        path = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    return ImageFont.truetype(path, s)


def mono(s):
    f = Path("/System/Library/Fonts/SFNSMono.ttf")
    return ImageFont.truetype(
        str(f if f.is_file() else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"), s
    )


white = "#eef0ef"
amber = "#f9b658"
blue = "#6fdade"
muted = "#a5b1b8"
light = "#37434a"
board = Image.new("RGB", (1920, 1080), "#10161b")
d = ImageDraw.Draw(board)
title = font(39, True)
body = font(23)
value = mono(36)
label = mono(20)
timecode = mono(32)
d.rectangle((46, 38, 52, 83), fill=amber)
d.text((76, 35), "破浪    /    偏置追撞", font=title, fill=white)
d.text((476, 49), "结构解算与前轮接地    ·    工程假设，未经实车标定", font=body, fill=muted)
d.text((1870, 44), "96 Hz    /    0.25x", anchor="ra", font=timecode, fill=white)
d.line((46, 110, 1873, 110), fill=light, width=2)
d.text((46, 128), "侧跟机位", font=body, fill=muted)
d.text((1248, 128), "黑车左前轮", font=body, fill=muted)
for i, title_text in enumerate(["接触力", "累计塑性压溃", "失效连梁", "轮心离地高度"]):
    x = 1248 + 319 * (i % 2)
    y = 558 + 129 * (i // 2)
    d.line((x, y, x + 298, y), fill=light, width=2)
    d.text((x, y + 16), title_text, font=body, fill=muted)


def coords(t):
    return round(46 + 1827 * (t + 0.75) / 1.5)


d.text((46, 871), "力与永久变形", font=body, fill=white)
d.text((269, 871), "接触力  /  0–300 kN", font=body, fill=amber)
d.text((564, 871), "五条承载路径累计  /  0–250 mm", font=body, fill=blue)
d.text((1869, 871), "横轴为相对首次接触时间", font=body, fill=muted, anchor="ra")
for ti in (-0.75, -0.5, -0.25, 0, 0.25, 0.5, 0.75):
    x = coords(ti)
    d.line((x, 921, x, 1012), fill=light, width=1)
    d.text((x, 1026), f"{ti:+.2f}", font=label, fill=muted, anchor="ma")
for v, c in [
    (high["contact_force"] / 300000, amber),
    (high["structure_plastic_crush"].sum(axis=1) / 0.25, blue),
]:
    pts = [
        (coords(t), 1012 - round(89 * float(q))) for t, q in zip(high["time"], v) if -0.75 <= t <= 0.75
    ]
    d.line(pts, fill=c, width=3)
p = sp.Popen(
    [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-s",
        "1920x1080",
        "-pixel_format",
        "rgb24",
        "-framerate",
        "24",
        "-i",
        "pipe:0",
        "-filter_threads",
        "2",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-threads",
        "3",
        "-preset",
        "fast",
        "-crf",
        "16",
        "-movflags",
        "+faststart",
        out / "telemetry.mp4",
    ],
    stdin=sp.PIPE,
)
try:
    for j in range(144):
        idx = j + 24
        t = float(src["time"][idx])
        canvas = board.copy()
        d = ImageDraw.Draw(canvas)
        canvas.paste(frame(main, 1176, 672), (46, 174))
        canvas.paste(frame(tire, 623, 356), (1248, 174))
        d.text((1220, 125), f"t = {t:+.3f} s", font=timecode, fill=white, anchor="ra")
        readings = [
            (f"{src['contact_force'][idx] / 1000:.1f} kN", amber),
            (f"{src['structure_plastic_crush'][idx].sum() * 1000:.1f} mm", blue),
            (f"{src['member_broken'][idx].sum():02d} / 34", white),
            (f"{src['wheel_center'][idx, 0, 0, 2] * 1000:.1f} mm", white),
        ]
        for i, (val, color) in enumerate(readings):
            d.text((1248 + 319 * (i % 2), 615 + 129 * (i // 2)), val, font=value, fill=color)
        x = coords(t)
        d.line((x, 912, x, 1018), fill=white, width=3)
        if idx == 99:
            canvas.save(here / "shots/telemetry.jpg", quality=92)
        p.stdin.write(canvas.tobytes())
finally:
    main.release()
    tire.release()
    p.stdin.close()
    rc = p.wait()
assert rc == 0
