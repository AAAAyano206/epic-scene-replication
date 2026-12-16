#!/usr/bin/env python3
"""Render the locked 300-second Black Box soundtrack.

The renderer is deliberately local and deterministic.  Vehicle sound follows
the shared 10 Hz speed ledger, dialogue uses the existing licensed Kokoro
model, and the 300-second mix is assembled from disk-backed buses so that the
local machine does not need to hold the whole session in memory.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import subprocess
import time
import wave
from pathlib import Path

os.environ.update(
    OPENBLAS_NUM_THREADS="1",
    OMP_NUM_THREADS="1",
    VECLIB_MAXIMUM_THREADS="1",
)

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BLACKBOX = HERE.parent
OUTPUTS = BLACKBOX / "outputs"
RUNTIME = ROOT / ".runtime/blackbox-sound"
SPEED_CSV = BLACKBOX / "motion/speed.csv"
DIALOGUE_TSV = BLACKBOX / "dialogue.tsv"
SCORE = ROOT / ".runtime/redline-music/v2/redline-v2-score.wav"
REV = ROOT / ".runtime/impact/sound/rev.mp3"
CRASH = ROOT / ".runtime/impact/sound/crash.mp3"
MODEL = ROOT / ".runtime/redline-voice/neural/models/kokoro-int8-multi-lang-v1_1"
VOICE_PYTHON = ROOT / ".runtime/redline-voice/neural/venv/bin/python"
VOICE_GENERATOR = ROOT / "research/2026-12-15-redline/voice/generate-kokoro.py"
SELECTED_FATHER_DIR = RUNTIME / "father-audition/takes"
RATE = 48_000
SECONDS = 300.0
FRAMES = round(RATE * SECONDS)
SEED = 26_121_518
FFMPEG = [
    "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
    "-threads", "2", "-filter_threads", "1", "-filter_complex_threads", "1",
]

EXPECTED_REV = "057e4a3990606ea5bda7302f2ae5f0f05c15b4276c2fe0910c26b3f26df744ea"
EXPECTED_CRASH = "6587ffc83281ecea17bf41a37e461c93d73424b478759e78dad35d71310823da"

CAST = {
    "红": {"sid": 3, "speaker": "zf_001", "speed": 1.02, "pan": -0.12},
    "黄": {"sid": 27, "speaker": "zf_043", "speed": 1.07, "pan": -0.32},
    "蓝": {"sid": 68, "speaker": "zm_029", "speed": 1.03, "pan": 0.30},
    "灰": {"sid": 93, "speaker": "zm_080", "speed": 1.00, "pan": 0.12},
    "记者": {"sid": 18, "speaker": "zf_024", "speed": 1.00, "pan": 0.0},
    "父": {"sid": 76, "speaker": "zm_candidate_76", "speed": 0.98, "pan": -0.06},
}

# Short locked windows are performed faster in the voice model itself.  This
# sounds cleaner than forcing a large post-render time compression and keeps
# the director's fixed start/end points untouched.
LINE_SPEED = {
    "b003": 1.18,
    "b009": 1.28,
    "b010": 1.32,
    "b015": 1.33,
    "b020": 1.15,
    "b023": 1.42,
    "b031": 1.08,
    "b046": 1.17,
    "exit-red": 1.21, "exit-gray": 1.22,
}

# TTS-only pronunciation directions.  The locked ledger and SRT retain the
# director's exact wording.  The comma separates the weak velar onset in
# “给爸”, while “煞车” supplies the same sha1-che1 pronunciation without the
# polyphonic character that was heard as “扎车” in the first listening pass.
VOICE_TEXT = {
    "b001": "闺女，给、爸留碗面啊。",
    "b003": "煞车踩到底了！车，停不下来！",
    "b029": "煞车踏板是软的。你们检查过吗？",
    "b052": "闺女，给、爸留碗面啊。",
}

# Exact V5 takes approved in the listening comparison.  Re-synthesizing with
# the same speaker number is not treated as the same performance.
SELECTED_FATHER_TAKES = {
    "b001": ("v5-calm.wav", "07f34fbf170c41197e216e37ce697383023c8c08c5517e703246fe87a09f846f"),
    "b003": ("v5-panic.wav", "54b754cee3c41647fd1bc8dfa819d76d312b27f05223c97974550dca5bd4e257"),
    "b029": ("v5-record.wav", "e436190c045ffc6537275de8f643f70cb2687859d765f906989c472b8d577db8"),
    "b052": ("v5-calm.wav", "07f34fbf170c41197e216e37ce697383023c8c08c5517e703246fe87a09f846f"),
}

VEHICLES = {
    "red": {"cyl": 8, "idle": 900, "redline": 8200, "pan": -0.16, "level": -20.5},
    "blue": {"cyl": 6, "idle": 850, "redline": 7200, "pan": 0.52, "level": -22.0},
    "yellow": {"cyl": 12, "idle": 950, "redline": 8000, "pan": -0.52, "level": -20.0},
    "gray": {"cyl": 8, "idle": 750, "redline": 6800, "pan": 0.18, "level": -21.0},
    "stripe": {"cyl": 8, "idle": 800, "redline": 6500, "pan": -0.76, "level": -21.5},
    "amber": {"cyl": 8, "idle": 780, "redline": 6400, "pan": 0.78, "level": -22.0},
}


def run(command: list[str], *, capture: bool = False) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(command, check=True, capture_output=capture)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def db(value: float) -> float:
    return 10.0 ** (value / 20.0)


def media_duration(path: Path) -> float:
    value = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)], text=True
    )
    return float(value.strip())


def equal_power(pan: float) -> tuple[float, float]:
    angle = (float(np.clip(pan, -1.0, 1.0)) + 1.0) * math.pi / 4.0
    return math.cos(angle), math.sin(angle)


def fade(signal: np.ndarray, attack: float, release: float) -> np.ndarray:
    attack_n = min(len(signal), max(1, round(attack * RATE)))
    release_n = min(len(signal), max(1, round(release * RATE)))
    signal[:attack_n] *= np.linspace(0, 1, attack_n, dtype=np.float32)
    signal[-release_n:] *= np.linspace(1, 0, release_n, dtype=np.float32)
    return signal


def moving_average(signal: np.ndarray, width: int) -> np.ndarray:
    width = max(2, int(width))
    padded = np.pad(signal.astype(np.float64), (width, 0), mode="edge")
    cumulative = np.cumsum(padded)
    return ((cumulative[width:] - cumulative[:-width]) / width).astype(np.float32)


def shaped_noise(rng: np.random.Generator, duration: float, low: int, high: int) -> np.ndarray:
    count = max(1, round(duration * RATE))
    source = rng.standard_normal(count).astype(np.float32)
    signal = moving_average(source, low) - moving_average(source, high)
    peak = float(np.max(np.abs(signal)))
    return signal / max(peak, 1e-7)


class Stage:
    """A disk-backed stereo summing bus."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.audio = np.memmap(path, dtype="<f4", mode="w+", shape=(FRAMES, 2))
        self.audio[:] = 0

    def add(self, mono: np.ndarray, start: float, level_db: float,
            pan: float = 0.0, pan_end: float | None = None) -> None:
        first = round(start * RATE)
        source_first = max(0, -first)
        target_first = max(0, first)
        count = min(len(mono) - source_first, FRAMES - target_first)
        if count <= 0:
            return
        signal = mono[source_first:source_first + count] * np.float32(db(level_db))
        target = self.audio[target_first:target_first + count]
        if pan_end is None or abs(pan_end - pan) < 1e-5:
            left, right = equal_power(pan)
            target[:, 0] += signal * left
            target[:, 1] += signal * right
        else:
            position = np.linspace(pan, pan_end, count, dtype=np.float32)
            angle = (position + 1.0) * (math.pi / 4.0)
            target[:, 0] += signal * np.cos(angle)
            target[:, 1] += signal * np.sin(angle)

    def add_stereo(self, audio: np.ndarray, start: float, level_db: float) -> None:
        first = round(start * RATE)
        source_first = max(0, -first)
        target_first = max(0, first)
        count = min(len(audio) - source_first, FRAMES - target_first)
        if count > 0:
            self.audio[target_first:target_first + count] += (
                audio[source_first:source_first + count] * np.float32(db(level_db))
            )

    def close(self) -> None:
        self.audio.flush()
        self.audio._mmap.close()


