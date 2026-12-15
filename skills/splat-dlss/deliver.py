"""Local mux, decode checks and crops. All visual tests use rendered output pixels."""

import hashlib, json, subprocess
from pathlib import Path
import cv2
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / ".runtime/dlss"
B = ROOT / "research/2026-12-14-splat-dlss"
L, S, O = B / "logs", B / "shots", B / "outputs"
SRC = B.parent / "2026-12-14-vehicle-splats/outputs"
NAME = {
    "matched_dlss": "dlss-quality",
    "native": "native",
    "dlaa": "dlaa",
    "matched_lanczos": "lanczos",
    "comparison": "comparison",
}


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def mux():
    O.mkdir(parents=True, exist_ok=True)
    checks = {}
    expected = {
        Path(line.split()[1]).stem: line.split()[0]
        for line in (L / "downloads.sha256").read_text().splitlines()
    }
    for name, title in NAME.items():
        p = D / f"raw/{name}.mp4"
        assert digest(p) == expected[name]
        dest = O / f"{title}.mp4"
        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(p),
            "-i",
            str(SRC / "breakwater.wav"),
            "-i",
            str(SRC / "arcade.wav"),
            "-filter_complex",
            "[1:a][2:a]concat=n=2:v=0:a=1[a]",
            "-map",
            "0:v",
            "-map",
            "[a]",
            "-map_metadata",
            "0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            str(dest),
        ]
        subprocess.run(cmd, check=True)
        probe = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_format",
                    "-show_streams",
                    "-of",
                    "json",
                    str(dest),
                ]
            )
        )
        video, audio = probe["streams"]
        assert (
            video["width"],
            video["height"],
            video["avg_frame_rate"],
            video["nb_frames"],
        ) == (1920, 960, "24/1", "360")
        assert (audio["sample_rate"], audio["channels"]) == ("48000", 2)
        assert float(audio["duration"]) == float(video["duration"]) == 15
        assert "Neel Gajera" in probe["format"]["tags"]["comment"]
        subprocess.run(
            ["ffmpeg", "-v", "error", "-xerror", "-i", str(dest), "-f", "null", "-"],
            check=True,
        )
        cap = cv2.VideoCapture(str(dest))
        frames = set()
        prev = None
        diffs = []
        for i in range(360):
            ok, frame = cap.read()
            assert ok
            small = cv2.resize(frame, (240, 120), interpolation=cv2.INTER_AREA)
            frames.add(hashlib.sha256(small.tobytes()).hexdigest())
            if prev is not None:
                diffs.append(float(cv2.absdiff(small, prev).mean()))
            prev = small
            if name in ("comparison", "matched_dlss") and i in (
                35,
                84,
                116,
                190,
                230,
                282,
                346,
            ):
                cv2.imwrite(str(O / f"{title}-{i:03d}.png"), frame)
        assert not cap.read()[0] and len(frames) == 360
        cap.release()
        checks[title] = dict(
            probe=probe,
            sha256=digest(dest),
            unique_thumbnails=len(frames),
            adjacent_min=min(diffs),
            size=dest.stat().st_size,
        )
        print(title, len(frames), checks[title]["sha256"], flush=True)
    (L / "delivery.json").write_text(json.dumps(checks, indent=2) + "\n")


def font(size):
    return ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", size)


def contact():
    sheet = Image.new("RGB", (1504, 1215), "#121719")
    d = ImageDraw.Draw(sheet)
    d.text((22, 13), "同一机位  /  100% 局部裁切", font=font(24), fill="#e9f5fa")
    for col, (i, title) in enumerate(
        [(35, "海港  ·  第 35 帧"), (190, "高架下  ·  第 190 帧")]
    ):
        x = 256 + col * 617
        d.text((x, 14), title, font=font(22), fill="#a4d4d7")
        for j, (n, title, tag) in enumerate(
            [
                ("original_dlss", "初版 DLSS", "原滤波"),
                ("matched_dlss", "修订 DLSS", "质量模式"),
                ("matched_lanczos", "Lanczos", "同滤波对照"),
                ("ssaa", "高分辨率参考", "3840 × 1920 缩小"),
            ]
        ):
            y = 56 + 289 * j
            d.text((20, y + 100), title, font=font(24), fill="#d9ebef")
            d.text((20, y + 141), tag, font=font(18), fill="#92b6c0")
            sheet.paste(Image.open(D / f"crops/{i:03d}-{n}.png"), (x, y))
    sheet.save(S / "detail.png")
    sheet = Image.new("RGB", (1504, 1080), "#121719")
    d = ImageDraw.Draw(sheet)
    for j, (i, name) in enumerate(
        [
            (35, "银车切入"),
            (116, "海港碰撞"),
            (190, "夜景追尾"),
            (230, "皮卡侧撞"),
            (282, "黑车翻滚"),
            (346, "触地滑行"),
        ]
    ):
        x, y = 10 + (j % 2) * 747, 10 + (j // 2) * 357
        pic = Image.open(O / f"dlss-quality-{i:03d}.png")
        pic = pic.resize((730, 365), Image.Resampling.LANCZOS)
        sheet.paste(pic.crop((0, 26, 730, 339)), (x, y))
        d.text(
            (x + 3, y + 318),
            f"{i // 24:02d} 秒 {i % 24:02d} 帧     {name}",
            font=font(20),
            fill="#ced9dd",
        )
    sheet.save(S / "film.jpg", quality=95)
    for i in (35, 190):
        pic = Image.open(O / f"comparison-{i:03d}.png")
        pic.save(S / f"comparison-{i:03d}.jpg", quality=95, subsampling=0)
    guide = Image.new("RGB", (1440, 554), "#13191e")
    d = ImageDraw.Draw(guide)
    for c, (ext, name) in enumerate(
        [("jitter", "颜色输入"), ("z", "深度示意"), ("velocity", "运动向量示意")]
    ):
        d.text((8 + 480 * c, 6), name, fill="#c4dddf", font=font(20))
        for j, i in enumerate((35, 190)):
            pic = Image.open(D / f"samples/{i:03d}.{ext}.png")
            guide.paste(
                pic.resize((474, 237), Image.Resampling.LANCZOS),
                (4 + 480 * c, 48 + j * 247),
            )
    guide.save(S / "inputs.jpg", quality=94)


if __name__ == "__main__":
    mux()
    contact()
