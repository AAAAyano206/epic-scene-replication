#!/usr/bin/env python3
"""Validate V13 sound timing, programme locality, clipping and event sync."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess as sp

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = ROOT / "research/2026-12-16-apex/sound/program.m4a"
CLEAN_DIALOGUE = ROOT / "research/2026-12-16-structure/sound/outputs/dialogue.wav"
PROGRAM = HERE / "program.m4a"
SLOW = HERE / "slow.m4a"
ACTION = HERE / "action.flac"
RATE = 48_000
START = 4602 / 24
SOURCE_SECONDS = 430 / 24
FFMPEG = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2", "-filter_threads", "1"]


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def probe(path: Path) -> dict:
    return json.loads(sp.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,codec_name,sample_rate,channels", "-of", "json", str(path),
    ]))


def decode(path: Path, start: float, duration: float) -> np.ndarray:
    raw = sp.check_output(FFMPEG + [
        "-ss", f"{start:.9f}", "-t", f"{duration:.9f}", "-i", str(path),
        "-map", "0:a:0", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-",
    ])
    values = np.frombuffer(raw, dtype="<f4")
    return values[: values.size // 2 * 2].reshape(-1, 2)


def correlation(a: np.ndarray, b: np.ndarray) -> float:
    length = min(len(a), len(b))
    first = a[:length].astype(np.float64).ravel()
    second = b[:length].astype(np.float64).ravel()
    first -= np.mean(first)
    second -= np.mean(second)
    return float(np.dot(first, second) / max(np.linalg.norm(first) * np.linalg.norm(second), 1.0e-12))


def loudness(path: Path) -> tuple[float, float]:
    result = sp.run([
        "ffmpeg", "-hide_banner", "-nostdin", "-threads", "2", "-i", str(path),
        "-filter_complex", "ebur128=peak=true", "-f", "null", "-",
    ], check=True, stdout=sp.DEVNULL, stderr=sp.PIPE, text=True)
    integrated = re.findall(r"I:\s*(-?[0-9.]+) LUFS", result.stderr)
    peak = re.findall(r"Peak:\s*(-?[0-9.]+) dBFS", result.stderr)
    if not integrated or not peak:
        raise AssertionError("EBU R128 summary missing")
    return float(integrated[-1]), float(peak[-1])


def main() -> None:
    for path in (PROGRAM, SLOW, ACTION, HERE / "build.json"):
        if not path.exists() or path.stat().st_size == 0:
            raise AssertionError(path)
    program = probe(PROGRAM)
    slow = probe(SLOW)
    action = probe(ACTION)
    pstream = next(item for item in program["streams"] if item["codec_type"] == "audio")
    sstream = next(item for item in slow["streams"] if item["codec_type"] == "audio")
    assert pstream["codec_name"] == "aac" and sstream["codec_name"] == "aac"
    assert pstream["sample_rate"] == sstream["sample_rate"] == "48000"
    assert pstream["channels"] == sstream["channels"] == 2
    assert abs(float(program["format"]["duration"]) - 300.0) <= 0.001
    assert abs(float(slow["format"]["duration"]) - 89.583333) <= 0.002
    assert abs(float(action["format"]["duration"]) - SOURCE_SECONDS) <= 0.001

    programme_lufs, programme_peak = loudness(PROGRAM)
    slow_lufs, slow_peak = loudness(SLOW)
    assert programme_peak <= -1.0 and slow_peak <= -1.0
    assert -22.5 <= programme_lufs <= -13.0
    assert -32.0 <= slow_lufs <= -11.0

    locality = []
    for start in (20.0, 100.0, 170.0, 250.0):
        value = correlation(decode(BASE, start, 2.0), decode(PROGRAM, start, 2.0))
        assert value >= 0.994, (start, value)
        locality.append({"start_s": start, "correlation": round(value, 7)})

    build = json.loads((HERE / "build.json").read_text(encoding="utf-8"))
    assert build["programme_bed"]["old_action_mix_retained_fraction"] == 0.0
    assert build["inputs"][str(CLEAN_DIALOGUE.relative_to(ROOT))]["sha256"] == sha256(CLEAN_DIALOGUE)
    event_sync = build["normal"]["events"]
    expected_events = {
        "split": 6.741667,
        "curb": 9.264583,
        "bottom_edge_touch": 9.427083,
        "ground_side": 10.1,
        "ground_roof": 10.777083,
        "stop": 13.516667,
    }
    for name, expected_time in expected_events.items():
        assert abs(float(event_sync[name]) - expected_time) <= 1.0 / 120.0, (name, event_sync[name])
    expected_side = (1.0, 1.491667)
    assert len(event_sync["yellow_side"]) == len(expected_side)
    for actual, expected_time in zip(event_sync["yellow_side"], expected_side):
        assert abs(float(actual) - expected_time) <= 1.0 / 120.0, (actual, expected_time)
    assert "barrier_peak" not in event_sync and "body_peak" not in event_sync
    expected_glass = (1.558333, 9.283333, 9.3, 10.775)
    assert len(event_sync["glass"]) == len(expected_glass)
    for actual, expected_time in zip(event_sync["glass"], expected_glass):
        assert abs(float(actual) - expected_time) <= 1.0 / 120.0, (actual, expected_time)

    dialogue = []
    for begin, end in ((192.083333, 194.114333), (194.416667, 195.848667), (209.23, 209.666)):
        original_voice = decode(CLEAN_DIALOGUE, begin, end - begin)
        revised_voice = decode(PROGRAM, begin, end - begin)
        value = correlation(original_voice, revised_voice)
        dry_rms = float(np.sqrt(np.mean(original_voice.astype(np.float64) ** 2)))
        revised_rms = float(np.sqrt(np.mean(revised_voice.astype(np.float64) ** 2)))
        assert dry_rms > 0.002 and revised_rms > dry_rms * 0.65, (begin, dry_rms, revised_rms)
        assert value >= 0.35, (begin, value)
        dialogue.append({"start_s": begin, "end_s": end, "correlation": round(value, 7)})

    revised = decode(PROGRAM, START, SOURCE_SECONDS)
    original = decode(BASE, START, SOURCE_SECONDS)
    delta = revised[:min(len(revised), len(original))] - original[:min(len(revised), len(original))]
    delta_rms = 20 * math.log10(max(float(np.sqrt(np.mean(delta.astype(np.float64) ** 2))), 1.0e-12))
    assert delta_rms > -38.0
    # No boundary click larger than five times the local high-percentile derivative.
    boundary_ratios = {}
    for boundary in (START, START + SOURCE_SECONDS):
        samples = decode(PROGRAM, boundary - 0.025, 0.05)
        derivative = np.max(np.abs(np.diff(samples, axis=0)), axis=1)
        centre = len(derivative) // 2
        ratio = float(np.max(derivative[centre - 3:centre + 4])) / max(float(np.percentile(derivative, 97.5)), 1.0e-8)
        assert ratio < 5.0, ratio
        boundary_ratios[f"{boundary:.6f}"] = round(ratio, 4)

    report = {
        "schema": "runout-v13-120hz-sound-validation-v1",
        "passed": True,
        "programme": {"duration_s": float(program["format"]["duration"]), "integrated_lufs": programme_lufs, "true_peak_dbtp": programme_peak, "sha256": sha256(PROGRAM)},
        "slow": {"duration_s": float(slow["format"]["duration"]), "integrated_lufs": slow_lufs, "true_peak_dbtp": slow_peak, "sha256": sha256(SLOW)},
        "action": {"duration_s": float(action["format"]["duration"]), "sha256": sha256(ACTION)},
        "outside_target_correlation": locality,
        "dialogue_correlation": dialogue,
        "event_sync": event_sync,
        "target_delta_dbfs": round(delta_rms, 3),
        "boundary_derivative_ratios": boundary_ratios,
    }
    (HERE / "validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