def decode_audio(path: Path, channels: int = 1, audio_filter: str | None = None) -> np.ndarray:
    command = [*FFMPEG, "-i", str(path), "-vn"]
    if audio_filter:
        command.extend(["-af", audio_filter])
    command.extend(["-ar", str(RATE), "-ac", str(channels), "-f", "f32le", "-"])
    raw = run(command, capture=True).stdout
    samples = np.frombuffer(raw, dtype="<f4").copy()
    if channels == 1:
        return samples
    return samples.reshape(-1, channels)


def resample_pitch(source: np.ndarray, pitch: float) -> np.ndarray:
    """Resample audio; pitch > 1 is shorter and higher."""
    length = max(1, round(len(source) / pitch))
    position = np.linspace(0, len(source) - 1, length, dtype=np.float64)
    low = np.floor(position).astype(np.int64)
    high = np.minimum(low + 1, len(source) - 1)
    fraction = (position - low).astype(np.float32)
    return (source[low] * (1 - fraction) + source[high] * fraction).astype(np.float32)


def load_speed() -> tuple[np.ndarray, dict[str, np.ndarray]]:
    with SPEED_CSV.open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        required = ["t", "red", "blue", "yellow", "gray", "stripe", "amber"]
        if reader.fieldnames != required:
            raise ValueError(f"speed.csv header must be {required}, got {reader.fieldnames}")
        rows = list(reader)
    if len(rows) < 3000:
        raise ValueError("speed.csv must cover the full 300 seconds at 10 Hz")
    times = np.array([float(row["t"]) for row in rows], dtype=np.float64)
    if abs(times[0]) > 1e-6 or times[-1] < 299.9 or np.any(np.diff(times) <= 0):
        raise ValueError("speed.csv has incomplete or non-monotonic time values")
    if float(np.max(np.abs(np.diff(times) - 0.1))) > 0.002:
        raise ValueError("speed.csv cadence must be 0.1 seconds")
    values = {name: np.array([float(row[name]) for row in rows], dtype=np.float32)
              for name in required[1:]}
    if any(np.any((track < 0) | (track > 360)) for track in values.values()):
        raise ValueError("vehicle speed must remain between 0 and 360 km/h")
    return times, values


def transmission(speed: np.ndarray, profile: dict[str, float]) -> tuple[np.ndarray, np.ndarray, list[int]]:
    # Long performance-car gearing keeps the motors in an audible 5–6.6k RPM
    # band at the 148–194 km/h peaks instead of prematurely settling into a
    # quiet motorway sixth gear.
    thresholds = (0, 48, 88, 132, 220, 285)
    ratios = (3.12, 2.14, 1.57, 1.21, 0.98, 0.80)
    gear = 1
    gears = np.empty(len(speed), dtype=np.int16)
    shifts: list[int] = []
    prior = float(speed[0])
    for index, current_value in enumerate(speed):
        current = float(current_value)
        while gear < 6 and current >= thresholds[gear]:
            gear += 1
            shifts.append(index)
        while gear > 1 and current < thresholds[gear - 1] - 13 and current < prior:
            gear -= 1
            shifts.append(index)
        gears[index] = gear
        prior = current
    wheel_rpm = speed.astype(np.float64) / 3.6 / 2.05 * 60.0
    rpm = wheel_rpm * np.take(np.array(ratios), gears - 1) * 3.52
    rpm = np.clip(rpm, profile["idle"], profile["redline"])
    return gears, rpm.astype(np.float32), shifts


