#!/usr/bin/env python3
"""Validate timing, dialogue headroom, locality and deliverable format for V12 sound."""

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
BASE = ROOT / "research/2026-12-16-velocity/sound/program.m4a"
PROGRAM = HERE / "program.m4a"
CONTACT = HERE / "contact-sfx.flac"
DRAIN = HERE / "drain-sfx.flac"
QUARTER = HERE / "contact-quarter.m4a"
AB = HERE / "ab.mp4"
RATE = 48_000
FFMPEG = [
    "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2",
    "-filter_threads", "1", "-filter_complex_threads", "1",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def probe(path: Path) -> dict:
    output = sp.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=index,codec_type,codec_name,sample_rate,channels,width,height,r_frame_rate",
        "-of", "json", str(path),
    ])
    return json.loads(output)


def decode(path: Path, start: float, duration: float) -> np.ndarray:
    output = sp.check_output(FFMPEG + [
        "-ss", f"{start:.9f}", "-t", f"{duration:.9f}", "-i", str(path),
        "-map", "0:a:0", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-",
    ])
    samples = np.frombuffer(output, dtype="<f4")
    return samples[: samples.size // 2 * 2].reshape(-1, 2)


def rms_dbfs(samples: np.ndarray) -> float:
    value = float(np.sqrt(np.mean(samples.astype(np.float64) ** 2)))
    return 20.0 * math.log10(max(value, 1.0e-12))


def correlation(first: np.ndarray, second: np.ndarray) -> float:
    length = min(len(first), len(second))
    a = first[:length].reshape(-1).astype(np.float64)
    b = second[:length].reshape(-1).astype(np.float64)
    a -= np.mean(a)
    b -= np.mean(b)
    return float(np.dot(a, b) / max(np.linalg.norm(a) * np.linalg.norm(b), 1.0e-12))


def loudness(path: Path) -> tuple[float, float]:
    result = sp.run(
        [
            "ffmpeg", "-hide_banner", "-nostdin", "-threads", "2", "-i", str(path),
            "-filter_complex", "ebur128=peak=true", "-f", "null", "-",
        ],
        check=True, stdout=sp.DEVNULL, stderr=sp.PIPE, text=True,
    )
    integrated = re.findall(r"I:\s*(-?[0-9.]+) LUFS", result.stderr)
    peaks = re.findall(r"Peak:\s*(-?[0-9.]+) dBFS", result.stderr)
    if not integrated or not peaks:
        raise RuntimeError("ffmpeg ebur128 summary was not found")
    return float(integrated[-1]), float(peaks[-1])


def boundary_ratio(path: Path, boundary: float) -> float:
    samples = decode(path, boundary - 0.025, 0.05)
    derivative = np.max(np.abs(np.diff(samples, axis=0)), axis=1)
    centre = len(derivative) // 2
    centre_peak = float(np.max(derivative[max(0, centre - 3):centre + 4]))
    reference = float(np.percentile(derivative, 97.5))
    return centre_peak / max(reference, 1.0e-8)


def high_frequency_ratio_db(samples: np.ndarray, threshold_hz: float = 8000.0) -> float:
    mono = np.mean(samples, axis=1).astype(np.float64)
    spectrum = np.fft.rfft(mono)
    frequencies = np.fft.rfftfreq(len(mono), 1.0 / RATE)
    energy = np.abs(spectrum) ** 2
    audible = float(np.sum(energy[(frequencies >= 20.0) & (frequencies <= 20_000.0)]))
    high = float(np.sum(energy[frequencies >= threshold_hz]))
    return 10.0 * math.log10(max(high / max(audible, 1.0e-18), 1.0e-18))


def main() -> None:
    required = (PROGRAM, CONTACT, DRAIN, QUARTER, AB, HERE / "build.json", HERE / "cues.json")
    for path in required:
        if not path.exists() or path.stat().st_size == 0:
            raise AssertionError(f"missing output: {path}")

    programme_probe = probe(PROGRAM)
    quarter_probe = probe(QUARTER)
    ab_probe = probe(AB)
    audio = next(row for row in programme_probe["streams"] if row["codec_type"] == "audio")
    assert audio["codec_name"] == "aac"
    assert audio["sample_rate"] == "48000" and audio["channels"] == 2
    assert abs(float(programme_probe["format"]["duration"]) - 300.0) <= 0.001
    quarter_audio = next(row for row in quarter_probe["streams"] if row["codec_type"] == "audio")
    assert quarter_audio["codec_name"] == "aac"
    assert quarter_audio["sample_rate"] == "48000" and quarter_audio["channels"] == 2
    assert abs(float(quarter_probe["format"]["duration"]) - 26.333333) <= 0.002
    assert abs(float(ab_probe["format"]["duration"]) - 13.166667) <= 0.05

    integrated_lufs, true_peak = loudness(PROGRAM)
    assert true_peak <= -1.0, true_peak
    assert -22.5 <= integrated_lufs <= -13.0, integrated_lufs

    locality: list[dict[str, float]] = []
    for start in (20.0, 100.0, 250.0):
        base = decode(BASE, start, 2.0)
        revised = decode(PROGRAM, start, 2.0)
        value = correlation(base, revised)
        assert value >= 0.995, (start, value)
        locality.append({"start_s": start, "correlation": round(value, 7)})

    drain_base = decode(BASE, 4386 / 24, 1.0)
    drain_new = decode(PROGRAM, 4386 / 24, 1.0)
    contact_base = decode(BASE, 4602 / 24, 158 / 24)
    contact_new = decode(PROGRAM, 4602 / 24, 158 / 24)
    drain_delta = rms_dbfs(drain_new - drain_base)
    contact_delta = rms_dbfs(contact_new - contact_base)
    assert drain_delta > -42.0, drain_delta
    assert contact_delta > -38.0, contact_delta

    effect = decode(CONTACT, 0.0, 158 / 24)
    clean = decode(HERE / "shot87-clean-base.flac", 0.0, 158 / 24)
    dialogue_intervals = ((192.083333 - 191.75, 194.114333 - 191.75), (194.416667 - 191.75, 195.848667 - 191.75))
    dialogue_margins = []
    for begin, end in dialogue_intervals:
        first = round(begin * RATE)
        last = round(end * RATE)
        margin = rms_dbfs(clean[first:last]) - rms_dbfs(effect[first:last])
        assert margin >= 10.0, margin
        dialogue_margins.append(round(margin, 3))

    energy = np.mean(effect.astype(np.float64) ** 2, axis=1)
    window = max(1, round(0.010 * RATE))
    rolling = np.convolve(energy, np.ones(window) / window, mode="same")
    peak_time = int(np.argmax(rolling)) / RATE
    assert 0.94 <= peak_time <= 1.08, peak_time
    second = effect[round(1.47 * RATE):round(1.62 * RATE)]
    late_bed = effect[round(4.6 * RATE):round(5.6 * RATE)]
    second_over_bed_db = rms_dbfs(second) - rms_dbfs(late_bed)
    assert second_over_bed_db >= 2.0, second_over_bed_db
    contact_high_ratio = high_frequency_ratio_db(effect)
    drain_high_ratio = high_frequency_ratio_db(decode(DRAIN, 0.0, 1.0))
    assert contact_high_ratio <= -30.0, contact_high_ratio
    assert drain_high_ratio <= -30.0, drain_high_ratio

    boundaries = {
        f"{point:.6f}": round(boundary_ratio(PROGRAM, point), 4)
        for point in (4386 / 24, 4410 / 24, 4602 / 24, 4760 / 24)
    }
    assert max(boundaries.values()) < 4.0, boundaries

    report = {
        "schema": "apex-v12-contact-sound-validation-v1",
        "passed": True,
        "programme": {
            "duration_s": float(programme_probe["format"]["duration"]),
            "codec": audio["codec_name"],
            "sample_rate": int(audio["sample_rate"]),
            "channels": audio["channels"],
            "integrated_lufs": integrated_lufs,
            "true_peak_dbtp": true_peak,
            "sha256": sha256(PROGRAM),
        },
        "quarter": {"duration_s": float(quarter_probe["format"]["duration"]), "sha256": sha256(QUARTER)},
        "ab": {"duration_s": float(ab_probe["format"]["duration"]), "sha256": sha256(AB)},
        "outside_target_correlation": locality,
        "target_delta_dbfs": {"drain": round(drain_delta, 3), "shot_087": round(contact_delta, 3)},
        "dialogue_rms_margin_db": dialogue_margins,
        "contact_effect_peak_time_s": round(peak_time, 6),
        "secondary_contact_over_late_bed_db": round(second_over_bed_db, 3),
        "energy_above_8khz_db_relative": {
            "contact": round(contact_high_ratio, 3),
            "drain": round(drain_high_ratio, 3),
        },
        "boundary_derivative_ratios": boundaries,
    }
    (HERE / "validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
