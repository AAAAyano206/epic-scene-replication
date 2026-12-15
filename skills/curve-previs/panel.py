"""Export two frame-synchronous, labelled four-way comparison videos, at 24 fps."""

import argparse
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

repo = Path(__file__).resolve().parents[2]
r = repo / "research"
base = r / "2026-12-14-vehicle-transfer"
sd = r / "2026-12-14-curve-previs"
f = r / "2026-12-14-curve-anchors"
v = r / "2026-12-14-curve-reference"
scale = r / "2026-12-14-curve-scale"


def export(size):
    if size:
        root = scale
        shots = [scale / f"outputs/cars-{n}-6s.mp4" for n in (3, 5, 10, 20)]
        captions = [
            "3 辆    /    高机位对照",
            "5 辆    /    增加两辆后车",
            "10 辆    /    多排跟随",
            "20 辆    /    密集车队",
        ]
        labels = ["03", "05", "10", "20"]
        name = "scale-panel"
    else:
        root = v
        shots = [
            base / "outputs/bend-two.mp4",
            sd / "outputs/chase.mp4",
            f / "outputs/anchors-6s.mp4",
            v / "outputs/motion.mp4",
        ]
        captions = [
            "纯文字    /    H3  8 步",
            "三维预演    /    轨迹基准",
            "首尾两帧    /    H3  4 步",
            "整段参考    /    H3  4 步",
        ]
        labels = ["R02", "R03", "R04", "R05"]
        name = "method-panel"
    dest = root / "outputs" / f"{name}.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        mask = Path(tmp) / "title.png"
        w, h = 896, 512
        title = 60
        bg = Image.new("RGB", (2 * w + 8, 2 * (h + title) + 8), "#11171E")
        pen = ImageDraw.Draw(bg)
        path = "/System/Library/Fonts/"
        font = ImageFont.truetype(path + "Hiragino Sans GB.ttc", 24)
        strong = ImageFont.truetype(path + "Helvetica.ttc", 23)
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-y", "-i", str(mask)]
        filters = []
        for i, movie in enumerate(shots):
            x = (i % 2) * (w + 8)
            y = (i // 2) * (h + title + 8)
            pen.rounded_rectangle(
                (x + 17, y + 12, x + 90, y + 47), radius=7, fill="#aaf0da"
            )
            pen.text(
                (x + 53, y + 30), labels[i], font=strong, fill="#122522", anchor="mm"
            )
            pen.text(
                (x + 110, y + 30), captions[i], font=font, fill="#f0f4f5", anchor="lm"
            )
            cmd += ["-i", str(movie)]
            filters.append(f"[{i + 1}:v]scale={w}:{h},setsar=1[v{i}]")
        bg.save(mask)
        filters.append(
            "[0:v]loop=loop=143:size=1:start=0,setpts=N/(24*TB),fps=24,tpad=stop_mode=clone:stop_duration=0.1[panel0]"
        )
        for i in range(4):
            x = (i % 2) * (w + 8)
            y = (i // 2) * (h + title + 8) + title
            filters.append(f"[panel{i}][v{i}]overlay={x}:{y}:shortest=1[panel{i + 1}]")
        # Use a still title plate at the same cadence as the original streams.
        cmd[cmd.index("-i") : cmd.index("-i")] = ["-framerate", "24"]
        cmd += [
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[panel4]",
            "-map",
            "4:a",
            "-t",
            "6",
            "-r",
            "24",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-threads",
            "4",
            "-crf",
            "16",
            "-preset",
            "veryfast",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            str(dest),
        ]
        subprocess.run(cmd, check=True)
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-xerror",
                "-y",
                "-i",
                str(dest),
                "-vf",
                "select=eq(n\\,72)",
                "-frames:v",
                "1",
                "-q:v",
                "2",
                str(root / "shots" / f"{name}.jpg"),
            ],
            check=True,
        )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", action="store_true")
    export(ap.parse_args().scale)
