#!/usr/bin/env python3
"""Validate format, duration, loudness, peak, stereo image and cue coverage."""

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
RATE = 48_000
FFMPEG = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2", "-filter_threads", "1"]


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def probe(path: Path) -> dict:
    return json.loads(sp.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,codec_name,sample_rate,channels",
        "-of", "json", str(path),
    ]))


def decode(path: Path) -> np.ndarray:
    raw = sp.check_output([*FFMPEG, "-i", str(path), "-map", "0:a:0", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-"])
    values = np.frombuffer(raw, dtype="<f4")
    return values[: values.size // 2 * 2].reshape(-1, 2)


def loudness(path: Path) -> tuple[float, float, float]:
    result = sp.run([
        "ffmpeg", "-hide_banner", "-nostdin", "-threads", "2", "-i", str(path),
        "-filter_complex", "ebur128=peak=true", "-f", "null", "-",
    ], check=True, stdout=sp.DEVNULL, stderr=sp.PIPE, text=True)
    integrated = re.findall(r"I:\s*(-?[0-9.]+) LUFS", result.stderr)
    lra = re.findall(r"LRA:\s*([0-9.]+) LU", result.stderr)
    peak = re.findall(r"Peak:\s*(-?[0-9.]+) dBFS", result.stderr)
    if not integrated or not lra or not peak:
        raise AssertionError("EBU R128 summary missing")
    return float(integrated[-1]), float(lra[-1]), float(peak[-1])


def main() -> None:
    timeline = json.loads((HERE / "timeline.json").read_text(encoding="utf-8"))
    build = json.loads((HERE / "build.json").read_text(encoding="utf-8"))
    wave_path = HERE / "outputs/mix.wav"
    m4a_path = HERE / "outputs/mix.m4a"
    for path in (wave_path, m4a_path):
        if not path.is_file() or path.stat().st_size == 0:
            raise AssertionError(path)
    wave_info = probe(wave_path)
    m4a_info = probe(m4a_path)
    wave_stream = next(stream for stream in wave_info["streams"] if stream["codec_type"] == "audio")
    m4a_stream = next(stream for stream in m4a_info["streams"] if stream["codec_type"] == "audio")
    assert wave_stream["codec_name"] == "pcm_s24le"
    assert m4a_stream["codec_name"] == "aac"
    assert wave_stream["sample_rate"] == m4a_stream["sample_rate"] == "48000"
    assert wave_stream["channels"] == m4a_stream["channels"] == 2
    expected_duration = float(timeline["duration_seconds"])
    assert abs(float(wave_info["format"]["duration"]) - expected_duration) <= 0.001
    assert abs(float(m4a_info["format"]["duration"]) - expected_duration) <= 0.025

    integrated, lra, peak = loudness(wave_path)
    assert -16.3 <= integrated <= -15.7, integrated
    assert peak <= -1.0, peak
    assert 3.0 <= lra <= 15.0, lra
    pcm = decode(wave_path).astype(np.float64)
    assert expected_duration == 30.0
    assert timeline["frame_rate"] == 24 and timeline["total_frames"] == 720
    assert len(pcm) == 30 * RATE
    assert np.all(np.isfinite(pcm))
    left_rms = float(np.sqrt(np.mean(pcm[:, 0] ** 2)))
    right_rms = float(np.sqrt(np.mean(pcm[:, 1] ** 2)))
    correlation = float(np.corrcoef(pcm[:, 0], pcm[:, 1])[0, 1])
    side_rms = float(np.sqrt(np.mean((pcm[:, 0] - pcm[:, 1]) ** 2)))
    assert left_rms > 0.01 and right_rms > 0.01
    assert 0.01 < side_rms < 0.50
    assert -0.50 < 20 * math.log10(left_rms / right_rms) < 0.50
    assert correlation < 0.995

    forbidden = [event for event in timeline["events"] if "dialog" in event["kind"] or "voice" in event["kind"]]
    assert not forbidden
    assert build["dialogue_free"] is True
    assert build["native_bed"] is None
    assert len(build["events"]) == len(timeline["events"])
    events = {event["id"]: event for event in timeline["events"]}
    assert "truck-emergency-brake" not in events
    horn_events = [event for event in timeline["events"] if event["kind"] == "horn"]
    assert len(horn_events) == 1
    assert abs(float(horn_events[0]["start"]) - 16.958333333) <= 1.0e-9
    assert abs(float(horn_events[0]["end"]) - 18.375) <= 1.0e-9
    exact_frame_events = {
        "safety-strap-release": 79,
        "spool-first-ground-contact": 124,
        "spool-gravel-entry": 544,
        "barrier-main-hit": 565,
    }
    for event_id, frame in exact_frame_events.items():
        assert abs(float(events[event_id]["start"]) - frame / 24) <= 1.0e-9, (event_id, events[event_id]["start"])
    assert timeline["locked_cues"] == {
        "strap_release_frame": 79,
        "spool_first_ground_frame": 124,
        "spool_closeup_first_frame": 151,
        "spool_closeup_last_frame": 196,
        "driver_hand_down_frame": 407,
        "gravel_entry_frame": 544,
        "barrier_impact_frame": 565,
    }
    crossing = events["spool-intersection-crossing"]
    assert abs((float(crossing["start"]) + float(crossing["end"])) * 0.5 - 20.70) <= 1.0e-9
    required_kinds = {"engine", "spool_roll", "seam_flutter", "mass_passby", "tire_brake", "barrel_crash", "dust_tail"}
    assert required_kinds.issubset({event["kind"] for event in timeline["events"]})
    impact_start = float(next(event["start"] for event in timeline["events"] if event["kind"] == "barrel_crash"))
    preimpact = pcm[round((impact_start - 0.13) * RATE):round(impact_start * RATE)]
    impact = pcm[round(impact_start * RATE):round((impact_start + 0.17) * RATE)]
    preimpact_rms = float(np.sqrt(np.mean(preimpact ** 2)))
    impact_rms = float(np.sqrt(np.mean(impact ** 2)))
    impact_contrast_db = 20 * math.log10(impact_rms / max(preimpact_rms, 1.0e-12))
    assert impact_contrast_db >= 10.0, impact_contrast_db

    report = {
        "schema": "runaway-port-sound-validation-v3",
        "passed": True,
        "duration_seconds": float(wave_info["format"]["duration"]),
        "sample_rate": 48000,
        "channels": 2,
        "integrated_lufs": integrated,
        "loudness_range_lu": lra,
        "true_peak_dbtp": peak,
        "stereo": {
            "left_rms": round(left_rms, 7),
            "right_rms": round(right_rms, 7),
            "left_right_balance_db": round(20 * math.log10(left_rms / right_rms), 4),
            "side_rms": round(side_rms, 7),
            "correlation": round(correlation, 7)
        },
        "dialogue_free": True,
        "native_bed_mixed": False,
        "event_count": len(timeline["events"]),
        "locked_frames": timeline["locked_cues"],
        "audio_sample_count": len(pcm),
        "preimpact_contrast_db": round(impact_contrast_db, 3),
        "mix_wav_sha256": sha256(wave_path),
        "mix_m4a_sha256": sha256(m4a_path)
    }
    (HERE / "validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
