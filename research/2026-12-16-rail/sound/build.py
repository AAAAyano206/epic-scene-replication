#!/usr/bin/env python3
"""Build the deterministic V7 five-minute soundtrack from the retained V6 stems.

No voice is synthesized in this pass.  Dialogue repairs are edits of the
locally retained, previously mixed performances; the score and most of the
production stem remain unchanged.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ.update(
    OPENBLAS_NUM_THREADS="1",
    OMP_NUM_THREADS="1",
    VECLIB_MAXIMUM_THREADS="1",
)

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = ROOT / "research/2026-12-15-recast"
RUNTIME = ROOT / ".runtime/recast"
OUTPUTS = HERE / "outputs"
WORK = HERE / ".work"
LOGS = HERE / "logs"
RATE = 48_000
SECONDS = 300.0

sys.path.insert(0, str(ROOT / "research/2026-12-15-blackbox/sound"))
import render as fx  # noqa: E402


FFMPEG = [
    "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
    "-threads", "2", "-filter_threads", "1", "-filter_complex_threads", "1",
]

SOURCES = {
    "score": ROOT / ".runtime/redline-music/v2/redline-v2-score.wav",
    "production": RUNTIME / "production.wav",
    "dialogue": BASE / "outputs/dialogue.wav",
    "room": RUNTIME / "room.wav",
    "captions": BASE / "captions.tsv",
}

EXPECTED_SHA256 = {
    "score": "0568f0aedfdb580a23bd44f6f890fb22f1b30301d6a2f075066dd29724e67fca",
    "production": "0c494dc20108889255f41a2e198d85baade75236f5ead9e925e1000c8ae9b6c5",
    "dialogue": "3b147f3150ea2d5fdf8132a1ee1b252b73a24f0330e3712f505a884294f9eef9",
    "room": "18e03c96c20684fd551154d13d23d7cec9e6887af423680eee9bc3753ee0bbd9",
}

# Every inserted dialogue excerpt is cut from the already approved V5/V6
# performance stem.  Source times are retained here so the operation is
# auditable and can be repeated without a speech model.
DIALOGUE_EDITS = [
    {
        "id": "red-safe",
        "source_start": 175.52,
        "source_end": 176.42,
        "target_start": 174.62,
        "role": "红",
        "text": "我没事。",
    },
    {
        "id": "yellow-relief",
        "source_start": 217.72,
        "source_end": 219.10,
        "target_start": 216.28,
        "role": "黄",
        "text": "吓死我了。",
    },
    {
        "id": "missed-exit-after-picture",
        "source_start": 243.40,
        "source_end": 246.40,
        "target_start": 245.22,
        "role": "灰",
        "text": "该死！错过出口了！",
    },
    {
        "id": "supervisor-track-two",
        "source_start": 151.75,
        "source_end": 155.20,
        "target_start": 284.30,
        "role": "灰",
        "text": "这段删了。报告就写，车手失误。",
    },
    {
        "id": "reporter-resume",
        "source_start": 286.90,
        "source_end": 290.08,
        "target_start": 288.00,
        "role": "记者",
        "text": "车手踩了刹车。失灵的是制动系统。",
    },
]

# Boundaries sit in pauses or room tails.  The first phrase of line 41
# ("我没事儿") is deliberately left in place and only its second phrase is
# muted; the other four source ranges are replaced by the excerpts above.
MUTES = [
    (174.10, 176.55),
    (213.68, 214.70),
    (216.10, 219.20),
    (243.40, 246.40),
    (286.80, 290.25),
]

PICTURE_CUES = [
    (122.300, "train-crossing", "列车轮轨主瞬态；蓝车已通过报话在 122.940 秒之后"),
    (170.120, "tunnel-scrape", "隧道短促擦碰可见接触起点"),
    (170.740, "mirror-break", "后视镜折断的塑料/金属断裂与少量玻璃"),
    (174.620, "red-safe", "只保留原声“我没事”，已删除“差一点儿”"),
    (193.860, "side-squeeze", "两车挤压接触，连续金属摩擦"),
    (204.120, "first-glass", "第一处可见玻璃破裂后 120 毫秒内起声"),
    (212.940, "blue-safe", "只保留原声“我没事儿”，删除救护车内容"),
    (216.280, "yellow-relief", "原声“吓死我了”移至应答镜头开头"),
    (245.220, "missed-exit", "画面越过出口后才说“错过出口”"),
    (284.300, "supervisor-track-two", "第二轨主管录音，接在首句记者播报之后"),
    (288.000, "reporter-resume", "记者第二句延后恢复，避开主管录音"),
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_sources() -> dict[str, str]:
    hashes: dict[str, str] = {}
    for name, path in SOURCES.items():
        if not path.is_file():
            raise FileNotFoundError(path)
        if name in EXPECTED_SHA256:
            actual = sha256(path)
            if actual != EXPECTED_SHA256[name]:
                raise RuntimeError(f"unexpected {name} source: {actual}")
            hashes[name] = actual
    return hashes


def render_dialogue_patch(source: Path, destination: Path) -> None:
    """Mute rejected clauses and lay retained phrases into their V7 slots."""
    split = len(DIALOGUE_EDITS) + 1
    labels = ["base", *[f"s{i}" for i in range(len(DIALOGUE_EDITS))]]
    graph = [f"[0:a]asplit={split}" + "".join(f"[{x}]" for x in labels)]
    expression = "+".join(f"between(t,{a:.3f},{z:.3f})" for a, z in MUTES)
    graph.append(f"[base]volume=0:enable='{expression}'[main]")
    mix_labels = ["main"]
    for index, edit in enumerate(DIALOGUE_EDITS):
        target = edit["target_start"]
        delay_ms = round(float(target) * 1000)
        graph.append(
            f"[s{index}]atrim=start={edit['source_start']:.3f}:end={edit['source_end']:.3f},"
            f"asetpts=PTS-STARTPTS,adelay=delays={delay_ms}:all=1[o{index}]"
        )
        mix_labels.append(f"o{index}")
    graph.append(
        "".join(f"[{label}]" for label in mix_labels)
        + f"amix=inputs={len(mix_labels)}:normalize=0:dropout_transition=0,"
          "atrim=0:300,asetpts=N/SR/TB[out]"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [*FFMPEG, "-y", "-i", str(source), "-filter_complex", ";".join(graph),
         "-map", "[out]", "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s24le",
         str(destination)],
        check=True,
    )


def train_horn(duration: float = 1.7) -> np.ndarray:
    count = round(duration * RATE)
    t = np.arange(count, dtype=np.float32) / RATE
    vibrato = 1.0 + 0.004 * np.sin(2 * math.pi * 4.7 * t)
    signal = np.zeros(count, dtype=np.float32)
    for frequency, level in ((147.0, 0.55), (185.0, 0.42), (220.0, 0.27)):
        phase = 2 * math.pi * np.cumsum(frequency * vibrato) / RATE
        signal += np.sin(phase).astype(np.float32) * level
    signal *= (0.84 + 0.16 * np.sin(2 * math.pi * 0.8 * t)).astype(np.float32)
    return fx.fade(np.tanh(signal * 0.72).astype(np.float32), 0.14, 0.30)


def rail_rumble(rng: np.random.Generator, duration: float = 7.2) -> np.ndarray:
    count = round(duration * RATE)
    t = np.arange(count, dtype=np.float32) / RATE
    noise = fx.shaped_noise(rng, duration, 5, 95)
    low = np.sin(2 * math.pi * (43 + 2.2 * np.sin(2 * math.pi * 0.35 * t)) * t)
    # Float32 sin(pi) can land a few ulps below zero; clipping prevents a
    # fractional power from introducing NaNs into the 300-second stem.
    envelope = np.maximum(
        np.sin(np.linspace(0, math.pi, count, dtype=np.float32)), 0.0
    ) ** 0.7
    return fx.fade(np.tanh((noise * 0.33 + low * 0.48) * envelope).astype(np.float32), 0.35, 0.60)


def render_sfx_patch(destination: Path) -> dict[str, float]:
    rng = np.random.default_rng(26_121_607)
    temp = WORK / "sfx.f32"
    stage = fx.Stage(temp)

    # The body approaches before the crossing, but the first unmistakable
    # wheel/rail transient is locked to 02:02.300.
    stage.add(rail_rumble(rng), 119.20, -19.0, -0.72, 0.74)
    stage.add(train_horn(), 121.52, -17.5, -0.62, 0.18)
    for index, when in enumerate(np.arange(122.30, 127.40, 0.235)):
        level = -13.0 - min(index * 0.28, 5.0)
        stage.add(fx.resample_pitch(fx.gear_clack(rng), 0.66 + 0.06 * (index % 3)),
                  float(when), level, -0.72 + min(index / 20, 1.0) * 1.42)

    # 02:50 contact: a brief body scrape, then a separate mirror break.
    stage.add(fx.scrape(rng, 1.10), 170.12, -9.5, 0.52, -0.18)
    stage.add(fx.synth_impact(rng, 0.34, 0.37), 170.74, -11.5, 0.34)
    stage.add(fx.gear_clack(rng), 170.76, -10.5, 0.46)
    stage.add(fx.glass_burst(rng, 0.42), 170.82, -18.0, 0.43)

    # 03:14 is sustained panel-to-panel pressure, not a fresh crash.
    stage.add(fx.scrape(rng, 1.72), 193.86, -11.0, -0.05, 0.54)
    stage.add(fx.tire_squeal(rng, 1.20, 0.46), 194.08, -18.0, 0.12, 0.46)

    # Glass begins only after the first visible fracture at 03:24.
    stage.add(fx.glass_burst(rng, 1.08), 204.12, -10.5, 0.22)
    stage.add(fx.debris_tail(rng, 1.34), 204.26, -17.0, 0.16, -0.08)

    stats = fx.write_stage(stage, destination)
    stage.close()
    temp.unlink(missing_ok=True)
    return stats


def write_captions() -> list[dict[str, object]]:
    with SOURCES["captions"].open(newline="", encoding="utf-8-sig") as source:
        rows = list(csv.DictReader(source, delimiter="\t"))

    rebuilt: list[dict[str, object]] = []
    for row in rows:
        start = float(row["start"])
        text = row["text"]
        if text == "差一点儿……我没事。":
            continue
        if text == "我没事儿……快叫救护车！":
            rebuilt.append({"start": 212.940, "end": 213.700, "role": "蓝", "text": "我没事儿。"})
            continue
        if text == "已经叫了……吓死我了。":
            continue
        if text == "该死！错过出口了！":
            continue
        if 286.8 < start < 290:
            continue
        rebuilt.append({
            "start": start,
            "end": float(row["end"]),
            "role": row["role"],
            "text": text,
        })

    for edit in DIALOGUE_EDITS:
        rebuilt.append({
            "start": edit["target_start"],
            "end": edit["target_start"] + edit["source_end"] - edit["source_start"],
            "role": edit["role"],
            "text": edit["text"],
        })
    rebuilt.sort(key=lambda row: float(row["start"]))
    for previous, current in zip(rebuilt, rebuilt[1:]):
        if float(previous["end"]) > float(current["start"]):
            raise RuntimeError(f"overlapping captions: {previous} / {current}")

    with (HERE / "captions.tsv").open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=["start", "end", "role", "text"],
                                delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row in rebuilt:
            writer.writerow({
                "start": f"{float(row['start']):.3f}".rstrip("0").rstrip("."),
                "end": f"{float(row['end']):.3f}".rstrip("0").rstrip("."),
                "role": row["role"],
                "text": row["text"],
            })

    def stamp(seconds: float) -> str:
        millis = round(seconds * 1000)
        return f"00:{millis // 60_000:02d}:{millis // 1000 % 60:02d},{millis % 1000:03d}"

    srt = "".join(
        f"{number}\n{stamp(float(row['start']))} --> {stamp(float(row['end']))}\n"
        f"{row['text']}\n\n"
        for number, row in enumerate(rebuilt, 1)
    )
    (OUTPUTS / "captions.srt").write_text(srt, encoding="utf-8")
    return rebuilt


def write_picture_cues() -> None:
    with (HERE / "picture-alignment.tsv").open("w", newline="", encoding="utf-8") as target:
        writer = csv.writer(target, delimiter="\t", lineterminator="\n")
        writer.writerow(["time", "seconds", "cue", "picture_alignment"])
        for seconds, cue, note in PICTURE_CUES:
            minute = int(seconds // 60)
            remainder = seconds - minute * 60
            writer.writerow([f"{minute:02d}:{remainder:06.3f}", f"{seconds:.3f}", cue, note])


def render_mix(dialogue: Path, room: Path, sfx: Path, destination: Path) -> None:
    score_options = (
        fx.score_automation()
        + ",volume=-3.0dB,"
          "volume=-6dB:enable='between(t,0,12)+between(t,20,54)+between(t,139,161)+between(t,278,300)'"
    )
    graph = (
        f"[0:a]{score_options}[mus];"
        "[2:a]asplit=3[ds][dp][d];"
        "[mus][ds]sidechaincompress=threshold=0.009:ratio=7:attack=8:release=440[score];"
        "[1:a][4:a]amix=inputs=2:normalize=0:dropout_transition=0,"
        "volume=0.9dB,highpass=f=28[car];"
        "[car][dp]sidechaincompress=threshold=0.013:ratio=4:attack=6:release=280[prod];"
        "[d]volume=2.4dB[voice];"
        "[score][prod][voice][3:a]amix=inputs=4:normalize=0:dropout_transition=0,"
        "loudnorm=I=-16.6:LRA=13:TP=-1.5,"
        "alimiter=limit=0.855:attack=4:release=85:level=false:latency=true,"
        "atrim=0:300,afade=t=in:d=0.12,afade=t=out:st=299:d=1[mix]"
    )
    inputs = [SOURCES["score"], SOURCES["production"], dialogue, room, sfx]
    subprocess.run(
        [*FFMPEG, "-y", *[item for path in inputs for item in ("-i", str(path))],
         "-filter_complex", graph, "-map", "[mix]", "-ar", str(RATE), "-ac", "2",
         "-c:a", "pcm_s24le", str(destination)],
        check=True,
    )


def main() -> None:
    started = time.monotonic()
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    source_hashes = verify_sources()

    patched_dialogue = WORK / "dialogue-v7.wav"
    patched_room = WORK / "room-v7.wav"
    sfx_patch = WORK / "sfx-v7.wav"
    render_dialogue_patch(SOURCES["dialogue"], patched_dialogue)
    render_dialogue_patch(SOURCES["room"], patched_room)
    sfx_stats = render_sfx_patch(sfx_patch)
    captions = write_captions()
    write_picture_cues()
    render_mix(patched_dialogue, patched_room, sfx_patch, OUTPUTS / "mix.wav")

    log = {
        "baseline": "V6 picture / V5 retained soundtrack stems",
        "seconds": SECONDS,
        "sample_rate": RATE,
        "channels": 2,
        "source_sha256": source_hashes,
        "dialogue_edits": DIALOGUE_EDITS,
        "muted_ranges": MUTES,
        "picture_cues": [
            {"seconds": seconds, "cue": cue, "note": note}
            for seconds, cue, note in PICTURE_CUES
        ],
        "caption_count": len(captions),
        "sfx_patch_stats": sfx_stats,
        "output_sha256": sha256(OUTPUTS / "mix.wav"),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "new_voice_generation": False,
    }
    (LOGS / "build.json").write_text(
        json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(log, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
