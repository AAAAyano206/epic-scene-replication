#!/usr/bin/env python3
"""Validate the 64-second Crosshaul final mix against locked picture cues."""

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
        "format=duration:stream=codec_type,codec_name,sample_rate,channels", "-of", "json", str(path),
    ]))


def decode(path: Path) -> np.ndarray:
    raw = sp.check_output([*FFMPEG, "-i", str(path), "-map", "0:a:0", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-"])
    values = np.frombuffer(raw, dtype="<f4")
    return values[: values.size // 2 * 2].reshape(-1, 2).astype(np.float64)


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


def rms_db(audio: np.ndarray) -> float:
    return 20 * math.log10(max(float(np.sqrt(np.mean(audio * audio))), 1.0e-12))


def band_rms_db(audio: np.ndarray, low_hz: float, high_hz: float) -> float:
    mono = audio.mean(axis=1)
    spectrum = np.fft.rfft(mono)
    frequencies = np.fft.rfftfreq(len(mono), 1.0 / RATE)
    selected = spectrum[(frequencies >= low_hz) & (frequencies < high_hz)]
    return 10 * math.log10(max(float(np.mean(np.abs(selected) ** 2)), 1.0e-24))


def window(audio: np.ndarray, start: float, end: float) -> np.ndarray:
    return audio[round(start * RATE):round(end * RATE)]


def modulation_band_share(audio: np.ndarray, start: float, end: float) -> tuple[float, float]:
    mono = window(audio, start, end).mean(axis=1)
    block = round(0.020 * RATE)
    mono = mono[: len(mono) // block * block].reshape(-1, block)
    amplitude = np.sqrt(np.mean(mono * mono, axis=1) + 1.0e-12)
    positions = np.arange(len(amplitude))
    amplitude -= np.polyval(np.polyfit(positions, amplitude, 2), positions)
    spectrum = np.abs(np.fft.rfft(amplitude * np.hanning(len(amplitude)))) ** 2
    frequencies = np.fft.rfftfreq(len(amplitude), 0.020)
    analysis = (frequencies >= 0.5) & (frequencies <= 15.0)
    cyclic = (frequencies >= 2.0) & (frequencies <= 6.0)
    share = float(spectrum[cyclic].sum() / max(float(spectrum[analysis].sum()), 1.0e-12))
    peak = float(frequencies[analysis][np.argmax(spectrum[analysis])])
    return share, peak


def event_by_id(timeline: dict, event_id: str) -> dict:
    return next(event for event in timeline["events"] if event["id"] == event_id)


def main() -> None:
    timeline = json.loads((HERE / "timeline.json").read_text(encoding="utf-8"))
    build = json.loads((HERE / "build.json").read_text(encoding="utf-8"))
    wave_path = HERE / "outputs/mix.wav"
    m4a_path = HERE / "outputs/mix.m4a"
    for path in (wave_path, m4a_path):
        assert path.is_file() and path.stat().st_size > 0, path

    wave_info = probe(wave_path)
    m4a_info = probe(m4a_path)
    wave_stream = next(stream for stream in wave_info["streams"] if stream["codec_type"] == "audio")
    m4a_stream = next(stream for stream in m4a_info["streams"] if stream["codec_type"] == "audio")
    assert wave_stream["codec_name"] == "pcm_s24le"
    assert m4a_stream["codec_name"] == "aac"
    assert wave_stream["sample_rate"] == m4a_stream["sample_rate"] == "48000"
    assert wave_stream["channels"] == m4a_stream["channels"] == 2
    assert abs(float(wave_info["format"]["duration"]) - 64.0) <= 0.001
    assert abs(float(m4a_info["format"]["duration"]) - 64.0) <= 0.025

    integrated, lra, peak = loudness(wave_path)
    assert -16.4 <= integrated <= -15.6, integrated
    assert 5.0 <= lra <= 18.0, lra
    assert peak <= -1.0, peak
    pcm = decode(wave_path)
    vehicle_stem = decode(HERE / "outputs/stem-vehicles.flac")
    score_stem = decode(HERE / "outputs/stem-score.flac")
    assert len(pcm) == 64 * RATE
    assert np.all(np.isfinite(pcm))
    left_rms = float(np.sqrt(np.mean(pcm[:, 0] ** 2)))
    right_rms = float(np.sqrt(np.mean(pcm[:, 1] ** 2)))
    balance = 20 * math.log10(left_rms / right_rms)
    side_rms = float(np.sqrt(np.mean((pcm[:, 0] - pcm[:, 1]) ** 2)))
    correlation = float(np.corrcoef(pcm[:, 0], pcm[:, 1])[0, 1])
    assert left_rms > 0.01 and right_rms > 0.01
    assert -0.75 < balance < 0.75
    assert 0.01 < side_rms < 0.50
    assert correlation < 0.995
    vehicle_cyclic_share, vehicle_envelope_peak = modulation_band_share(vehicle_stem, 5.0, 8.0)
    assert vehicle_cyclic_share <= 0.12, vehicle_cyclic_share
    score_high_to_low = band_rms_db(score_stem, 1_500, 8_000) - band_rms_db(score_stem, 60, 1_200)
    assert score_high_to_low <= -20.0, score_high_to_low

    assert timeline["duration_seconds"] == 64.0
    assert timeline["frame_rate"] == 24 and timeline["total_frames"] == 1536
    assert build["schema"] == "crosshaul-sound-build-v1"
    assert build["dialogue_free"] is True and build["old_audio_reused"] is False
    stats = build["render_stats"]
    assert stats["melody_note_count"] >= 80
    assert stats["tow_contact_count"] >= 100
    assert stats["crash_count"] == 4
    assert stats["barrel_tumble_count"] == 2
    assert stats["rollover_count"] == 1
    assert stats["siren_active_seconds"] <= 10.0
    h3 = build["h3_engine"]
    assert h3 is not None and len(h3["segments"]) == 8
    assert stats["h3_segment_count"] == 8
    assert all(segment["gain_db"] <= -30.0 for segment in h3["segments"])
    assert all(0.0 < segment["lowpass_hz"] <= 1150.0 for segment in h3["segments"])
    cabin_h3 = next(segment for segment in h3["segments"] if segment["timeline_start"] == 18.79)
    assert cabin_h3["duration"] == 2.34
    assert cabin_h3["gain_db"] == -30.0
    assert cabin_h3["lowpass_hz"] == 1100.0

    kinds = {event["kind"] for event in timeline["events"]}
    required_kinds = {
        "engine", "tow_system", "siren", "vault_scrape", "tire_drift", "mass_swing",
        "crash", "underpass", "debris_field", "wet_spray", "vehicle_passby",
        "barrel_tumble", "body_fold", "rollover", "glass_land",
    }
    assert required_kinds.issubset(kinds)

    expected_starts = {
        "rear-wheel-water": 2.58, "tow-clasp-closeup": 4.08,
        "twin-cable-load": 5.67, "rear-police": 7.63,
        "yellow-drift": 21.13, "barrel-tumble-one": 28.25,
        "barrel-tumble-two": 29.15, "police-disperse-tires": 30.38,
        "vault-door-impact": 34.17, "hood-fold": 34.40,
        "first-debris-fall": 36.10, "police-rollover": 37.96,
        "rollover-side-scrape": 38.65, "roof-ground-impact": 40.25,
        "glass-ground-land": 41.60, "front-blockade-sirens": 42.21,
        "underpass-acceleration": 44.60, "second-vault-swing": 51.46,
        "police-head-on-collision": 55.65, "second-chain-collision": 57.71,
        "escape-cable-strain": 57.92,
    }
    for event_id, expected in expected_starts.items():
        assert abs(float(event_by_id(timeline, event_id)["start"]) - expected) < 1.0e-9
    assert event_by_id(timeline, "police-pass-one")["closest"] == 12.05
    assert event_by_id(timeline, "police-pass-two")["closest"] == 13.92

    obsolete_ids = {
        "collision-one", "collision-two", "collision-three", "collision-four",
        "police-side-crash", "police-followup-crash",
    }
    assert obsolete_ids.isdisjoint({event["id"] for event in timeline["events"]})
    crash_starts = [event["start"] for event in timeline["events"] if event["kind"] == "crash"]
    assert crash_starts == [34.17, 40.25, 55.65, 57.71]

    scene_ranges = [
        (0.0, 7.63, "moving-load"),
        (7.63, 21.13, "police-and-cabin"),
        (21.13, 34.17, "drift-and-disperse"),
        (34.17, 42.21, "vault-hit-and-rollover"),
        (42.21, 55.65, "blockade-and-second-swing"),
        (55.65, 64.0, "collisions-and-escape"),
    ]
    scene_rms = {name: round(rms_db(window(pcm, start, end)), 3) for start, end, name in scene_ranges}
    assert max(scene_rms.values()) - min(scene_rms.values()) >= 3.0, scene_rms

    impact_windows = {
        "vault_door": (33.87, 34.12, 34.17, 34.39),
        "roof_ground": (39.95, 40.18, 40.25, 40.48),
        "head_on": (55.36, 55.57, 55.65, 55.89),
        "chain": (57.43, 57.64, 57.71, 57.95),
    }
    impact_contrast = {}
    for name, (pre_start, pre_end, hit_start, hit_end) in impact_windows.items():
        contrast = rms_db(window(pcm, hit_start, hit_end)) - rms_db(window(pcm, pre_start, pre_end))
        impact_contrast[name] = round(contrast, 3)
        assert contrast >= 5.0, (name, contrast)

    cabin = window(pcm, 18.95, 20.98)
    exterior = np.concatenate((window(pcm, 17.55, 18.65), window(pcm, 21.25, 22.35)), axis=0)
    cabin_ratio = band_rms_db(cabin, 3_500, 12_000) - band_rms_db(cabin, 80, 1_100)
    exterior_ratio = band_rms_db(exterior, 3_500, 12_000) - band_rms_db(exterior, 80, 1_100)
    cabin_high_reduction = exterior_ratio - cabin_ratio
    assert cabin_high_reduction >= 4.0, cabin_high_reduction

    tail = window(pcm, 62.0, 64.0)
    collisions = window(pcm, 55.65, 58.2)
    assert rms_db(collisions) - rms_db(tail) >= 3.0

    report = {
        "schema": "crosshaul-sound-validation-v1", "passed": True,
        "duration_seconds": 64.0, "frame_rate": 24, "total_frames": 1536,
        "sample_rate": RATE, "channels": 2, "audio_sample_count": len(pcm),
        "integrated_lufs": integrated, "loudness_range_lu": lra, "true_peak_dbtp": peak,
        "stereo": {
            "left_rms": round(left_rms, 7), "right_rms": round(right_rms, 7),
            "balance_db": round(balance, 4), "side_rms": round(side_rms, 7),
            "correlation": round(correlation, 7),
        },
        "scene_rms_dbfs": scene_rms, "impact_contrast_db": impact_contrast,
        "cabin_high_frequency_reduction_db": round(cabin_high_reduction, 3),
        "vehicle_5_8s_cyclic_2_6hz_share": round(vehicle_cyclic_share, 5),
        "vehicle_5_8s_envelope_peak_hz": round(vehicle_envelope_peak, 3),
        "score_high_to_low_ratio_db": round(score_high_to_low, 3),
        "render_stats": stats, "dialogue_free": True,
        "h3_engine_mixed": True, "h3_segment_count": 8,
        "mix_wav_sha256": sha256(wave_path), "mix_m4a_sha256": sha256(m4a_path),
    }
    (HERE / "validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
