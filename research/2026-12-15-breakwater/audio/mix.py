#!/usr/bin/env python3
"""Deterministic score and sound-design renderer for the breakwater pursuit.

The renderer intentionally depends only on Python's standard library, NumPy,
and the local ffmpeg executable.  Timing is entirely data-driven: editorial can
move an event or an RPM point in the JSON file and render a new 48 kHz stereo
mix without touching this program.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
import time
import wave
from pathlib import Path
from typing import Any, Iterable

import numpy as np


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DEFAULT_CONFIG = HERE / "timeline.json"
DEFAULT_RUNTIME = REPO / ".runtime" / "breakwater-audio"
CC0_DIR = REPO / ".runtime" / "impact" / "sound"
SUPPORTED_EVENTS = {
    "gear_shift",
    "wheel_load",
    "tire_squeal",
    "scrape",
    "offset_impact",
    "rollover",
    "bus_impact",
    "glass",
    "debris",
    "horn",
    "escape",
}


def db(value: float) -> float:
    return 10.0 ** (float(value) / 20.0)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def envelope(
    length: int,
    rate: int,
    attack: float = 0.01,
    release: float = 0.2,
    curve: float = 1.0,
) -> np.ndarray:
    result = np.ones(length, dtype=np.float32)
    attack_n = min(length, max(1, round(attack * rate)))
    release_n = min(length, max(1, round(release * rate)))
    result[:attack_n] = np.linspace(0.0, 1.0, attack_n, dtype=np.float32) ** curve
    result[-release_n:] *= np.linspace(1.0, 0.0, release_n, dtype=np.float32) ** curve
    return result


def equal_power_pan(pan: float) -> tuple[float, float]:
    angle = (float(np.clip(pan, -1.0, 1.0)) + 1.0) * math.pi / 4.0
    return math.cos(angle), math.sin(angle)


def add_mono(
    target: np.ndarray,
    mono: np.ndarray,
    start_seconds: float,
    rate: int,
    pan: float = 0.0,
    gain: float = 1.0,
    pan_end: float | None = None,
) -> None:
    start = round(start_seconds * rate)
    if start >= len(target) or start + len(mono) <= 0:
        return
    source_start = max(0, -start)
    target_start = max(0, start)
    count = min(len(mono) - source_start, len(target) - target_start)
    if count <= 0:
        return
    signal = mono[source_start : source_start + count] * float(gain)
    if pan_end is None or abs(pan_end - pan) < 1e-6:
        left, right = equal_power_pan(pan)
        target[target_start : target_start + count, 0] += signal * left
        target[target_start : target_start + count, 1] += signal * right
        return
    positions = np.linspace(pan, pan_end, count, dtype=np.float32)
    angles = (positions + 1.0) * (math.pi / 4.0)
    target[target_start : target_start + count, 0] += signal * np.cos(angles)
    target[target_start : target_start + count, 1] += signal * np.sin(angles)


def add_stereo(
    target: np.ndarray, source: np.ndarray, start_seconds: float, rate: int, gain: float = 1.0
) -> None:
    start = round(start_seconds * rate)
    if start >= len(target) or start + len(source) <= 0:
        return
    source_start = max(0, -start)
    target_start = max(0, start)
    count = min(len(source) - source_start, len(target) - target_start)
    if count > 0:
        target[target_start : target_start + count] += source[
            source_start : source_start + count
        ] * float(gain)


def shaped_noise(rng: np.random.Generator, length: int, kind: str = "bright") -> np.ndarray:
    source = rng.standard_normal(length).astype(np.float32)
    if kind == "bright":
        delayed = np.empty_like(source)
        delayed[0] = 0.0
        delayed[1:] = source[:-1]
        source = source - 0.82 * delayed
    elif kind == "rough":
        delayed = np.empty_like(source)
        delayed[:5] = 0.0
        delayed[5:] = source[:-5]
        source = source - 0.45 * delayed
    elif kind == "dark":
        # A short FIR is fast in NumPy and sufficient for impact/road texture.
        source = np.convolve(source, np.ones(12, dtype=np.float32) / 12.0, mode="same")
    rms = float(np.sqrt(np.mean(source * source, dtype=np.float64)))
    return (source / max(rms, 1e-7)).astype(np.float32)


def chirp(
    duration: float,
    rate: int,
    start_hz: float,
    end_hz: float,
    harmonics: Iterable[tuple[int, float]] = ((1, 1.0),),
    phase_offset: float = 0.0,
) -> np.ndarray:
    length = max(1, round(duration * rate))
    t = np.arange(length, dtype=np.float64) / rate
    slope = (end_hz - start_hz) / max(duration, 1e-6)
    phase = phase_offset + 2.0 * math.pi * (start_hz * t + 0.5 * slope * t * t)
    result = np.zeros(length, dtype=np.float32)
    for harmonic, amount in harmonics:
        result += np.sin(phase * harmonic).astype(np.float32) * amount
    return result


def decode_audio(path: Path, rate: int, channels: int = 2) -> np.ndarray:
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(path),
        "-vn",
        "-ar",
        str(rate),
        "-ac",
        str(channels),
        "-f",
        "f32le",
        "pipe:1",
    ]
    process = subprocess.run(command, check=True, stdout=subprocess.PIPE)
    samples = np.frombuffer(process.stdout, dtype="<f4")
    if len(samples) % channels:
        raise RuntimeError(f"ffmpeg returned malformed audio for {path}")
    return samples.reshape(-1, channels).copy()


def resample_pitch(source: np.ndarray, factor: float) -> np.ndarray:
    """Change speed and pitch together; factor > 1 is longer and lower."""
    if factor <= 0:
        raise ValueError("resample factor must be positive")
    result_length = max(1, round(len(source) * factor))
    positions = np.arange(result_length, dtype=np.float64) / factor
    positions = np.minimum(positions, len(source) - 1.000001)
    lo = positions.astype(np.int64)
    hi = np.minimum(lo + 1, len(source) - 1)
    fraction = (positions - lo).astype(np.float32)[:, None]
    return (source[lo] * (1.0 - fraction) + source[hi] * fraction).astype(np.float32)


def validate_config(config: dict[str, Any]) -> None:
    duration = float(config.get("duration", 0))
    rate = int(config.get("sample_rate", 0))
    if not 0.5 <= duration <= 600.0:
        raise ValueError("duration must be between 0.5 and 600 seconds")
    if rate != 48_000:
        raise ValueError("sample_rate must be 48000 for the delivery contract")
    for index, track in enumerate(config.get("rpm_tracks", [])):
        points = track.get("points", [])
        if len(points) < 2:
            raise ValueError(f"rpm_tracks[{index}] requires at least two points")
        times = [float(point[0]) for point in points]
        if times != sorted(times) or times[0] < 0 or times[-1] > duration:
            raise ValueError(f"rpm_tracks[{index}] points must be ordered and in range")
        if any(float(point[1]) < 0 or float(point[1]) > 12_000 for point in points):
            raise ValueError(f"rpm_tracks[{index}] contains an invalid RPM")
    for index, event in enumerate(config.get("events", [])):
        event_type = str(event.get("type", ""))
        when = float(event.get("time", -1))
        if event_type not in SUPPORTED_EVENTS:
            raise ValueError(f"events[{index}] has unsupported type {event_type!r}")
        if not 0 <= when <= duration:
            raise ValueError(f"events[{index}] time is outside the program")
        if not 0 <= float(event.get("intensity", 1.0)) <= 2.0:
            raise ValueError(f"events[{index}] intensity must be between 0 and 2")
        if not -1 <= float(event.get("pan", 0.0)) <= 1:
            raise ValueError(f"events[{index}] pan must be between -1 and 1")
    last_end = 0.0
    for index, section in enumerate(config.get("score_sections", [])):
        start, end = float(section["start"]), float(section["end"])
        if start < last_end or start < 0 or end <= start or end > duration:
            raise ValueError(f"score_sections[{index}] is overlapping or out of range")
        last_end = end
    slow = config.get("slow_motion", {})
    if slow:
        slow_duration = float(slow.get("duration", 0))
        impact_time = float(slow.get("impact_time", -1))
        source_time = float(slow.get("source_event_time", -1))
        if not 1 <= slow_duration <= 120 or not 0 <= impact_time <= slow_duration:
            raise ValueError("slow_motion duration/impact_time is invalid")
        if not 0 <= source_time <= duration:
            raise ValueError("slow_motion source_event_time is outside the main program")


def resolve_optional_source(
    config: dict[str, Any], config_path: Path, override: Path | None
) -> Path | None:
    if override is not None:
        if not override.is_file():
            raise FileNotFoundError(override)
        return override.resolve()
    value = config.get("source_wav")
    if not value:
        return None
    candidate = Path(str(value))
    if not candidate.is_absolute():
        candidate = config_path.parent / candidate
    # A configured but not-yet-delivered source is deliberately optional.
    return candidate.resolve() if candidate.is_file() else None


def render_ambience_score(
    config: dict[str, Any], frames: int, rate: int, rng: np.random.Generator
) -> np.ndarray:
    target = np.zeros((frames, 2), dtype=np.float32)
    duration = frames / rate

    # Wet harbor air: decorrelated rain, gust modulation, distant industrial bed.
    rain = shaped_noise(rng, frames, "bright")
    control = rng.uniform(0.35, 1.0, max(2, round(duration * 3))).astype(np.float32)
    modulation = np.interp(
        np.arange(frames, dtype=np.float64),
        np.linspace(0, frames - 1, len(control)),
        control,
    ).astype(np.float32)
    target[:, 0] += rain * modulation * 0.011
    target[:, 1] += np.roll(rain, 173) * modulation * 0.010
    del rain, modulation, control

    low_t = np.arange(frames, dtype=np.float64) / rate
    industrial = (
        np.sin(2 * math.pi * 42.0 * low_t) + 0.34 * np.sin(2 * math.pi * 67.3 * low_t + 1.4)
    ).astype(np.float32)
    industrial *= (0.006 + 0.002 * np.sin(2 * math.pi * 0.035 * low_t)).astype(np.float32)
    target[:, 0] += industrial * 0.9
    target[:, 1] += industrial
    del industrial, low_t

    # Fully original five-note cell, arranged as low strings, drums and brass.
    motif = [38, 41, 36, 39, 33]
    for section_index, section in enumerate(config.get("score_sections", [])):
        start = float(section["start"])
        end = float(section["end"])
        intensity = float(section.get("intensity", 0.5))
        bpm = float(section.get("bpm", 86))
        beat = 60.0 / bpm
        step = beat / 2.0
        note_index = 0
        when = start
        while when < end - 0.02:
            midi = motif[(note_index + section_index) % len(motif)]
            frequency = 440.0 * 2.0 ** ((midi - 69) / 12.0)
            note_duration = min(step * 1.55, end - when)
            note = chirp(
                note_duration,
                rate,
                frequency,
                frequency * 0.997,
                ((1, 1.0), (2, 0.31), (3, 0.13), (5, 0.05)),
            )
            note *= envelope(len(note), rate, 0.009, min(0.36, note_duration * 0.62), 1.4)
            note *= 0.030 + 0.065 * intensity
            add_mono(target, note, when, rate, -0.22 if note_index % 2 else 0.18)
            if note_index % 2 == 0:
                kick_duration = min(0.7, end - when)
                kick = chirp(kick_duration, rate, 79, 37, ((1, 1.0), (2, 0.18)))
                kick *= np.exp(-np.arange(len(kick), dtype=np.float32) / (rate * 0.17))
                add_mono(target, kick, when, rate, 0.0, 0.10 + 0.16 * intensity)
            if intensity > 0.62 and note_index % 4 == 3:
                tom = chirp(0.52, rate, 116, 54, ((1, 1), (2, 0.18)))
                tom *= envelope(len(tom), rate, 0.004, 0.38, 1.7)
                tom += (
                    shaped_noise(rng, len(tom), "dark")
                    * envelope(len(tom), rate, 0.001, 0.14, 2.0)
                    * 0.22
                )
                add_mono(target, tom, when, rate, (-0.34, 0.34)[note_index % 2], 0.12)
            note_index += 1
            when += step

        # Bowed tension is harmonically related, slowly moving, not a single tone.
        section_length = round((end - start) * rate)
        if section_length > 0:
            t = np.arange(section_length, dtype=np.float64) / rate
            root = 36.7
            bowed = np.zeros(section_length, dtype=np.float32)
            vibrato = 0.20 * np.sin(2 * math.pi * 0.19 * t)
            phase = 2 * math.pi * (root * t + vibrato)
            for harmonic, amount in ((1, 0.5), (2, 0.22), (3, 0.17), (5, 0.08), (7, 0.04)):
                bowed += np.sin(phase * harmonic + section_index * 0.3).astype(np.float32) * amount
            bowed *= envelope(section_length, rate, min(1.2, (end - start) / 3), 1.0)
            bowed *= 0.008 + intensity * 0.023
            add_mono(target, bowed, start, rate, -0.12, 1.0, 0.12)

    # Harbor foghorns, kept distant and irregular.
    for when, pan in ((8.4, -0.72), (31.7, 0.64), (51.2, -0.45)):
        if when >= duration:
            continue
        horn = chirp(2.7, rate, 74.0, 72.5, ((1, 1.0), (2, 0.19), (3, 0.07)))
        horn *= envelope(len(horn), rate, 0.38, 0.65, 1.3)
        add_mono(target, horn, when, rate, pan, 0.016)
    return target


def render_engine_track(
    target: np.ndarray,
    track: dict[str, Any],
    rate: int,
    rng: np.random.Generator,
) -> None:
    points = [(float(x), float(y)) for x, y in track["points"]]
    pan = float(track.get("pan", 0.0))
    pan_end = float(track.get("pan_end", pan))
    track_gain = db(float(track.get("gain_db", -12.0)))
    engine_type = str(track.get("engine", "v8"))
    firing = {"v8": 4.0, "i6": 3.0, "i4": 2.0, "diesel": 3.0}.get(engine_type, 4.0)
    harmonics = {
        "v8": ((1, 0.82), (2, 0.35), (3, 0.23), (4, 0.11), (6, 0.06)),
        "i6": ((1, 0.72), (2, 0.28), (3, 0.17), (5, 0.08)),
        "i4": ((1, 0.68), (2, 0.23), (4, 0.10)),
        "diesel": ((1, 0.85), (2, 0.31), (3, 0.18), (5, 0.08)),
    }.get(engine_type, ((1, 1.0), (2, 0.3)))
    total_span = max(points[-1][0] - points[0][0], 0.001)
    phase_offset = 0.0
    for index, ((start, rpm0), (end, rpm1)) in enumerate(zip(points, points[1:])):
        segment_duration = end - start
        if segment_duration <= 0:
            continue
        f0, f1 = rpm0 / 60.0 * firing, rpm1 / 60.0 * firing
        motor = chirp(segment_duration, rate, f0, f1, harmonics, phase_offset)
        phase_offset = float(
            (phase_offset + 2 * math.pi * (f0 * segment_duration + 0.5 * (f1 - f0) * segment_duration))
            % (2 * math.pi)
        )
        throttle = np.linspace(rpm0, rpm1, len(motor), dtype=np.float32)
        throttle = np.clip((throttle - 650.0) / 5200.0, 0.05, 1.0)
        motor *= (0.40 + throttle * 0.60) * envelope(len(motor), rate, 0.012, 0.015)
        combustion = shaped_noise(rng, len(motor), "rough")
        combustion *= 0.025 + 0.045 * throttle
        motor += combustion
        progress0 = (start - points[0][0]) / total_span
        progress1 = (end - points[0][0]) / total_span
        segment_pan0 = pan + (pan_end - pan) * progress0
        segment_pan1 = pan + (pan_end - pan) * progress1
        add_mono(target, motor, start, rate, segment_pan0, track_gain, segment_pan1)


def impact_core(
    rate: int, rng: np.random.Generator, intensity: float, duration: float = 3.8
) -> np.ndarray:
    length = max(1, round(duration * rate))
    t = np.arange(length, dtype=np.float32) / rate
    sub = chirp(duration, rate, 59.0, 25.0, ((1, 1.0), (2, 0.16)))
    sub *= np.exp(-t / 0.58)
    metal = shaped_noise(rng, length, "rough")
    metal *= np.exp(-t / 0.82) * (0.35 + 0.65 * np.square(np.sin(2 * math.pi * 33 * t)))
    body = (
        np.sin(2 * math.pi * 118 * t + 4.2 * np.sin(2 * math.pi * 7.1 * t))
        + 0.42 * np.sin(2 * math.pi * 173 * t)
    ).astype(np.float32)
    body *= np.exp(-t / 0.44)
    result = sub * 0.76 + metal * 0.25 + body * 0.21
    return result.astype(np.float32) * intensity


def tyre_sound(rate: int, rng: np.random.Generator, duration: float, intensity: float) -> np.ndarray:
    length = max(1, round(duration * rate))
    t = np.arange(length, dtype=np.float32) / rate
    centre = 715.0 + 92.0 * np.sin(2 * math.pi * 0.55 * t) + 31.0 * np.sin(2 * math.pi * 7.3 * t)
    phase = 2 * math.pi * np.cumsum(centre, dtype=np.float64) / rate
    rubber = (np.sin(phase) + 0.28 * np.sin(phase * 1.97)).astype(np.float32)
    rubber *= 0.54
    rubber += shaped_noise(rng, length, "bright") * 0.58
    rubber *= envelope(length, rate, 0.08, min(0.32, duration / 3), 1.4)
    return rubber * 0.016 * intensity


def render_event(
    target: np.ndarray,
    event: dict[str, Any],
    rate: int,
    rng: np.random.Generator,
    crash_sample: np.ndarray,
) -> None:
    when = float(event["time"])
    kind = str(event["type"])
    intensity = float(event.get("intensity", 1.0))
    pan = float(event.get("pan", 0.0))
    duration = float(event.get("duration", 1.0))

    if kind == "gear_shift":
        clunk = impact_core(rate, rng, 0.26 * intensity, 0.28)
        add_mono(target, clunk, when, rate, pan, 0.34)
        puff = shaped_noise(rng, round(0.34 * rate), "dark")
        puff *= envelope(len(puff), rate, 0.003, 0.28, 2.2)
        add_mono(target, puff, when + 0.05, rate, pan, 0.04 * intensity)
    elif kind == "wheel_load":
        thump = chirp(0.42, rate, 84, 39, ((1, 1), (2, 0.18)))
        thump *= envelope(len(thump), rate, 0.004, 0.30, 1.8)
        spray = shaped_noise(rng, round(max(duration, 0.6) * rate), "bright")
        spray *= envelope(len(spray), rate, 0.03, 0.25)
        add_mono(target, thump, when, rate, pan, 0.20 * intensity)
        add_mono(target, spray, when - 0.10, rate, pan, 0.035 * intensity, -pan * 0.4)
    elif kind == "tire_squeal":
        add_mono(target, tyre_sound(rate, rng, duration, intensity), when, rate, pan, 1.0, -pan)
    elif kind == "scrape":
        length = round(duration * rate)
        t = np.arange(length, dtype=np.float32) / rate
        scrape = shaped_noise(rng, length, "bright")
        scrape *= 0.22 + 0.78 * np.square(np.sin(2 * math.pi * (18 + 5 * t) * t))
        scrape *= envelope(length, rate, 0.015, min(0.25, duration / 3))
        add_mono(target, scrape, when, rate, pan, 0.032 * intensity, -pan * 0.7)
    elif kind in {"offset_impact", "bus_impact"}:
        bus = kind == "bus_impact"
        core = impact_core(rate, rng, intensity * (1.16 if bus else 1.0), 4.3 if bus else 3.8)
        add_mono(target, core, when, rate, pan, 0.46 if bus else 0.40, -pan * 0.35)
        sample_factor = 1.28 if bus else 1.02
        sample = resample_pitch(crash_sample, sample_factor)
        add_stereo(target, sample, when, rate, (0.34 if bus else 0.29) * intensity)
        # Chassis echoes create size while preserving a dry first transient.
        add_mono(target, core[: round(1.4 * rate)], when + 0.096, rate, -pan, 0.085)
        add_mono(target, core[: round(1.0 * rate)], when + 0.214, rate, pan * 0.4, 0.045)
    elif kind == "rollover":
        count = max(3, round(duration / 0.55))
        for index in range(count):
            hit = impact_core(rate, rng, intensity * (0.80**index), 1.45)
            hit_pan = float(np.clip(pan + (-1) ** index * 0.24, -1, 1))
            add_mono(target, hit, when + index * duration / count, rate, hit_pan, 0.30)
        scrape_event = dict(event, type="scrape", duration=duration, intensity=intensity * 0.8)
        render_event(target, scrape_event, rate, rng, crash_sample)
    elif kind == "glass":
        length = round(max(duration, 0.8) * rate)
        glass = shaped_noise(rng, length, "bright")
        t = np.arange(length, dtype=np.float32) / rate
        glass *= np.exp(-t / max(duration * 0.32, 0.15))
        glass *= 0.040
        add_mono(target, glass, when, rate, pan, intensity, -pan)
        for index in range(max(8, round(16 * intensity))):
            shard_duration = rng.uniform(0.025, 0.12)
            frequency = rng.uniform(1900, 6100)
            shard = chirp(shard_duration, rate, frequency, frequency * rng.uniform(0.72, 1.2))
            shard *= envelope(len(shard), rate, 0.001, shard_duration * 0.8, 1.8)
            add_mono(
                target,
                shard,
                when + rng.uniform(0.0, max(duration, 0.5)),
                rate,
                rng.uniform(-1, 1),
                0.005 * intensity,
            )
    elif kind == "debris":
        for index in range(max(3, round(8 * intensity))):
            tick = impact_core(rate, rng, rng.uniform(0.04, 0.12), rng.uniform(0.08, 0.25))
            add_mono(
                target,
                tick,
                when + rng.uniform(0, max(duration, 0.2)),
                rate,
                rng.uniform(-1, 1),
                0.5,
            )
    elif kind == "horn":
        length = max(1, round(duration * rate))
        t = np.arange(length, dtype=np.float64) / rate
        horn = (
            np.sin(2 * math.pi * 146.8 * t)
            + 0.74 * np.sin(2 * math.pi * 185.0 * t)
            + 0.19 * np.sin(2 * math.pi * 293.6 * t)
        ).astype(np.float32)
        horn *= envelope(length, rate, 0.06, 0.12)
        add_mono(target, horn, when, rate, pan, 0.075 * intensity)
    elif kind == "escape":
        whoosh = shaped_noise(rng, round(max(duration, 1.0) * rate), "bright")
        whoosh *= envelope(len(whoosh), rate, 0.12, 0.42)
        add_mono(target, whoosh, when, rate, pan, 0.035 * intensity, -pan)


def add_recorded_rev(
    target: np.ndarray,
    sample: np.ndarray,
    rate: int,
    placements: list[dict[str, Any]],
) -> None:
    mono = sample.mean(axis=1).astype(np.float32)
    peak = float(np.max(np.abs(mono)))
    if peak > 1e-6:
        mono /= peak
    for placement in placements:
        factor = float(placement.get("pitch_factor", 1.0))
        rendered = resample_pitch(mono[:, None], factor)[:, 0]
        fade = envelope(len(rendered), rate, 0.18, 0.32)
        add_mono(
            target,
            rendered * fade,
            float(placement["time"]),
            rate,
            float(placement.get("pan", 0.0)),
            db(float(placement.get("gain_db", -20.0))),
            float(placement.get("pan_end", placement.get("pan", 0.0))),
        )


def apply_source_duck(source: np.ndarray, config: dict[str, Any], rate: int) -> None:
    gain = np.ones(len(source), dtype=np.float32)
    for event in config.get("events", []):
        if event["type"] not in {"offset_impact", "bus_impact", "rollover"}:
            continue
        centre = round(float(event["time"]) * rate)
        before, after = round(0.16 * rate), round(1.25 * rate)
        start, end = max(0, centre - before), min(len(gain), centre + after)
        if end <= start:
            continue
        left = min(before, centre - start)
        right = end - (start + left)
        if left:
            gain[start : start + left] = np.minimum(
                gain[start : start + left], np.linspace(1.0, 0.45, left, dtype=np.float32)
            )
        if right:
            gain[start + left : end] = np.minimum(
                gain[start + left : end], np.linspace(0.45, 1.0, right, dtype=np.float32)
            )
    source *= gain[:, None]


def master(mix: np.ndarray, target_rms_db: float = -18.0, peak_db: float = -1.2) -> dict[str, float]:
    mix -= np.mean(mix, axis=0, dtype=np.float64).astype(np.float32)
    rms_before = float(np.sqrt(np.mean(mix * mix, dtype=np.float64)))
    desired = db(target_rms_db)
    gain = desired / max(rms_before, 1e-9)
    peak_before = float(np.max(np.abs(mix)))
    ceiling = db(peak_db)
    gain = min(gain, ceiling / max(peak_before, 1e-9))
    mix *= gain
    # A very soft safety knee only affects rare summing spikes.
    threshold = ceiling * 0.88
    absolute = np.abs(mix)
    over = absolute > threshold
    if np.any(over):
        span = max(ceiling - threshold, 1e-6)
        compressed = threshold + span * np.tanh((absolute[over] - threshold) / span)
        mix[over] = np.sign(mix[over]) * compressed
    peak_after = float(np.max(np.abs(mix)))
    rms_after = float(np.sqrt(np.mean(mix * mix, dtype=np.float64)))
    return {
        "gain_db": round(20 * math.log10(max(gain, 1e-12)), 3),
        "peak_dbfs": round(20 * math.log10(max(peak_after, 1e-12)), 3),
        "rms_dbfs": round(20 * math.log10(max(rms_after, 1e-12)), 3),
    }


def write_pcm24(path: Path, audio: np.ndarray, rate: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    scale = (1 << 23) - 1
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(2)
        stream.setsampwidth(3)
        stream.setframerate(rate)
        for start in range(0, len(audio), 65_536):
            block = np.clip(audio[start : start + 65_536], -1.0, 1.0)
            values = np.rint(block * scale).astype("<i4").reshape(-1)
            packed = np.empty((len(values), 3), dtype=np.uint8)
            packed[:, 0] = values & 0xFF
            packed[:, 1] = (values >> 8) & 0xFF
            packed[:, 2] = (values >> 16) & 0xFF
            stream.writeframesraw(packed.tobytes())


def measure_loudness(path: Path) -> dict[str, float | None]:
    command = [
        "ffmpeg",
        "-hide_banner",
        "-nostats",
        "-i",
        str(path),
        "-filter_complex",
        "ebur128=peak=true",
        "-f",
        "null",
        "-",
    ]
    result = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    text = result.stderr

    def last(pattern: str) -> float | None:
        matches = re.findall(pattern, text)
        return float(matches[-1]) if matches else None

    return {
        "integrated_lufs": last(r"I:\s+(-?[0-9.]+) LUFS"),
        "loudness_range_lu": last(r"LRA:\s+(-?[0-9.]+) LU"),
        "true_peak_dbtp": last(r"Peak:\s+(-?[0-9.]+) dBFS"),
    }


def render_slow_motion(
    config: dict[str, Any],
    rate: int,
    rng: np.random.Generator,
    crash_sample: np.ndarray,
) -> np.ndarray:
    settings = config["slow_motion"]
    duration = float(settings["duration"])
    impact_time = float(settings["impact_time"])
    source_event_time = float(settings["source_event_time"])
    stretch = float(settings.get("stretch", 3.0))
    target = np.zeros((round(duration * rate), 2), dtype=np.float32)
    impact_events = [
        event for event in config.get("events", []) if event["type"] in {"offset_impact", "bus_impact"}
    ]
    if not impact_events:
        raise ValueError("slow motion requires an offset_impact or bus_impact event")
    source_event = min(impact_events, key=lambda event: abs(float(event["time"]) - source_event_time))
    if abs(float(source_event["time"]) - source_event_time) > 0.25:
        raise ValueError("slow_motion source_event_time must identify an impact event")
    source_intensity = float(source_event.get("intensity", 1.0))
    source_pan = float(source_event.get("pan", 0.0))
    source_is_bus = source_event["type"] == "bus_impact"

    # Pre-impact tyre stress and sucked-out low air make the transient readable.
    tyre_duration = min(max(impact_time - 0.35, 0.5), 3.8)
    tyre = tyre_sound(rate, rng, tyre_duration, 0.10)
    add_mono(
        target,
        tyre,
        impact_time - tyre_duration,
        rate,
        float(np.clip(source_pan - 0.2, -1, 1)),
        0.68,
        float(np.clip(-source_pan + 0.2, -1, 1)),
    )
    low_air = shaped_noise(rng, round(max(impact_time, 0.5) * rate), "dark")
    low_air *= np.linspace(0.16, 0.0, len(low_air), dtype=np.float32)
    add_mono(target, low_air, 0.0, rate, 0.0, 0.13)

    stretched = resample_pitch(crash_sample, stretch * (1.12 if source_is_bus else 1.0))
    stretched *= envelope(len(stretched), rate, 0.004, min(1.8, len(stretched) / rate / 3))[:, None]
    add_stereo(target, stretched, impact_time, rate, 0.29 * source_intensity)
    core = impact_core(
        rate,
        rng,
        source_intensity * (1.1 if source_is_bus else 1.0),
        min(7.0, duration - impact_time + 0.3),
    )
    core = resample_pitch(core[:, None], max(1.2, stretch * 0.62))[:, 0]
    add_mono(target, core, impact_time, rate, source_pan, 0.48, -source_pan * 0.7)

    # Long structural tear, then discrete tempered-glass and debris arrivals.
    tear_duration = min(5.2, max(0.8, duration - impact_time - 0.2))
    tear_event = {
        "time": impact_time + 0.18,
        "type": "scrape",
        "duration": tear_duration,
        "intensity": 0.9,
        "pan": -0.45,
    }
    render_event(target, tear_event, rate, rng, crash_sample)
    glass_event = {
        "time": impact_time + 0.52,
        "type": "glass",
        "duration": min(3.8, max(0.8, duration - impact_time - 0.5)),
        "intensity": 0.82,
        "pan": 0.38,
    }
    render_event(target, glass_event, rate, rng, crash_sample)
    debris_event = {
        "time": impact_time + 1.25,
        "type": "debris",
        "duration": min(4.5, max(0.4, duration - impact_time - 1.3)),
        "intensity": 0.9,
        "pan": 0.1,
    }
    render_event(target, debris_event, rate, rng, crash_sample)

    # The corner scrapes first, then the roof carries the vehicle weight.
    for frame, pan, level in [(118, 0.25, 0.65), (197, 0.15, 0.93), (220, -0.08, 0.38)]:
        if frame / 24 < duration:
            hit = impact_core(rate, rng, level, 1.8)
            add_mono(target, hit, frame / 24, rate, pan, 0.39)
    # Sparse original low-string aftermath.
    for offset, midi in ((0.0, 29), (1.6, 32), (3.4, 28)):
        start = impact_time + 0.8 + offset
        if start >= duration:
            continue
        note_duration = min(3.2, duration - start)
        frequency = 440 * 2 ** ((midi - 69) / 12)
        note = chirp(note_duration, rate, frequency, frequency * 0.985, ((1, 1), (2, 0.3), (3, 0.11)))
        note *= envelope(len(note), rate, 0.45, 1.0)
        add_mono(target, note, start, rate, (-0.2, 0.2)[midi % 2], 0.035)
    return target


def output_record(
    path: Path, audio: np.ndarray, rate: int, mastering: dict[str, float]
) -> dict[str, Any]:
    return {
        "path": str(path.relative_to(REPO)),
        "sha256": sha256(path),
        "bytes": path.stat().st_size,
        "sample_rate": rate,
        "channels": 2,
        "sample_format": "signed 24-bit little-endian PCM",
        "frames": len(audio),
        "duration_seconds": len(audio) / rate,
        "mastering": mastering,
        "loudness": measure_loudness(path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--source", type=Path, help="optional final-cut 48 kHz source WAV")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--no-stems", action="store_true")
    args = parser.parse_args()

    config_path = args.config.resolve()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    validate_config(config)
    source_path = resolve_optional_source(config, config_path, args.source)
    if args.validate_only:
        print(f"valid: {config_path}")
        print(f"source: {source_path if source_path else 'none (optional)'}")
        return 0

    started = time.monotonic()
    rate = int(config["sample_rate"])
    frames = round(float(config["duration"]) * rate)
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    crash_path, rev_path = CC0_DIR / "crash.mp3", CC0_DIR / "rev.mp3"
    if not crash_path.is_file() or not rev_path.is_file():
        raise FileNotFoundError("the two locally documented CC0 recordings are required")
    crash_sample = decode_audio(crash_path, rate, 2)
    rev_sample = decode_audio(rev_path, rate, 2)

    seed = int(config.get("seed", 261215))
    score = render_ambience_score(config, frames, rate, np.random.default_rng(seed))
    effects = np.zeros((frames, 2), dtype=np.float32)
    effects_rng = np.random.default_rng(seed + 1)
    for track in config.get("rpm_tracks", []):
        render_engine_track(effects, track, rate, effects_rng)
    add_recorded_rev(effects, rev_sample, rate, config.get("recorded_rev_placements", []))
    for event in config.get("events", []):
        render_event(effects, event, rate, effects_rng, crash_sample)

    mix = score * 1.15 + effects
    source_record: dict[str, Any] | None = None
    if source_path is not None:
        source = decode_audio(source_path, rate, 2)
        if len(source) < frames:
            source = np.pad(source, ((0, frames - len(source)), (0, 0)))
        source = source[:frames]
        apply_source_duck(source, config, rate)
        source_gain = db(float(config.get("source_gain_db", -8.0)))
        mix += source * source_gain
        source_record = {
            "path": str(source_path.relative_to(REPO))
            if source_path.is_relative_to(REPO)
            else source_path.name,
            "sha256": sha256(source_path),
            "gain_db": float(config.get("source_gain_db", -8.0)),
        }
        del source

    output_names = config.get("outputs", {})
    main_path = output_dir / str(output_names.get("main", "breakwater-mix.wav"))
    score_path = output_dir / str(output_names.get("score_stem", "breakwater-score.wav"))
    effects_path = output_dir / str(output_names.get("effects_stem", "breakwater-effects.wav"))
    slow_path = output_dir / str(output_names.get("slow_motion", "breakwater-collision-slow.wav"))
    receipt_path = output_dir / str(output_names.get("receipt", "audio-receipt.json"))

    main_master = master(mix, -18.0, -1.1)
    write_pcm24(main_path, mix, rate)
    outputs: dict[str, Any] = {"main": output_record(main_path, mix, rate, main_master)}
    if not args.no_stems:
        score_master = master(score, -23.0, -2.5)
        effects_master = master(effects, -20.0, -2.0)
        write_pcm24(score_path, score, rate)
        write_pcm24(effects_path, effects, rate)
        outputs["score_stem"] = output_record(score_path, score, rate, score_master)
        outputs["effects_stem"] = output_record(effects_path, effects, rate, effects_master)

    slow = render_slow_motion(config, rate, np.random.default_rng(seed + 2), crash_sample)
    slow_master = master(slow, -19.0, -1.1)
    write_pcm24(slow_path, slow, rate)
    outputs["slow_motion"] = output_record(slow_path, slow, rate, slow_master)

    receipt = {
        "config": {
            "path": str(config_path.relative_to(REPO))
            if config_path.is_relative_to(REPO)
            else str(config_path),
            "sha256": sha256(config_path),
            "duration_seconds": float(config["duration"]),
            "event_count": len(config.get("events", [])),
            "rpm_track_count": len(config.get("rpm_tracks", [])),
            "seed": seed,
        },
        "source_audio": source_record,
        "assets": [
            {
                "path": str(crash_path.relative_to(REPO)),
                "sha256": sha256(crash_path),
                "license": "CC0 1.0",
                "source": "Freesound 237375, Car Crash, squareal",
            },
            {
                "path": str(rev_path.relative_to(REPO)),
                "sha256": sha256(rev_path),
                "license": "CC0 1.0",
                "source": "Freesound 678961, Car Go Fast!, Beetlemuse",
            },
        ],
        "score": {
            "origin": "deterministic procedural composition in mix.py",
            "dialogue_or_vocal": False,
            "preexisting_music": False,
        },
        "outputs": outputs,
        "render_seconds": round(time.monotonic() - started, 3),
        "limitations": [
            "Stereo editorial mix; not an object-based theatrical Atmos master.",
            "CC0 files are compressed web previews, layered beneath original synthesis.",
            "Event times follow the locked edit, at 24 fps.",
        ],
    }
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (FileNotFoundError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(2)