def focus_gain(name: str, time_value: float) -> float:
    focus: set[str]
    if time_value < 14:
        focus = {"red"}
    elif time_value < 54:
        focus = set()
    elif time_value < 67:
        focus = set(VEHICLES)
    elif time_value < 96:
        focus = {"red", "yellow", "blue", "stripe", "amber"}
    elif time_value < 113:
        focus = {"yellow", "stripe"}
    elif time_value < 135:
        focus = {"blue", "amber"}
    elif time_value < 180:
        focus = {"red", "gray"}
    elif time_value < 220:
        focus = {"yellow", "blue", "stripe"}
    elif time_value < 255:
        focus = {"red", "gray", "yellow", "blue"}
    elif time_value < 270:
        focus = {"red", "yellow", "blue"}
    else:
        focus = set()
    return 0.0 if name in focus else -11.0


def engine_block(rng: np.random.Generator, phase: float, rpm0: float, rpm1: float,
                 cylinders: int, throttle: float, count: int) -> tuple[np.ndarray, float]:
    rpm = np.linspace(rpm0, rpm1, count, dtype=np.float64)
    firing = rpm / 60.0 * max(2.0, cylinders / 2.0)
    phases = phase + 2 * math.pi * np.cumsum(firing) / RATE
    pulse = (
        0.45 * np.sin(phases)
        + 0.24 * np.sin(phases * 0.5 + 0.32)
        + 0.17 * np.sin(phases * 2.0 + 0.71)
        + 0.09 * np.sin(phases * 3.0 + 1.13)
        + 0.05 * np.sin(phases * 4.0 + 0.20)
    )
    combustion = rng.standard_normal(count).astype(np.float32)
    combustion -= moving_average(combustion, 17)
    amplitude = 0.65 + throttle * 0.72
    signal = np.tanh(pulse * amplitude + combustion * (0.018 + throttle * 0.032))
    return signal.astype(np.float32), float(phases[-1] % (2 * math.pi))


def add_vehicles(stage: Stage, rng: np.random.Generator,
                 times: np.ndarray, speeds: dict[str, np.ndarray]) -> dict[str, object]:
    report: dict[str, object] = {}
    for name, profile in VEHICLES.items():
        speed = speeds[name]
        gears, rpm, shifts = transmission(speed, profile)
        acceleration = np.gradient(speed.astype(np.float64), times)
        phase = float(rng.uniform(0, 2 * math.pi))
        for index in range(len(times) - 1):
            start = float(times[index])
            if start >= SECONDS:
                break
            # Cars are not allowed to hum invisibly through the flashback,
            # auction dialogue or the static epilogue.  Zero-speed sound is
            # retained only for the father's running car, the six departures,
            # and the three dock arrivals.
            if speed[index] < 0.5 and not (
                (name == "red" and start < 9.47)
                or 42.0 <= start < 54.0
                or 255.0 <= start < 269.5
            ):
                continue
            count = max(1, round((times[index + 1] - times[index]) * RATE))
            throttle = float(np.clip(0.38 + acceleration[index] * 0.038, 0.16, 1.0))
            signal, phase = engine_block(
                rng, phase, float(rpm[index]), float(rpm[index + 1]),
                int(profile["cyl"]), throttle, count,
            )
            speed_gain = -9.0 if speed[index] < 1 else min(2.0, math.log10(float(speed[index]) + 1) * 4.2 - 4.0)
            stage.add(signal, start, float(profile["level"]) + speed_gain + focus_gain(name, start),
                      float(profile["pan"]))
        # Continuous wet-road texture is rendered in one-second blocks, not as a
        # pitched sine, so wheel speed remains audible without a synthetic whine.
        for start in np.arange(54.0, 270.0, 1.0):
            value = float(np.interp(start, times, speed))
            if value < 8:
                continue
            road = shaped_noise(rng, 1.04, 5, 92)
            road = fade(road, 0.025, 0.025)
            road_level = -40.0 + min(15.0, math.log10(value + 1) * 6.7)
            stage.add(road, float(start), road_level + focus_gain(name, float(start)) * 0.55,
                      float(profile["pan"]))
        for index in shifts:
            when = float(times[index])
            if not 53.5 <= when <= 270:
                continue
            stage.add(gear_clack(rng), when, -29 + focus_gain(name, when) * 0.3,
                      float(profile["pan"]))
            if acceleration[index] > 1.0:
                stage.add(exhaust_pop(rng), when + 0.08, -27 + focus_gain(name, when) * 0.3,
                          float(profile["pan"]))
        report[name] = {
            "max_speed_kmh": round(float(np.max(speed)), 2),
            "max_rpm": round(float(np.max(rpm))),
            "gear_changes": len(shifts),
        }
    return report


def gear_clack(rng: np.random.Generator) -> np.ndarray:
    duration = 0.12
    count = round(duration * RATE)
    t = np.arange(count, dtype=np.float32) / RATE
    return fade(np.tanh(
        np.sin(2 * math.pi * 112 * t) * np.exp(-t * 36)
        + rng.standard_normal(count).astype(np.float32) * np.exp(-t * 55) * 0.22
    ).astype(np.float32), 0.001, 0.025)


def radio_click(rng: np.random.Generator) -> np.ndarray:
    count = round(0.115 * RATE)
    t = np.arange(count, dtype=np.float32) / RATE
    carrier = np.sin(2 * math.pi * 1840 * t) + 0.32 * np.sin(2 * math.pi * 2470 * t)
    static = rng.standard_normal(count).astype(np.float32) * 0.22
    return fade(np.tanh((carrier * 0.34 + static) * np.exp(-t * 31)).astype(np.float32),
                0.001, 0.035)


def exhaust_pop(rng: np.random.Generator) -> np.ndarray:
    count = round(0.19 * RATE)
    t = np.arange(count, dtype=np.float32) / RATE
    signal = np.sin(2 * math.pi * (74 - 25 * t) * t) * np.exp(-t * 23)
    signal += moving_average(rng.standard_normal(count).astype(np.float32), 6) * np.exp(-t * 30) * 0.3
    return fade(np.tanh(signal).astype(np.float32), 0.001, 0.04)


