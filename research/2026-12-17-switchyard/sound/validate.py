#!/usr/bin/env python3
"""Validate the Switchyard physics-driven final mix and its provenance."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess as sp

import numpy as np


HERE = Path(__file__).resolve().parent
RATE = 48_000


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
    raw = sp.check_output([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2",
        "-i", str(path), "-map", "0:a:0", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-",
    ])
    values = np.frombuffer(raw, dtype="<f4")
    return values[: values.size // 2 * 2].reshape(-1, 2).astype(np.float64)


def loudness(path: Path) -> tuple[float, float, float]:
    process = sp.run([
        "ffmpeg", "-hide_banner", "-nostdin", "-threads", "2", "-i", str(path),
        "-filter_complex", "ebur128=peak=true", "-f", "null", "-",
    ], check=True, stdout=sp.DEVNULL, stderr=sp.PIPE, text=True)
    integrated = re.findall(r"I:\s*(-?[0-9.]+) LUFS", process.stderr)
    lra = re.findall(r"LRA:\s*([0-9.]+) LU", process.stderr)
    peak = re.findall(r"Peak:\s*(-?[0-9.]+) dBFS", process.stderr)
    if not integrated or not lra or not peak:
        raise AssertionError("EBU R128 summary missing")
    return float(integrated[-1]), float(lra[-1]), float(peak[-1])


def rms_db(audio: np.ndarray) -> float:
    return 20.0 * math.log10(max(float(np.sqrt(np.mean(audio * audio))), 1.0e-12))


def window(audio: np.ndarray, start: float, end: float) -> np.ndarray:
    return audio[round(start * RATE):round(end * RATE)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, default=HERE / "build.json")
    parser.add_argument("--output-dir", type=Path, default=HERE / "outputs")
    parser.add_argument("--validation", type=Path, default=HERE / "validation.json")
    args = parser.parse_args()
    build = json.loads(args.build.read_text(encoding="utf-8"))
    mix = args.output_dir / "mix.wav"
    preview = args.output_dir / "mix.m4a"
    crash = args.output_dir / "crash.wav"
    assert build["schema"] == "switchyard-sound-build-v1"
    assert build["dialogue_free"] is True
    assert build["reference_film_audio_used"] is False
    assert build["duration_seconds"] == 64.0 and build["sample_rate"] == RATE
    assert build["analysis"]["frame_count"] == 7681
    assert build["analysis"]["duration_seconds"] == 64.0
    assert mix.is_file() and preview.is_file() and crash.is_file()
    for name, receipt in build["outputs"].items():
        path = args.output_dir / name
        assert path.stat().st_size == receipt["bytes"], name
        assert sha256(path) == receipt["sha256"], name

    wav_info = probe(mix)
    m4a_info = probe(preview)
    crash_info = probe(crash)
    wav_stream = next(item for item in wav_info["streams"] if item["codec_type"] == "audio")
    m4a_stream = next(item for item in m4a_info["streams"] if item["codec_type"] == "audio")
    crash_stream = next(item for item in crash_info["streams"] if item["codec_type"] == "audio")
    assert wav_stream["codec_name"] == "pcm_s24le"
    assert crash_stream["codec_name"] == "pcm_s24le"
    assert m4a_stream["codec_name"] == "aac"
    assert wav_stream["sample_rate"] == m4a_stream["sample_rate"] == "48000"
    assert crash_stream["sample_rate"] == "48000"
    assert wav_stream["channels"] == m4a_stream["channels"] == 2
    assert abs(float(wav_info["format"]["duration"]) - 64.0) <= 0.001
    assert abs(float(m4a_info["format"]["duration"]) - 64.0) <= 0.03
    crash_seconds = float(build["crash_playback"]["duration_seconds"])
    assert int(build["crash_playback"]["output_frames"]) == 557
    assert abs(crash_seconds - 557 / 24) <= 1.0e-9
    assert abs(float(crash_info["format"]["duration"]) - crash_seconds) <= 1.0 / RATE

    audio = decode(mix)
    assert audio.shape == (64 * RATE, 2)
    assert np.all(np.isfinite(audio))
    integrated, lra, peak = loudness(mix)
    crash_integrated, crash_lra, crash_peak = loudness(crash)
    assert -16.4 <= integrated <= -15.6, integrated
    assert 4.0 <= lra <= 18.0, lra
    assert peak <= -1.0, peak
    assert -26.0 <= crash_integrated <= -10.0, crash_integrated
    assert crash_peak <= -1.0, crash_peak
    left = float(np.sqrt(np.mean(audio[:, 0] ** 2)))
    right = float(np.sqrt(np.mean(audio[:, 1] ** 2)))
    balance = 20.0 * math.log10(left / right)
    correlation = float(np.corrcoef(audio[:, 0], audio[:, 1])[0, 1])
    assert -1.0 <= balance <= 1.0, balance
    assert correlation < 0.995, correlation

    timeline = build["timeline"]
    for event in timeline["events"]:
        start = float(event["start"])
        end = float(event.get("end", start + 0.001))
        assert 0.0 <= start < 64.0, event["id"]
        assert start < end <= 64.001, event["id"]
    for duck in timeline["mix"]["duck_windows"]:
        assert 0.0 <= float(duck["start"]) < float(duck["end"]) <= 64.0
    crash_times = [
        float(item["start"]) for item in timeline["events"]
        if item["kind"] == "crash"
    ]
    previous_crash = -10.0
    for when in crash_times:
        before = window(audio, max(0.0, when - 0.22), max(0.01, when - 0.04))
        after = window(audio, when, min(64.0, when + 0.24))
        if when - previous_crash >= 0.75:
            assert rms_db(after) - rms_db(before) >= 3.0, when
        else:
            # A second impact inside the first one's metal and debris tail cannot
            # be expected to rise 3 dB over that already-loud tail.
            assert rms_db(after) >= -22.0, when
        previous_crash = when
    physics_collisions = build["analysis"]["collision_events"]
    sounded_collisions = build["analysis"]["sounded_collision_events"]
    assert len(physics_collisions) >= 2
    assert len(crash_times) == len(sounded_collisions)
    for sound_time, physical in zip(crash_times, sounded_collisions):
        assert abs(sound_time - float(physical["t"])) <= 1.0e-6
    crash_events = [item for item in timeline["events"] if item["kind"] == "crash"]
    for index, (previous, current) in enumerate(zip(crash_events, crash_events[1:]), start=1):
        previous_physics = sounded_collisions[index - 1]
        current_physics = sounded_collisions[index]
        same_pair = {previous_physics.get("a"), previous_physics.get("b")} == {
            current_physics.get("a"), current_physics.get("b")
        }
        if float(current["start"]) - float(previous["start"]) < 0.35 and same_pair:
            assert current.get("style") == "grind", current
    assert len(build["analysis"]["tension_peak_seconds"]) >= 1
    assert len(build["analysis"]["junction_ranges"]) == 3
    assert build["render_stats"].get("junction_turn_count") == 3
    assert build["render_stats"]["tow_contact_count"] >= 100
    assert build["render_stats"]["melody_note_count"] >= 80
    assert build["render_stats"]["crash_count"] == len(crash_times)
    assert len(build["h3_engine"]) in (0, 7)
    normalized_impacts = build["impact_events"]["normalized"]
    assert len(normalized_impacts) >= 4, len(normalized_impacts)
    for impact in normalized_impacts:
        prefix = f"breakaway-"
        matches = [
            event for event in timeline["events"]
            if event["id"].startswith(prefix) and impact["id"] in event["id"]
        ]
        assert matches, impact["id"]
    vault_hits = []
    for item in physics_collisions:
        participants = {item.get("a"), item.get("b")}
        police = [int(value) for value in participants if value is not None and int(value) >= 3]
        if 2 in participants and police:
            vault_hits.append((float(item["t"]), police[0]))
    consecutive_multi_car = any(
        second_time - first_time <= 2.0 and first_body != second_body
        for index, (first_time, first_body) in enumerate(vault_hits)
        for second_time, second_body in vault_hits[index + 1:]
        if second_time >= first_time
    )
    assert consecutive_multi_car, vault_hits
    rollover_events = [item for item in timeline["events"] if item["kind"] == "rollover_ground"]
    assert len(build["analysis"]["rollover_ranges"]) >= 2
    assert len(rollover_events) >= len(build["analysis"]["rollover_ranges"])
    tail = window(audio, 63.5, 64.0)
    assert -45.0 <= rms_db(tail) <= -8.0
    assert float(np.max(np.abs(tail))) < 1.0

    result = {
        "duration_seconds": 64.0,
        "sample_rate": RATE,
        "channels": 2,
        "integrated_lufs": integrated,
        "lra_lu": lra,
        "peak_dbfs": peak,
        "stereo_balance_db": round(balance, 3),
        "stereo_correlation": round(correlation, 6),
        "physics_collision_count": len(physics_collisions),
        "sounded_collision_count": len(crash_times),
        "tension_cue_count": len(build["analysis"]["tension_peak_seconds"]),
        "breakaway_event_count": len(normalized_impacts),
        "rollover_sound_count": len(rollover_events),
        "mix_sha256": sha256(mix),
        "crash_seconds": crash_seconds,
        "crash_integrated_lufs": crash_integrated,
        "crash_lra_lu": crash_lra,
        "crash_peak_dbfs": crash_peak,
        "crash_sha256": sha256(crash),
    }
    args.validation.parent.mkdir(parents=True, exist_ok=True)
    args.validation.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
