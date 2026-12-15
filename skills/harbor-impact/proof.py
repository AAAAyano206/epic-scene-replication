"""Side-by-side review from the decoded deliverable and the local discarded takes."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import cv2
from sequence import OUT, BASE, COUNT
from sheet import build

CONNECT = [
    144,
    147,
    150,
    153,
    156,
    157,
    160,
    163,
    166,
    169,
    172,
    175,
    179,
    180,
    182,
    184,
    185,
    186,
    187,
    189,
    192,
    196,
    200,
    206,
]

cv2.setNumThreads(1)


def font(size):
    for path in [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def frames():
    selected = {64, 93, 147, 270, 186, 187, 189, 262}
    picked = {}
    review = OUT / "review"
    review.mkdir(exist_ok=True)
    movie = cv2.VideoCapture(str(OUT / "breakaway.mp4"))
    for i in range(COUNT):
        ok, raw = movie.read()
        assert ok
        if i in CONNECT:
            assert cv2.imwrite(str(review / f"{i:04d}.png"), raw)
        if i in selected:
            picked[i] = Image.fromarray(cv2.cvtColor(raw, cv2.COLOR_BGR2RGB))
    movie.release()
    build(review, BASE / "shots/continuity.jpg", CONNECT, cols=3, width=446)
    return picked


def compare(final, left_location, labels, rows, file):
    if not (OUT / left_location).exists():
        return
    w, h = 640, 288
    board = Image.new("RGB", (w * 2 + 4, 46 + (h + 4) * len(rows)), (15, 19, 24))
    draw = ImageDraw.Draw(board)
    for x, label, color in [(12, labels[0], "#B4C0C8"), (w + 16, labels[1], "#FFD2A1")]:
        draw.text((x, 9), label, font=font(20), fill=color)
    for j, i in enumerate(rows):
        y = 46 + j * (h + 4)
        with Image.open(OUT / left_location / f"{i:04d}.png") as raw:
            left = raw.convert("RGB")
        for x, pic in [(0, left), (w + 4, final[i])]:
            board.paste(pic.resize((w, h), Image.Resampling.LANCZOS), (x, y))
            draw.rectangle((x, y, x + 78, y + 23), fill=(18, 24, 30))
            draw.text(
                (x + 8, y + 1), f"{i / 24:05.2f} s", font=font(14), fill="#F1F3F5"
            )
    board.save(BASE / "shots" / file, quality=94, subsampling=0)


if __name__ == "__main__":
    final = frames()
    compare(
        final,
        "layouts2",
        ("初版取景 · 简化车辆", "成片 · 更换车辆与底盘细节"),
        [64, 93, 147, 270],
        "models.jpg",
    )
    compare(
        final,
        "take",
        ("首次渲染 · 黄车车头提前压缩", "成片 · 按车壳位置修正接触"),
        [186, 187, 189],
        "pickup.jpg",
    )