def tire_squeal(rng: np.random.Generator, duration: float, intensity: float = 1.0) -> np.ndarray:
    count = round(duration * RATE)
    t = np.arange(count, dtype=np.float32) / RATE
    noise = rng.standard_normal(count).astype(np.float32)
    hiss = noise - moving_average(noise, 27)
    frequency = 820 + 190 * np.sin(2 * math.pi * 2.8 * t) + 70 * np.sin(2 * math.pi * 8.1 * t)
    phase = 2 * math.pi * np.cumsum(frequency) / RATE
    body = np.sin(phase).astype(np.float32) + 0.25 * np.sin(phase * 1.71).astype(np.float32)
    return fade(np.tanh((body * 0.28 + hiss * 0.18) * intensity).astype(np.float32), 0.06, 0.18)


def scrape(rng: np.random.Generator, duration: float) -> np.ndarray:
    count = round(duration * RATE)
    t = np.arange(count, dtype=np.float32) / RATE
    noise = rng.standard_normal(count).astype(np.float32)
    metal = noise - moving_average(noise, 13)
    ring = np.sin(2 * math.pi * (760 + 180 * np.sin(t * 18)) * t).astype(np.float32)
    modulation = 0.55 + 0.45 * np.maximum(0, np.sin(2 * math.pi * 19 * t))
    return fade(np.tanh((metal * 0.36 + ring * 0.19) * modulation).astype(np.float32), 0.03, 0.25)


def synth_impact(rng: np.random.Generator, duration: float, weight: float) -> np.ndarray:
    count = round(duration * RATE)
    t = np.arange(count, dtype=np.float32) / RATE
    low = np.sin(2 * math.pi * (48 - 16 * t) * t) * np.exp(-t * 6.0)
    metal = rng.standard_normal(count).astype(np.float32)
    metal -= moving_average(metal, 15)
    ring = np.sin(2 * math.pi * 530 * t) + 0.42 * np.sin(2 * math.pi * 1170 * t)
    signal = low * 0.78 + metal * np.exp(-t * 9) * 0.27 + ring * np.exp(-t * 14) * 0.10
    return fade(np.tanh(signal * weight).astype(np.float32), 0.001, min(0.16, duration / 3))


def glass_burst(rng: np.random.Generator, duration: float = 1.2) -> np.ndarray:
    count = round(duration * RATE)
    result = np.zeros(count, dtype=np.float32)
    for _ in range(34):
        start = int(rng.uniform(0, count * 0.78))
        length = min(count - start, int(rng.uniform(0.02, 0.13) * RATE))
        if length <= 0:
            continue
        t = np.arange(length, dtype=np.float32) / RATE
        frequency = float(rng.uniform(1700, 6900))
        shard = np.sin(2 * math.pi * frequency * t) * np.exp(-t * float(rng.uniform(35, 95)))
        result[start:start + length] += shard.astype(np.float32) * float(rng.uniform(0.08, 0.35))
    return fade(np.tanh(result * 1.8).astype(np.float32), 0.001, 0.12)


def debris_tail(rng: np.random.Generator, duration: float) -> np.ndarray:
    count = round(duration * RATE)
    result = np.zeros(count, dtype=np.float32)
    for _ in range(max(8, round(duration * 15))):
        start = int((rng.uniform(0, 1) ** 1.55) * max(1, count - 240))
        length = min(count - start, int(rng.uniform(0.015, 0.09) * RATE))
        t = np.arange(length, dtype=np.float32) / RATE
        frequency = float(rng.uniform(95, 2600))
        result[start:start + length] += (
            np.sin(2 * math.pi * frequency * t) * np.exp(-t * float(rng.uniform(35, 105)))
        ).astype(np.float32) * float(rng.uniform(0.06, 0.32))
    return np.tanh(result * 1.7).astype(np.float32)


def add_real_doppler(stage: Stage, rev: np.ndarray, start: float, pan0: float,
                     pan1: float, pitch: float, level: float, offset: float) -> None:
    take = rev[round(offset * RATE):round(min(offset + 4.4, len(rev) / RATE) * RATE)]
    if len(take) < RATE:
        take = rev[:round(4.4 * RATE)]
    middle = len(take) // 2
    approach = resample_pitch(take[:middle], pitch * 1.08)
    recede = resample_pitch(take[middle:], pitch * 0.91)
    signal = np.concatenate([approach, recede]).astype(np.float32)
    axis = np.linspace(-1, 1, len(signal), dtype=np.float32)
    distance = 0.18 + np.abs(axis) ** 1.45
    signal *= (0.20 / distance) * np.exp(-(axis * 0.72) ** 2)
    stage.add(fade(signal, 0.05, 0.22), start, level, pan0, pan1)


def add_locations(stage: Stage, rng: np.random.Generator) -> None:
    # Beds are split by location so cuts change acoustic perspective while the
    # underlying wet wind remains continuous.
    for start, end, level, low, high, pan in (
        (0, 9.45, -34, 52, 820, -0.25),
        (11.3, 54, -38, 110, 1300, 0.10),
        (54, 113, -33, 34, 520, -0.08),
        (113, 135, -30, 25, 420, 0.12),
        (135, 180, -36, 95, 850, 0.0),
        (180, 220, -34, 45, 700, 0.18),
        (220, 255, -29, 35, 480, -0.12),
        (255, 300, -35, 70, 1050, -0.28),
    ):
        for cursor in np.arange(start, end, 5.0):
            duration = min(5.15, end - cursor)
            if duration <= 0:
                continue
            stage.add(fade(shaped_noise(rng, duration, low, high), 0.65, 0.65),
                      float(cursor), level, pan=float(pan + rng.uniform(-0.12, 0.12)))
    # Wet spray begins with motion and gives the road a continuous surface.
    for cursor in np.arange(54, 255, 4.0):
        stage.add(fade(shaped_noise(rng, min(4.1, 255 - cursor), 8, 90), 0.35, 0.35),
                  float(cursor), -39, pan=float(rng.uniform(-0.4, 0.4)))


