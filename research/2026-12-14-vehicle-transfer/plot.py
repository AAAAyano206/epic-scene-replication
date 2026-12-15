"""Draw a reproducible comparison of half-second medians, using only measured data."""

import json
from pathlib import Path

folder = Path(__file__).resolve().parent
records = json.loads((folder / "logs/measures.json").read_text())
paths = {
    "city": ("城市道路", "#00756e"),
    "night": ("夜景大桥", "#4357b1"),
    "bend": ("弯道初次", "#bd4e15"),
    "bend-two": ("弯道第二次", "#98386c"),
    "bend-three": ("弯道第三次", "#6c621e"),
}
parts = [
    """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 540" width="1180" height="540" role="img" aria-labelledby="title desc">
<title id="title">黑车相对于红车的位置变化</title>
<desc id="desc">左车检测框下沿减去中央车检测框下沿的像素差，每半秒取中位数。过零只提示可能追平，仍须审片。</desc>
<rect width="1180" height="540" fill="#fbfbfa"/>
<g font-family="PingFang SC, Microsoft YaHei, sans-serif" fill="#182928">
<text x="46" y="49" font-size="27" font-weight="600">黑车何时追平红车？</text>
<text x="46" y="85" font-size="17" fill="#4a5958">每半秒取一次中位数。纵轴为黑车检测框下沿减去红车检测框下沿，单位为像素。</text>"""
]


def add(x):
    parts.append(x)


def label(x, y, t, fill="#526361", size=15, anchor="start", weight=400):
    add(
        f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{t}</text>'
    )


def line(a, b, c, d, col="#d8dedb", width=1):
    add(
        f'<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" stroke="{col}" stroke-width="{width}"/>'
    )


def at(x):
    return 96 + x * 136


def height(y):
    return round(182 - 1.5 * y, 2)


for y in (40, 0, -40, -80, -120, -160):
    line(
        at(0),
        height(y),
        at(6),
        height(y),
        "#798985" if y == 0 else "#d8dedb",
        1.6 if y == 0 else 1,
    )
    label(at(0) - 14, height(y) + 5, f"{y:+}" if y else "0", anchor="end")
for x in range(7):
    line(at(x), 444, at(x), 449, "#7a8885")
    label(at(x), 471, f"{x} s", anchor="middle")
label(955, 125, "末半秒差值", weight=600)
for index, (key, (title, color)) in enumerate(paths.items()):
    if key not in records:
        continue
    values = records[key]["median_left_minus_center_bottom_px_by_half_second"]
    pts = [
        (at(i * 0.5 + 0.25), height(v)) for i, v in enumerate(values) if v is not None
    ]
    if not pts:
        continue
    if len(pts) == 12:
        xy = " ".join(f"{x},{y}" for x, y in pts)
        add(
            f'<polyline fill="none" points="{xy}" stroke="{color}" stroke-width="3" stroke-linejoin="round"/>'
        )
    for x, y in pts:
        add(
            f'<circle cx="{x}" cy="{y}" r="4" fill="{color}" stroke="#fbfbfa" stroke-width="1.3"/>'
        )
    ly = 163 + index * 43
    line(954, ly - 6, 973, ly - 6, color, 3)
    label(982, ly, title, color, 15, weight=500)
    if values[-1] is not None:
        label(1135, ly, f"{values[-1]:+.1f}", color, 16, anchor="end", weight=600)
label(
    46,
    511,
    "差值转正表示黑车在画面中的下沿更低。弯道、俯仰和车身朝向都会影响读数，过零不能单独证明超车。",
    size=16,
)
parts.append("</g></svg>")
(folder / "shots/positions.svg").write_text("\n".join(parts) + "\n")
