"""Render the location/time card used at the replacement boundary."""
from pathlib import Path
import subprocess as sp
import sys

from PIL import Image, ImageDraw, ImageFont


def font(size: int) -> ImageFont.FreeTypeFont:
    value = sp.check_output(
        ["fc-match", "-f", "%{file}|%{index}", "PingFang SC:style=Medium"],
        text=True,
    ).strip()
    path, index = value.split("|")
    return ImageFont.truetype(path, size, index=int(index))


output = Path(sys.argv[1])
canvas = Image.new("RGBA", (1344, 588), (0, 0, 0, 0))
draw = ImageDraw.Draw(canvas)
draw.rounded_rectangle((30, 28, 420, 94), radius=6, fill=(17, 24, 32, 182))
draw.text((49, 42), "与此同时 · 东口检查站", font=font(32), fill=(245, 244, 239, 255))
canvas.save(output)