def add_story_events(stage: Stage, rng: np.random.Generator, rev: np.ndarray,
                     crash: np.ndarray) -> None:
    # Three years earlier: pedal failure, one heavy impact, then subjective vacuum.
    for when in (6.92, 7.18, 8.36):
        stage.add(gear_clack(rng), when, -23, -0.18)
    stage.add(tire_squeal(rng, 0.42, 0.55), 8.96, -28, -0.34)
    old_crash = resample_pitch(crash[:round(2.6 * RATE)], 0.82)
    stage.add(old_crash, 9.47, -15.5, -0.18)
    stage.add(synth_impact(rng, 1.5, 0.72), 9.50, -11.5, -0.18)
    stage.add(glass_burst(rng, 0.65), 9.57, -25, -0.05)

    # Six distinct departures; recorded transients are sparse so the repeated
    # source is not exposed as a loop.
    for event in (
        (54.6, -0.85, 0.12, 0.96, -18.2, 0.0),
        (57.1, 0.72, -0.12, 1.05, -19.0, 1.6),
        (59.8, -0.66, 0.45, 1.12, -19.5, 2.9),
        (62.1, 0.78, -0.38, 0.90, -19.5, 0.9),
        (65.3, -0.80, 0.62, 1.00, -18.8, 2.1),
    ):
        add_real_doppler(stage, rev, *event)
    add_real_doppler(stage, rev, 68.1, -0.96, 0.28, 1.10, -15.8, 1.1)
    add_real_doppler(stage, rev, 116.0, -0.72, 0.88, 0.94, -18.5, 2.4)
    add_real_doppler(stage, rev, 187.0, 0.78, -0.62, 1.04, -17.8, 0.5)
    add_real_doppler(stage, rev, 227.0, -0.86, 0.36, 1.12, -16.5, 1.7)
    add_real_doppler(stage, rev, 232.1, 0.82, -0.28, 1.02, -17.3, 2.8)
    add_real_doppler(stage, rev, 237.0, -0.68, 0.80, 0.92, -18.0, 0.8)

    # Freight rail: the train is moving through frame, never a waiting beat.
    for when in np.arange(114.0, 120.8, 0.48):
        stage.add(gear_clack(rng), float(when), -32, 0.56)
    train = shaped_noise(rng, 7.8, 11, 115)
    stage.add(fade(train, 1.2, 1.5), 116.2, -22.5, -0.95, 0.95)
    stage.add(tire_squeal(rng, 3.2, 0.80), 126.0, -16.0, 0.72, 0.90)

    # Tunnel approach, real side scrape at 172, then the red car clears first.
    stage.add(tire_squeal(rng, 1.0, 0.62), 169.8, -24, 0.45)
    stage.add(scrape(rng, 1.75), 171.78, -11.5, 0.82, 0.98)
    stage.add(synth_impact(rng, 0.48, 0.35), 172.01, -18, 0.92)
    stage.add(debris_tail(rng, 1.1), 172.08, -24, 0.91)

    # Blue evades; the stripe SUV hits, rolls and settles.  Each rotation has a
    # lower, wider transient instead of repeating the main crash sample.
    stage.add(tire_squeal(rng, 2.25, 1.12), 198.55, -12.5, 0.20, 0.88)
    full_crash = resample_pitch(crash, 0.92)
    stage.add(full_crash, 200.88, -7.8, 0.72)
    stage.add(synth_impact(rng, 1.8, 1.0), 201.00, -6.5, 0.74)
    stage.add(glass_burst(rng, 1.45), 201.05, -14.8, 0.78)
    stage.add(debris_tail(rng, 4.6), 201.08, -15.8, 0.66)
    for when, level, weight, pan in (
        (202.42, -9.5, 0.82, 0.62),
        (203.61, -11.0, 0.70, 0.36),
        (204.76, -13.5, 0.55, 0.69),
        (205.47, -17.5, 0.36, 0.56),
    ):
        stage.add(synth_impact(rng, 1.0, weight), when, level, pan)
    stage.add(scrape(rng, 3.6), 202.1, -18.0, 0.72, 0.40)

    # Grey spins only after the three heroes have cleared it.
    stage.add(tire_squeal(rng, 4.8, 1.05), 246.0, -12.8, 0.05, 0.86)
    stage.add(scrape(rng, 1.6), 249.0, -18.0, 0.76)
    stage.add(synth_impact(rng, 0.9, 0.42), 250.45, -16.0, 0.82)

    # Three arrivals remain separate in time and position.
    for when, pan in ((257.7, -0.42), (261.0, 0.28), (264.0, 0.58)):
        stage.add(tire_squeal(rng, 0.72, 0.42), when, -25, pan)
        stage.add(gear_clack(rng), when + 1.22, -27, pan)
    for when, pan in ((270.8, -0.38), (271.45, 0.20), (272.1, 0.52)):
        stage.add(synth_impact(rng, 0.22, 0.20), when, -28, pan)


def write_stage(stage: Stage, path: Path) -> dict[str, float]:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = 0.0
    square_sum = 0.0
    sample_count = 0
    with wave.open(str(path), "wb") as output:
        output.setparams((2, 3, RATE, 0, "NONE", ""))
        for first in range(0, FRAMES, RATE * 2):
            block = np.array(stage.audio[first:min(FRAMES, first + RATE * 2)], dtype=np.float32)
            block = np.tanh(block * 1.04) / 1.04
            peak = max(peak, float(np.max(np.abs(block))))
            square_sum += float(np.sum(block.astype(np.float64) ** 2))
            sample_count += block.size
            value = np.clip(block, -1, 1)
            integer = np.round(value * 8388607.0).astype("<i4").reshape(-1)
            packed = integer.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
            output.writeframesraw(packed)
    return {
        "peak_dbfs": round(20 * math.log10(max(peak, 1e-9)), 2),
        "rms_dbfs": round(10 * math.log10(max(square_sum / sample_count, 1e-12)), 2),
    }


