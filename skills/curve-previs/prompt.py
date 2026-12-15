"""Resolve the director's single fleet variable and the reference-video media tag."""

import argparse
from pathlib import Path

from layout import metadata

p = argparse.ArgumentParser()
p.add_argument("folder", type=Path)
p.add_argument("name")
p.add_argument("--count", type=int, choices=[3, 5, 10, 20], default=3)
p.add_argument("--video", action="store_true")
p.add_argument("--high", action="store_true")
a = p.parse_args()
s = Path(__file__).with_name("cinematic.txt").read_text()
fleet = f"全片恰好 {a.count} 辆汽车，没有其他车辆。"
if a.count > 3:
    rows = []
    for i in range(3, a.count, 3):
        choices = sorted(
            (metadata(j) for j in range(i, min(i + 3, a.count))),
            key=lambda m: -m["lane"],
        )
        rows.append(
            "、".join(
                {1: "左", 0: "中", -1: "右"}[m["lane"]] + m["label"] for m in choices
            )
        )
    fleet += (
        "前三辆领跑，后排从近到远的车道与车色依次为"
        + "，".join(rows)
        + "。全程看清每一排，后车绝不消失或复制。"
    )
if a.high:
    s = s.replace("从前方向后稍俯拍", "从前方高空向后俯拍整个车队")
if a.video:
    s = "<Video 1> " + s
f = a.folder / "prompts" / f"{a.name}.txt"
body = s.replace("{{fleet}}", fleet)
if f.exists() and body != f.read_text():
    p.error("Do not overwrite another prompt")
f.write_text(body)
