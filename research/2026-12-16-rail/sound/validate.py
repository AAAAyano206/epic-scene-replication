#!/usr/bin/env python3
"""Validate the V7 audio deliverable and its editorial cue sheet."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import subprocess
import sys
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
DIALOGUE = HERE / ".work/dialogue-v7.wav"
CAPTIONS = HERE / "captions.tsv"
CUES = HERE / "picture-alignment.tsv"
sys.path.insert(0, str(ROOT / "research/2026-12-15-blackbox/sound"))
import render as fx  # noqa: E402


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rms_db(path: Path, start: float, duration: float) -> float:
    payload = subprocess.check_output([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2",
        "-ss", str(start), "-t", str(duration), "-i", str(path),
        "-ac", "1", "-ar", "48000", "-f", "f32le", "-",
    ])
    samples = np.frombuffer(payload, dtype="<f4")
    return round(20 * math.log10(max(float(np.sqrt(np.mean(samples ** 2))), 1e-9)), 2)


def main() -> None:
    for path in (MIX, DIALOGUE, CAPTIONS, CUES, HERE / "outputs/captions.srt"):
        if not path.is_file():
            raise FileNotFoundError(path)

    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_name,sample_rate,channels,bits_per_sample,duration",
        "-of", "json", str(MIX),
    ], text=True))
    stream = probe["streams"][0]
    assert stream["codec_name"] == "pcm_s24le", stream
    assert int(stream["sample_rate"]) == 48_000, stream
    assert int(stream["channels"]) == 2, stream
    assert int(stream["bits_per_sample"]) == 24, stream
    assert abs(float(stream["duration"]) - 300.0) < 0.001, stream

    with CAPTIONS.open(newline="", encoding="utf-8-sig") as source:
        captions = list(csv.DictReader(source, delimiter="\t"))
    assert captions
    for previous, current in zip(captions, captions[1:]):
        assert float(previous["end"]) <= float(current["start"]), (previous, current)
    texts = [row["text"] for row in captions]
    for rejected in ("差一点儿……我没事。", "我没事儿……快叫救护车！", "已经叫了……吓死我了。"):
        assert rejected not in texts
    for required in ("我没事。", "我没事儿。", "吓死我了。", "这段删了。报告就写，车手失误。"):
        assert required in texts

    with CUES.open(newline="", encoding="utf-8-sig") as source:
        cues = list(csv.DictReader(source, delimiter="\t"))
    cue_times = {row["cue"]: float(row["seconds"]) for row in cues}
    assert cue_times["train-crossing"] == 122.300
    assert cue_times["tunnel-scrape"] == 170.120
    assert cue_times["side-squeeze"] == 193.860
    assert cue_times["first-glass"] == 204.120
    assert cue_times["missed-exit"] > 245.0
    assert cue_times["supervisor-track-two"] > 279.0

    # Validate the edited voice stem itself, not only its subtitle ledger.  A
    # previous implementation could produce correct timestamps but fail to
    # delay the copied waveform into the destination slot.
    dialogue_windows = {
        "red_safe_174.62": rms_db(DIALOGUE, 174.62, 0.90),
        "blue_safe_212.94": rms_db(DIALOGUE, 212.94, 0.76),
        "yellow_relief_216.28": rms_db(DIALOGUE, 216.28, 1.38),
        "missed_exit_245.22": rms_db(DIALOGUE, 245.22, 3.00),
        "supervisor_284.30": rms_db(DIALOGUE, 284.30, 3.45),
        "reporter_288.00": rms_db(DIALOGUE, 288.00, 3.18),
    }
    assert all(value > -38.0 for value in dialogue_windows.values()), dialogue_windows
    rejected_windows = {
        "red_rejected_lead": rms_db(DIALOGUE, 174.10, 0.48),
        "rescue_clause": rms_db(DIALOGUE, 213.75, 0.80),
        "premature_exit_line": rms_db(DIALOGUE, 243.55, 1.40),
    }
    # The radio line leaves a sub-audible codec/room tail around -52 dBFS even
    # after its spoken clause is muted; keep the rejection threshold well
    # below programme ambience while allowing that retained tail.
    assert all(value < -48.0 for value in rejected_windows.values()), rejected_windows

    loudness = fx.loudness(MIX)
    assert -17.3 <= loudness["integrated_lufs"] <= -15.8, loudness
    assert loudness["true_peak_dbtp"] <= -1.0, loudness
    result = {
        "ok": True,
        "deliverable": {
            "path": str(MIX.relative_to(ROOT)),
            "sha256": sha256(MIX),
            "bytes": MIX.stat().st_size,
            "codec": stream["codec_name"],
            "bits_per_sample": int(stream["bits_per_sample"]),
            "sample_rate": int(stream["sample_rate"]),
            "channels": int(stream["channels"]),
            "duration_seconds": float(stream["duration"]),
        },
        "loudness": loudness,
        "caption_count": len(captions),
        "cue_count": len(cues),
        "dialogue_window_rms_dbfs": dialogue_windows,
        "rejected_dialogue_window_rms_dbfs": rejected_windows,
        "programme_window_rms_dbfs": {
            "train_122.3": rms_db(MIX, 122.20, 0.80),
            "tunnel_scrape_170.12": rms_db(MIX, 170.12, 1.10),
            "squeeze_193.86": rms_db(MIX, 193.86, 1.72),
            "glass_204.12": rms_db(MIX, 204.12, 1.08),
            "supervisor_284.30": rms_db(MIX, 284.30, 3.45),
        },
        "checks": [
            "300 秒、48 kHz、双声道、24-bit PCM",
            "字幕无重叠，弃用对白不再出现在字幕",
            "列车、擦碰、挤压、玻璃和第二轨主管时码锁定",
            "节目响度及真峰值通过",
        ],
    }
    (HERE / "validation.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