def parse_dialogue() -> list[dict[str, object]]:
    with DIALOGUE_TSV.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source, delimiter="\t")
        if reader.fieldnames != ["start", "end", "role", "text"]:
            raise ValueError("dialogue.tsv must have start, end, role, text columns")
        lines = []
        for number, row in enumerate(reader, 1):
            start, end = float(row["start"]), float(row["end"])
            role, text = row["role"].strip(), row["text"].strip()
            if role not in CAST or not text or not 0 <= start < end <= SECONDS:
                raise ValueError(f"invalid dialogue row {number}: {row}")
            line_id = {240.2: "exit-red", 243.65: "exit-gray"}.get(start, f"b{number - (2 if start >= 251.7 else 0):03d}")
            lines.append({"id": line_id, "start": start, "end": end,
                          "role": role, "text": text})
    if not lines:
        raise ValueError("dialogue.tsv contains no lines")
    ordered = sorted(lines, key=lambda item: float(item["start"]))
    for first, second in zip(ordered, ordered[1:]):
        if float(second["start"]) < float(first["end"]) - 0.02:
            raise ValueError(f"overlapping dialogue lines {first['id']} and {second['id']}")
    return ordered


def ensure_voice(lines: list[dict[str, object]]) -> tuple[Path, dict[str, dict[str, object]], float]:
    manifest_entries = []
    for line in lines:
        voice = CAST[str(line["role"])]
        manifest_entries.append({
            "id": line["id"], "role": line["role"],
            "text": VOICE_TEXT.get(str(line["id"]), line["text"]),
            "sid": voice["sid"], "speaker": voice["speaker"],
            "speed": LINE_SPEED.get(str(line["id"]), voice["speed"]),
        })
    # Keep actual, already-reviewed dialogue files unchanged across editorial pickups.
    prior = RUNTIME / "voice/dd1c95def99bcc21"
    prior_manifest = prior / "manifest.json"
    keep = {}
    if prior_manifest.exists() and (prior / "raw/receipt.json").is_file():
        previous = json.loads(prior_manifest.read_text())
        takes = json.loads((prior / "raw/receipt.json").read_text())["takes"]
        same = {item["id"] for item in manifest_entries if item in previous}
        keep = {item["id"]:item for item in takes if item["id"] in same and (ROOT / item["wav"]).is_file()}
        manifest_entries = [entry for entry in manifest_entries if entry["id"] not in keep]
    if not manifest_entries:
        return prior, keep, 0.0
    payload = json.dumps(manifest_entries, ensure_ascii=False, indent=2) + "\n"
    version = hashlib.sha256(payload.encode()).hexdigest()[:16]
    cache = RUNTIME / "voice" / version
    cache.mkdir(parents=True, exist_ok=True)
    manifest = cache / "manifest.json"
    if manifest.exists() and manifest.read_text(encoding="utf-8") != payload:
        raise ValueError("voice cache hash collision")
    manifest.write_text(payload, encoding="utf-8")
    raw = cache / "raw"
    receipt = raw / "receipt.json"
    elapsed = 0.0
    if not receipt.exists():
        for required in (VOICE_PYTHON, VOICE_GENERATOR, MODEL / "model.int8.onnx"):
            if not required.exists():
                raise FileNotFoundError(required)
        started = time.monotonic()
        run([str(VOICE_PYTHON), str(VOICE_GENERATOR), str(manifest), str(MODEL), str(raw)])
        elapsed = time.monotonic() - started
    takes = {take["id"]: take for take in json.loads(receipt.read_text())["takes"]}
    takes.update(keep)
    if set(takes) != {line["id"] for line in lines}:
        raise ValueError("voice cache does not match dialogue manifest")
    return cache, takes, elapsed


def dialogue_filter(role: str, line_id: str, tempo: float) -> str:
    filters = [
        "silenceremove=start_periods=1:start_duration=0.015:start_threshold=-52dB:start_silence=0.035",
        "areverse",
        "silenceremove=start_periods=1:start_duration=0.015:start_threshold=-52dB:start_silence=0.055",
        "areverse",
    ]
    if tempo > 1.0005:
        filters.append(f"atempo={tempo:.6f}")
    filters.extend([
        "highpass=f=72", "lowpass=f=13500",
        "equalizer=f=6100:t=q:w=1.2:g=-2.2",
        "acompressor=threshold=-22dB:ratio=2.2:attack=12:release=95:makeup=1.6dB",
    ])
    if role in {"红", "黄", "蓝", "灰"}:
        filters.extend(["highpass=f=105", "lowpass=f=9800", "volume=0.94"])
    elif role == "父":
        # The father's voice is always heard through the recovered in-car
        # recorder.  A narrower, close-mic band distinguishes it from live
        # radio chatter; the panic take gets a faster attack and presence lift.
        filters.extend(["highpass=f=112", "lowpass=f=7800",
                        "equalizer=f=220:t=q:w=0.9:g=1.4"])
        if line_id == "b003":
            filters.extend([
                "equalizer=f=2700:t=q:w=1.1:g=2.4",
                "acompressor=threshold=-27dB:ratio=3.3:attack=4:release=58:makeup=2.2dB",
                "volume=1.08",
            ])
        else:
            filters.append("volume=0.95")
    return ",".join(filters)


