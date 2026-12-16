#!/usr/bin/env python3
"""Build the locked V8 ADR schedule with restrained film-performance direction."""

from __future__ import annotations

import csv
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-impact/sound/captions.tsv"
DESTINATION = HERE / "session.tsv"

CAST = {
    "父": (
        "Ryan",
        "四十五岁中国父亲，标准普通话，低沉成熟男声，口语自然。无地域口音，不用播音腔，不笑演，不夸张变调。",
    ),
    "拍卖师": (
        "Aiden",
        "成熟男拍卖师，声音有穿透力但不舞台化。清楚、利落、克制，不拖长尾音。",
    ),
    "红": (
        "Serena",
        "二十八岁女车手，稳定的中低音，自然近讲。情绪压在气息里，不撒娇，不俏皮，不喊演。",
    ),
    "蓝": (
        "Dylan",
        "二十多岁男车手，中性偏低男声，口语直接。紧张时加快呼吸，不用喜剧口吻，不耍帅。",
    ),
    "黄": (
        "Vivian",
        "二十多岁女车手，清晰而结实的女声。反应敏捷但不兴奋表演，不尖叫，不笑场。",
    ),
    "灰": (
        "Uncle_Fu",
        "五十岁车队主管，低沉男声，冷静、控制欲强。危险时仍压低音量，不咆哮，不反派腔。",
    ),
    "记者": (
        "Sohee",
        "三十多岁女记者，标准普通话，沉稳女中音。像现场职业记者，不朗诵，不煽情。",
    ),
}

TEXT_REVISIONS = {
    "嗯？不对啊。": "不对啊。",
    "空箱子，看我遛他们！": "箱子是空的。我引开他们。",
}


def scene_direction(start: float, role: str, text: str) -> str:
    if role == "父":
        if "停不下来" in text:
            return "事故录音。第一拍还在判断，随后恐惧迅速压上来。急促而真实，尾字收住，不破音。"
        if "刹车有点软" in text:
            return "维修席录音。认真确认问题，明显不安，像在跟熟悉的技师说话。"
        return "私人旧录音。放松、贴近、很轻，留一点自然气口，像只对女儿说。"
    if role == "拍卖师":
        return "在大厅扩声中报拍，语速稳定。落槌短而确定，不兴奋喊叫。"
    if role == "记者":
        if start < 250:
            return "电话近讲，时间紧。每个信息点清楚，语速快但不连珠炮，句间短停顿。"
        if start < 278:
            return "码头迎风近讲，略抬音量，仍保持职业和冷静。"
        return "现场直播。郑重、平实，让事实本身有重量，句尾落稳。"
    if role == "灰":
        if 140 <= start < 156 or start >= 278:
            return "维修席秘密录音。刻意压低声音，冷漠短促，像怕被旁人听见。"
        return "车内通信。命令短而硬，压住怒气，避免吼叫和夸张反派感。"
    if 55 <= start < 250:
        if any(marker in text for marker in ("小心", "快", "没路", "挤出去", "往左", "回话")):
            return "高速驾驶中的车内通信。危险迫近，气息紧，语速快，音高只小幅上扬，不尖叫。"
        return "高速驾驶中的车内通信。专注看路，短句，轻喘，声音贴近麦克风，不兴奋表演。"
    if start >= 250:
        return "刚下车后近距离说话。呼吸尚未完全平复，情绪克制，给对方留回应的停顿。"
    return "近距离自然对白。轻声、口语化、留真实停顿，不刻意做情绪。"


def main() -> None:
    rows = list(csv.DictReader(SOURCE.open(encoding="utf-8"), delimiter="\t"))
    seen: dict[tuple[str, str], str] = {}
    output = []
    for number, row in enumerate(rows, 1):
        role = row["role"]
        speaker, profile = CAST[role]
        text = TEXT_REVISIONS.get(row["text"], row["text"])
        key = (role, text)
        reuse = seen.get(key, "")
        identifier = f"v{number:02d}"
        if not reuse:
            seen[key] = identifier
        output.append(
            {
                "id": identifier,
                "speaker": speaker,
                "spoken": text,
                "direction": profile + scene_direction(float(row["start"]), role, text),
                "start": row["start"],
                "end": row["end"],
                "role": role,
                "reuse": reuse,
            }
        )
    with DESTINATION.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["id", "speaker", "spoken", "direction", "start", "end", "role", "reuse"],
            delimiter="\t",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(output)
    print(f"wrote {len(output)} cues with {sum(bool(row['reuse']) for row in output)} archival reuses")


if __name__ == "__main__":
    main()
