#!/usr/bin/env python3
"""Validate the 24 fps cue ledger and its 300-second V8 mix."""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import os
import subprocess
from pathlib import Path

os.environ.update(
    OPENBLAS_NUM_THREADS="1",
    OMP_NUM_THREADS="1",
    VECLIB_MAXIMUM_THREADS="1",
)

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MIX = HERE / "outputs/mix.wav"
SFX = HERE / ".work/sfx-v8.wav"
DIALOGUE = HERE / ".work/dialogue-v8.wav"
RATE = 48_000
FPS = 24

spec = importlib.util.spec_from_file_location(
    "v8_sound_build", HERE / "build.py"
)
if spec is None or spec.loader is None:
    raise RuntimeError("cannot load sound builder")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rms_db(path: Path, start: float, duration: float) -> float:
    payload = subprocess.check_output([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2",
        "-ss", f"{start:.6f}", "-t", f"{duration:.6f}", "-i", str(path),
        "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-",
    ])
    samples = np.frombuffer(payload, dtype="<f4")
    return round(20 * math.log10(max(float(np.sqrt(np.mean(samples ** 2))), 1e-9)), 2)


def main() -> None:
    required = [
        MIX, SFX, DIALOGUE, HERE / "cues.tsv", HERE / "captions.tsv",
        HERE / "outputs/captions.srt", HERE / "logs/build.json",
    ]
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(path)

    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_name,sample_rate,channels,bits_per_sample,duration",
        "-of", "json", str(MIX),
    ], text=True))["streams"][0]
    assert probe["codec_name"] == "pcm_s24le", probe
    assert int(probe["sample_rate"]) == RATE, probe
    assert int(probe["channels"]) == 2, probe
    assert int(probe["bits_per_sample"]) == 24, probe
    assert abs(float(probe["duration"]) - 300.0) < 0.001, probe

    cues = build.read_cues()
    for cue in cues.values():
        frame = int(cue["frame"])
        seconds = float(cue["seconds"])
        assert round(seconds * RATE) == frame * (RATE // FPS), cue

    roll = [cues[name]["frame"] for name in (
        "roll-curb-contact", "roll-side-impact", "roll-roof-impact"
    )]
    assert roll[0] < roll[1] < roll[2], roll

    # A collision transient may begin on its declared picture frame, never in
    # the preceding 35 ms.  Roof impact allows the earlier debris tail to
    # remain audible, so its check compares energy rather than requiring zero.
    onset: dict[str, dict[str, float]] = {}
    for name in ("tunnel-scrape", "side-squeeze", "roll-curb-contact", "roll-side-impact"):
        seconds = float(cues[name]["seconds"])
        before = rms_db(SFX, seconds - 0.040, 0.035)
        after = rms_db(SFX, seconds, 0.080)
        assert before < -80.0, (name, before)
        assert after > -45.0, (name, after)
        onset[name] = {"before_dbfs": before, "after_dbfs": after}
    roof_seconds = float(cues["roll-roof-impact"]["seconds"])
    roof_before = rms_db(SFX, roof_seconds - 0.040, 0.035)
    roof_after = rms_db(SFX, roof_seconds, 0.080)
    assert roof_after > roof_before + 35.0, (roof_before, roof_after)
    onset["roll-roof-impact"] = {"before_dbfs": roof_before, "after_dbfs": roof_after}

    with (HERE / "captions.tsv").open(newline="", encoding="utf-8-sig") as source:
        captions = list(csv.DictReader(source, delimiter="\t"))
    assert captions
    for previous, current in zip(captions, captions[1:]):
        assert float(previous["end"]) <= float(current["start"]), (previous, current)
    missed = next(row for row in captions if row["text"] == "该死！错过出口了！")
    assert abs(float(missed["start"]) - float(cues["missed-exit"]["seconds"])) < 1e-6
    rejected = {"差一点儿……我没事。", "我没事儿……快叫救护车！", "已经叫了……吓死我了。"}
    assert rejected.isdisjoint({row["text"] for row in captions})

    dialogue_windows = {
        "missed-exit": rms_db(DIALOGUE, float(cues["missed-exit"]["seconds"]), 3.0),
        "supervisor": rms_db(DIALOGUE, 284.30, 3.45),
        "reporter": rms_db(DIALOGUE, 288.00, 3.18),
    }
    assert all(value > -38.0 for value in dialogue_windows.values()), dialogue_windows

    loudness = build.fx.loudness(MIX)
    assert -17.3 <= loudness["integrated_lufs"] <= -15.8, loudness
    assert loudness["true_peak_dbtp"] <= -1.0, loudness

    build_log = json.loads((HERE / "logs/build.json").read_text(encoding="utf-8"))
    assert build_log["output_sha256"] == sha256(MIX)
    assert build_log["cue_sha256"] == sha256(HERE / "cues.tsv")

    result = {
        "ok": True,
        "deliverable": {
            "path": str(MIX.relative_to(ROOT)),
            "sha256": sha256(MIX),
            "bytes": MIX.stat().st_size,
            "codec": probe["codec_name"],
            "sample_rate": int(probe["sample_rate"]),
            "channels": int(probe["channels"]),
            "bits_per_sample": int(probe["bits_per_sample"]),
            "duration_seconds": float(probe["duration"]),
        },
        "picture_fps": FPS,
        "samples_per_frame": RATE // FPS,
        "cue_count": len(cues),
        "caption_count": len(captions),
        "roll_contact_frames": roll,
        "transient_onsets": onset,
        "dialogue_window_rms_dbfs": dialogue_windows,
        "loudness": loudness,
        "checks": [
            "300 秒、48 kHz、双声道、24-bit PCM",
            "每个 24 fps 画格精确对应 2,000 个音频采样",
            "擦碰、挤压、前轮接触和第一次侧面落地前无提前碰撞瞬态",
            "翻滚依次为前轮接触、侧面落地和车顶落地",
            "错过出口对白由同一个画格提示控制",
            "节目响度和真峰值通过",
        ],
    }
    (HERE / "validation.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