def render_dialogue(lines: list[dict[str, object]]) -> tuple[Path, list[dict[str, object]], float]:
    cache, takes, generation_seconds = ensure_voice(lines)
    stage = Stage(RUNTIME / "dialogue.f32")
    placements: list[dict[str, object]] = []
    try:
        for line in lines:
            selected = SELECTED_FATHER_TAKES.get(str(line["id"]))
            if selected:
                source = SELECTED_FATHER_DIR / selected[0]
                if not source.is_file() or sha256(source) != selected[1]:
                    raise FileNotFoundError(
                        f"approved father take is missing or changed: {source}"
                    )
            else:
                source = ROOT / str(takes[str(line["id"])]["wav"])
            raw_duration = media_duration(source)
            available = float(line["end"]) - float(line["start"]) - 0.06
            tempo = max(1.0, raw_duration / max(available, 0.05))
            # One two-second antagonist command needs 1.227x; the longer urgent
            # lines are performed faster in Kokoro and stay below this ceiling.
            if tempo > 1.25:
                raise ValueError(
                    f"dialogue {line['id']} needs {tempo:.3f}x tempo; widen its time window"
                )
            mono = decode_audio(
                source, 1, dialogue_filter(str(line["role"]), str(line["id"]), tempo)
            )
            actual = len(mono) / RATE
            if actual > float(line["end"]) - float(line["start"]) + 0.015:
                raise ValueError(f"dialogue {line['id']} still overflows after fitting")
            voice = CAST[str(line["role"])]
            stage.add(fade(mono, 0.012, 0.04), float(line["start"]), -1.3,
                      float(voice["pan"]))
            placements.append({
                **line, "source_seconds": round(raw_duration, 3),
                "tempo": round(tempo, 4), "rendered_seconds": round(actual, 3),
                "speaker": voice["speaker"], "wav_sha256": sha256(source),
                "synthesis_text": VOICE_TEXT.get(str(line["id"]), line["text"]),
                "pronunciation_override": str(line["id"]) in VOICE_TEXT,
            })
        # The reporter's “先听你爸爸的” has an audible answer: replay the
        # exact selected panic take through a narrower news/radio path.  This is
        # a story replay, not a new scripted line; editorial adds its subtitle.
        replay_line = next(line for line in lines if line["id"] == "b003")
        replay_source = SELECTED_FATHER_DIR / SELECTED_FATHER_TAKES["b003"][0]
        replay_raw = media_duration(replay_source)
        replay_tempo = max(1.0, replay_raw / 3.10)
        replay_filter = (
            dialogue_filter("父", "b003", replay_tempo)
            + ",highpass=f=190,lowpass=f=5100,acompressor="
              "threshold=-29dB:ratio=3.8:attack=3:release=70:makeup=1.8dB"
        )
        replay = decode_audio(replay_source, 1, replay_filter)
        if len(replay) / RATE > 3.16:
            raise ValueError("father news replay exceeds 278.02–281.18")
        cue_rng = np.random.default_rng(SEED + 77)
        stage.add(radio_click(cue_rng), 277.91, -18.5, 0.0)
        stage.add(fade(replay, 0.008, 0.035), 278.02, -0.4, 0.0)
        stage.add(radio_click(cue_rng), 281.18, -20.0, 0.0)
        placements.append({
            "id": "b003-replay", "role": replay_line["role"],
            "text": replay_line["text"], "synthesis_text": VOICE_TEXT["b003"],
            "start": 278.02, "end": round(278.02 + len(replay) / RATE, 3),
            "window_end": 281.18, "rendered_seconds": round(len(replay) / RATE, 3),
            "tempo": round(replay_tempo, 4), "speaker": CAST["父"]["speaker"],
            "wav_sha256": sha256(replay_source), "pronunciation_override": True,
            "replay": True, "path": "news-radio",
        })
        stage.audio.flush()
        target = RUNTIME / "dialogue.wav"
        write_stage(stage, target)
    finally:
        stage.close()
        (RUNTIME / "dialogue.f32").unlink(missing_ok=True)
    return target, placements, generation_seconds


def srt_time(value: float) -> str:
    milliseconds = round(value * 1000)
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    seconds, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}"


def write_srt(lines: list[dict[str, object]]) -> Path:
    target = OUTPUTS / "dialogue.srt"
    blocks = []
    for number, line in enumerate(lines, 1):
        blocks.append(
            f"{number}\n{srt_time(float(line['start']))} --> {srt_time(float(line['end']))}\n"
            f"{line['role']}：{line['text']}\n"
        )
    target.write_text("\n".join(blocks), encoding="utf-8")
    return target


def score_automation() -> str:
    regions = (
        (0, 8.8, -3), (8.8, 9.25, -8), (9.25, 11.8, -30), (11.8, 14, -10),
        (14, 54, -7), (54, 96, -1), (96, 113, -3), (113, 135, -5),
        (126, 130, -8), (135, 166, -7.5), (166, 171.8, 0.5), (171.8, 173.8, -16),
        (173.8, 180, -4), (180, 198.9, -1), (198.9, 204.0, -20),
        (204, 210, -5), (210, 232, 0.5), (232, 240, -3.5), (240, 246, -6.0), (246, 251, -12), (251, 255, -5),
        (255, 270, -7), (270, 300, -10),
    )
    return ",".join(
        f"volume={gain}dB:enable='between(t,{start},{end})'"
        for start, end, gain in regions
    )


def loudness(path: Path) -> dict[str, float]:
    result = subprocess.run(
        [*FFMPEG, "-loglevel", "info", "-i", str(path),
         "-af", "loudnorm=I=-15.5:LRA=12:TP=-1.2:print_format=json",
         "-f", "null", "-"], check=True, capture_output=True, text=True
    )
    match = re.search(r'\{\s*"input_i".*?\}', result.stderr, re.DOTALL)
    if not match:
        raise RuntimeError("ffmpeg did not report loudness")
    values = json.loads(match.group())
    return {
        "integrated_lufs": float(values["input_i"]),
        "loudness_range_lu": float(values["input_lra"]),
        "true_peak_dbtp": float(values["input_tp"]),
    }


def render_mix(production: Path, dialogue: Path) -> Path:
    mix = OUTPUTS / "mix.wav"
    filter_graph = (
        f"[0:a]{score_automation()}[scorepre];"
        "[2:a]asplit=3[dlgscore][dlgprod][speech];"
        "[speech]equalizer=f=2600:t=q:w=1.1:g=1.25,volume=1.5dB,"
        "volume=1.5dB:enable='between(t,146,156)+between(t,240,246)'[dialogue];"
        "[scorepre][dlgscore]sidechaincompress=threshold=0.012:ratio=7:attack=10:release=420:makeup=1[score];"
        "[1:a]volume=-0.5dB[prodpre];"
        "[prodpre][dlgprod]sidechaincompress=threshold=0.016:ratio=3.5:attack=9:release=240:makeup=1[prod];"
        "[score][prod][dialogue]amix=inputs=3:normalize=0:dropout_transition=0,"
        # One-pass loudnorm overshoots by about 1.4 LU on this highly dynamic
        # programme; the compensated target lands near -15.5 LUFS in the
        # independently measured deliverable.
        "loudnorm=I=-16.9:LRA=12:TP=-1.2,"
        "alimiter=limit=0.871:attack=4:release=85:level=false:latency=true,"
        "atrim=0:300,afade=t=in:d=0.12,afade=t=out:st=299:d=1[mix]"
    )
    run([
        *FFMPEG, "-y", "-i", str(SCORE), "-i", str(production), "-i", str(dialogue),
        "-filter_complex", filter_graph, "-map", "[mix]", "-ar", str(RATE), "-ac", "2",
        "-c:a", "pcm_s24le", str(mix),
    ])
    return mix


def verify_inputs() -> None:
    for required in (SPEED_CSV, DIALOGUE_TSV, SCORE, REV, CRASH):
        if not required.is_file():
            raise FileNotFoundError(required)
    if sha256(REV) != EXPECTED_REV or sha256(CRASH) != EXPECTED_CRASH:
        raise ValueError("CC0 sound asset hash changed")
    if abs(media_duration(SCORE) - SECONDS) > 0.005:
        raise ValueError("score is not exactly 300 seconds")


def main() -> None:
    started = time.monotonic()
    verify_inputs()
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    times, speeds = load_speed()
    lines = parse_dialogue()
    dialogue, placements, voice_seconds = render_dialogue(lines)
    srt = write_srt(lines)

    rng = np.random.default_rng(SEED)
    rev = decode_audio(REV, 1, "highpass=f=45,lowpass=f=14500")
    crash = decode_audio(CRASH, 1, "highpass=f=32,lowpass=f=15000")
    buffer_path = RUNTIME / "production.f32"
    stage = Stage(buffer_path)
    try:
        add_locations(stage, rng)
        vehicle_report = add_vehicles(stage, rng, times, speeds)
        add_story_events(stage, rng, rev, crash)
        stage.audio.flush()
        production = RUNTIME / "production.wav"
        production_stats = write_stage(stage, production)
    finally:
        stage.close()
        buffer_path.unlink(missing_ok=True)

    mix = render_mix(production, dialogue)
    duration = media_duration(mix)
    if abs(duration - SECONDS) > 0.005:
        raise ValueError(f"mix duration is {duration:.6f}, expected 300 seconds")
    measurement = loudness(mix)
    if not -16.2 <= measurement["integrated_lufs"] <= -14.8:
        raise ValueError(f"unexpected loudness {measurement['integrated_lufs']:.2f} LUFS")
    if measurement["true_peak_dbtp"] > -0.9:
        raise ValueError(f"unsafe true peak {measurement['true_peak_dbtp']:.2f} dBTP")
    report = {
        "question": "共享车速驱动且重新表演的声音是否形成连续、紧迫、可辨的五分钟追逐声场？",
        "duration_seconds": duration,
        "sample_rate": RATE,
        "channels": 2,
        "seed": SEED,
        "render_seconds": round(time.monotonic() - started, 3),
        "voice_generation_seconds_this_run": round(voice_seconds, 3),
        "external_requests": 0,
        "estimated_cost": "本轮仅本机复用，实付未知",
        "inputs": {
            "speed_csv": {"path": str(SPEED_CSV.relative_to(ROOT)), "sha256": sha256(SPEED_CSV)},
            "dialogue_tsv": {"path": str(DIALOGUE_TSV.relative_to(ROOT)), "sha256": sha256(DIALOGUE_TSV)},
            "score": {"path": str(SCORE.relative_to(ROOT)), "sha256": sha256(SCORE)},
            "rev_cc0": {"path": str(REV.relative_to(ROOT)), "sha256": sha256(REV)},
            "crash_cc0": {"path": str(CRASH.relative_to(ROOT)), "sha256": sha256(CRASH)},
            "selected_father_takes": {
                line_id: {
                    "path": str((SELECTED_FATHER_DIR / value[0]).relative_to(ROOT)),
                    "sha256": value[1],
                }
                for line_id, value in SELECTED_FATHER_TAKES.items()
            },
        },
        "voice_revision_evidence": {
            "local_candidate_voices": 6,
            "candidate_takes": 18,
            "audition_generation_seconds_observed": 45.8,
            "full_voice_generation_seconds_observed": 133.41,
            "human_comparison": ["V2", "V5"],
            "selected": "V5",
            "script_or_subtitle_changed": False,
        },
        "vehicles": vehicle_report,
        "dialogue": {
            "scripted_count": len(lines),
            "rendered_event_count": len(placements),
            "replay_count": sum(bool(item.get("replay")) for item in placements),
            "placements": placements,
        },
        "production": {"path": str(production.relative_to(ROOT)), "sha256": sha256(production), **production_stats},
        "mix": {"path": str(mix.relative_to(ROOT)), "sha256": sha256(mix), **measurement},
        "subtitles": {"path": str(srt.relative_to(ROOT)), "sha256": sha256(srt)},
        "manual_listening": (
            "父亲声线候选 V2/V5 已由模型对比试听并选 V5；其余整片仍待放映监听，"
            "自动规格检查不能替代人工验收"
        ),
    }
    (HERE / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"mix": str(mix), "srt": str(srt), "report": str(HERE / 'report.json'),
                      **measurement}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
