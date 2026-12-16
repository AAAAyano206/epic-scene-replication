#!/usr/bin/env python3
"""Build the 300-second V2 production-sound layer and listening mix.

The existing read-through contains the approved dialogue and original score.
This script preserves that track, adds low-level production audio from the
generated takes, and layers deterministic procedural vehicle and location
effects.  The working buffer is disk-backed so the render does not consume a
large share of local memory.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
import wave
from pathlib import Path

os.environ.update(
    OPENBLAS_NUM_THREADS="1",
    OMP_NUM_THREADS="1",
    VECLIB_MAXIMUM_THREADS="1",
)

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONTINUITY = ROOT / "research/2026-12-15-continuity"
REDLINE = ROOT / "research/2026-12-15-redline"
OUTPUTS = HERE / "outputs"
RUNTIME = ROOT / ".runtime/crossing-audio"
READTHROUGH = CONTINUITY / "outputs/readthrough.m4a"
SUBTITLES = CONTINUITY / "outputs/readthrough.srt"
TAKES = REDLINE / "outputs/takes"
RATE = 48_000
SECONDS = 300.0
FRAMES = round(RATE * SECONDS)
SEED = 26_121_516
FFMPEG = [
    "ffmpeg",
    "-hide_banner",
    "-loglevel",
    "error",
    "-nostdin",
    "-threads",
    "2",
    "-filter_threads",
    "1",
    "-filter_complex_threads",
    "1",
]


def run(command: list[str], *, capture: bool = False) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(command, check=True, capture_output=capture)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def db(value: float) -> float:
    return 10.0 ** (value / 20.0)


def equal_power(pan: float) -> tuple[float, float]:
    angle = (min(1.0, max(-1.0, pan)) + 1.0) * math.pi / 4.0
    return math.cos(angle), math.sin(angle)


def fade(signal: np.ndarray, attack: float, release: float) -> np.ndarray:
    attack_frames = min(len(signal), max(1, round(attack * RATE)))
    release_frames = min(len(signal), max(1, round(release * RATE)))
    signal[:attack_frames] *= np.linspace(0, 1, attack_frames, dtype=np.float32) ** 1.5
    signal[-release_frames:] *= np.linspace(1, 0, release_frames, dtype=np.float32) ** 1.5
    return signal


def moving_average(signal: np.ndarray, frames: int) -> np.ndarray:
    frames = max(2, int(frames))
    padded = np.pad(signal.astype(np.float64), (frames, 0), mode="edge")
    cumulative = np.cumsum(padded)
    return ((cumulative[frames:] - cumulative[:-frames]) / frames).astype(np.float32)


def shaped_noise(
    rng: np.random.Generator,
    duration: float,
    low_width: int,
    high_width: int | None = None,
) -> np.ndarray:
    length = max(1, round(duration * RATE))
    noise = rng.standard_normal(length).astype(np.float32)
    low = moving_average(noise, low_width)
    if high_width is not None:
        low -= moving_average(noise, high_width)
    peak = float(np.max(np.abs(low)))
    return low / max(peak, 1e-6)


class SoundStage:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.audio = np.memmap(path, dtype="<f4", mode="w+", shape=(FRAMES, 2))
        self.audio[:] = 0
        self.sources: dict[str, int] = {}

    def add(
        self,
        mono: np.ndarray,
        start: float,
        level_db: float,
        pan: float = 0.0,
        pan_end: float | None = None,
    ) -> None:
        first = round(start * RATE)
        source_first = max(0, -first)
        target_first = max(0, first)
        count = min(len(mono) - source_first, FRAMES - target_first)
        if count <= 0:
            return
        signal = mono[source_first : source_first + count] * np.float32(db(level_db))
        target = self.audio[target_first : target_first + count]
        if pan_end is None or abs(pan_end - pan) < 1e-5:
            left, right = equal_power(pan)
            target[:, 0] += signal * left
            target[:, 1] += signal * right
        else:
            positions = np.linspace(pan, pan_end, count, dtype=np.float32)
            angles = (positions + 1.0) * (math.pi / 4.0)
            target[:, 0] += signal * np.cos(angles)
            target[:, 1] += signal * np.sin(angles)

    def add_stereo(self, audio: np.ndarray, start: float, level_db: float) -> None:
        first = max(0, round(start * RATE))
        count = min(len(audio), FRAMES - first)
        if count > 0:
            self.audio[first : first + count] += audio[:count] * np.float32(db(level_db))

    def room(
        self,
        mono: np.ndarray,
        start: float,
        level_db: float,
        pan: float,
        amount: float,
    ) -> None:
        self.add(mono, start, level_db, pan)
        for delay, gain, reflection_pan in (
            (0.071, -11.0, -pan * 0.4),
            (0.127, -14.0, pan * 0.2),
            (0.211, -18.0, -pan * 0.15),
        ):
            self.add(mono, start + delay, level_db + gain + (1 - amount) * -8, reflection_pan)

    def close(self) -> None:
        self.audio.flush()
        self.audio._mmap.close()


def engine(
    rng: np.random.Generator,
    duration: float,
    rpm_start: float,
    rpm_end: float,
    cylinders: int,
    throttle: float = 1.0,
) -> np.ndarray:
    length = max(1, round(duration * RATE))
    rpm = np.linspace(rpm_start, rpm_end, length, dtype=np.float64)
    firing = rpm / 60.0 * max(2, cylinders / 2)
    phase = 2 * math.pi * np.cumsum(firing) / RATE
    pulse = (
        np.sin(phase) * 0.53
        + np.sin(phase * 0.5 + 0.4) * 0.24
        + np.sin(phase * 2.0 + 0.7) * 0.16
        + np.sin(phase * 3.0 + 1.1) * 0.07
    ).astype(np.float32)
    rasp = rng.standard_normal(length).astype(np.float32)
    rasp -= moving_average(rasp, 19)
    flutter = 0.84 + 0.16 * np.sin(np.arange(length) * (2 * math.pi * 7.2 / RATE))
    signal = np.tanh((pulse * flutter + rasp * (0.018 + 0.035 * throttle)) * (1.3 + throttle))
    return fade(signal.astype(np.float32), 0.24, 0.28)


def pass_by(
    rng: np.random.Generator,
    duration: float,
    rpm: float,
    cylinders: int,
) -> np.ndarray:
    signal = engine(rng, duration, rpm * 0.72, rpm * 1.07, cylinders, 1.0)
    time_axis = np.linspace(-1, 1, len(signal), dtype=np.float32)
    distance = 0.18 + np.abs(time_axis)
    signal *= (0.23 / distance) * np.exp(-(time_axis * 0.75) ** 2)
    return fade(signal.astype(np.float32), 0.08, 0.18)


def tire(rng: np.random.Generator, duration: float, pitch: float = 1.0) -> np.ndarray:
    length = max(1, round(duration * RATE))
    time_axis = np.arange(length, dtype=np.float32) / RATE
    noise = rng.standard_normal(length).astype(np.float32)
    hiss = noise - moving_average(noise, max(5, round(31 / pitch)))
    tone = np.sin(2 * math.pi * (920 * pitch + 170 * np.sin(time_axis * 4.2)) * time_axis)
    envelope = np.clip(
        np.sin(np.linspace(0, math.pi, length, dtype=np.float32)), 0.0, 1.0
    ) ** 0.7
    return np.tanh((hiss * 0.28 + tone * 0.16) * envelope * 1.3).astype(np.float32)


def impact(rng: np.random.Generator, duration: float, weight: float) -> np.ndarray:
    length = max(1, round(duration * RATE))
    time_axis = np.arange(length, dtype=np.float32) / RATE
    boom = np.sin(2 * math.pi * (44 + 21 * np.exp(-time_axis * 9)) * time_axis)
    metal = rng.standard_normal(length).astype(np.float32)
    metal -= moving_average(metal, 17)
    ring = np.sin(2 * math.pi * 630 * time_axis) + 0.45 * np.sin(2 * math.pi * 1180 * time_axis)
    envelope = np.exp(-time_axis * (5.0 / max(weight, 0.2)))
    signal = (boom * 0.74 + metal * 0.27 + ring * 0.09) * envelope * weight
    return fade(np.tanh(signal).astype(np.float32), 0.002, min(0.12, duration / 3))


def horn(duration: float, frequency: float) -> np.ndarray:
    length = round(duration * RATE)
    time_axis = np.arange(length, dtype=np.float32) / RATE
    signal = (
        np.sin(2 * math.pi * frequency * time_axis) * 0.70
        + np.sin(2 * math.pi * frequency * 1.505 * time_axis) * 0.24
        + np.sin(2 * math.pi * frequency * 2.01 * time_axis) * 0.11
    )
    wobble = 0.94 + 0.06 * np.sin(2 * math.pi * 1.8 * time_axis)
    return fade(np.tanh(signal * wobble).astype(np.float32), 0.18, 0.42)


def click(duration: float, frequency: float) -> np.ndarray:
    length = max(1, round(duration * RATE))
    time_axis = np.arange(length, dtype=np.float32) / RATE
    return (np.sin(2 * math.pi * frequency * time_axis) * np.exp(-time_axis * 45)).astype(np.float32)


def read_take(path: Path, duration: float, offset: float) -> np.ndarray:
    command = [
        *FFMPEG,
        "-ss",
        f"{offset:.4f}",
        "-i",
        str(path),
        "-vn",
        "-t",
        f"{duration:.4f}",
        "-af",
        "highpass=f=55,lowpass=f=14500,aresample=48000",
        "-ar",
        str(RATE),
        "-ac",
        "2",
        "-f",
        "f32le",
        "-",
    ]
    raw = run(command, capture=True).stdout
    return np.frombuffer(raw, dtype="<f4").copy().reshape(-1, 2)


def subtitles() -> list[tuple[float, float]]:
    pattern = re.compile(
        r"(\d\d):(\d\d):(\d\d),(\d\d\d) --> (\d\d):(\d\d):(\d\d),(\d\d\d)"
    )
    cues = []
    for match in pattern.finditer(SUBTITLES.read_text(encoding="utf-8")):
        values = list(map(int, match.groups()))
        start = values[0] * 3600 + values[1] * 60 + values[2] + values[3] / 1000
        end = values[4] * 3600 + values[5] * 60 + values[6] + values[7] / 1000
        cues.append((start, end))
    return cues


def add_location_beds(stage: SoundStage, rng: np.random.Generator) -> None:
    for start in np.arange(0, SECONDS, 5.0):
        duration = min(5.15, SECONDS - start)
        wind = shaped_noise(rng, duration, 420, 3600)
        level = -36 if start < 45 or start >= 253 else -43
        stage.add(fade(wind, 0.7, 0.7), float(start), level, pan=float(rng.uniform(-0.28, 0.28)))
    for start in np.arange(0, 45, 7.0):
        rain = shaped_noise(rng, 7.4, 19, 190)
        stage.add(fade(rain, 0.8, 0.8), float(start), -39.5, pan=float(rng.uniform(-0.35, 0.35)))
    for start in np.arange(253, 300, 9.0):
        sea = shaped_noise(rng, min(9.5, 300 - start), 75, 850)
        stage.add(fade(sea, 1.0, 1.0), float(start), -37.0, pan=-0.2)


def add_generated_production(stage: SoundStage) -> None:
    shots = json.loads((CONTINUITY / "shots.json").read_text(encoding="utf-8"))
    edits = json.loads((REDLINE / "edit.json").read_text(encoding="utf-8"))
    for shot in shots:
        old = shot.get("old") or []
        if not old:
            continue
        source = edits[int(old[0]) - 1]["take"]
        path = TAKES / f"{source}.mp4"
        if not path.exists():
            continue
        duration = float(shot["end"] - shot["start"])
        offset = ((int(shot["n"]) * 0.271) % max(0.12, 5.82 - duration))
        audio = read_take(path, duration, offset)
        # Generated take audio is useful room texture but may contain artifacts.
        # It remains deliberately below the designed effects and dialogue.
        stage.add_stereo(audio, float(shot["start"]), -23.5 if 45 <= shot["start"] < 253 else -27.0)
        stage.sources[source] = stage.sources.get(source, 0) + 1


def add_vehicle_story(stage: SoundStage, rng: np.random.Generator) -> None:
    # Departure and the five-car road.  Each car has a distinct firing order and pan.
    for start, end, rpm0, rpm1, cylinders, pan, level in (
        (30, 51, 900, 4800, 8, -0.45, -25),
        (34, 51, 1100, 5400, 10, 0.25, -25),
        (37, 51, 1200, 5200, 12, 0.55, -24),
        (45, 75, 3300, 6900, 12, -0.28, -21),
        (45, 87, 2800, 6500, 8, 0.32, -23),
        (51, 87, 2500, 6100, 6, 0.63, -24),
        (51, 80, 2200, 5900, 8, -0.66, -22),
        (51, 87, 1900, 5600, 8, 0.76, -23),
        (87, 131, 3200, 7100, 12, -0.42, -20),
        (87, 115, 2800, 6400, 8, 0.54, -22),
        (96, 127, 3000, 7200, 10, 0.20, -21),
        (127, 177, 3100, 7300, 8, -0.24, -20),
        (127, 177, 2600, 6800, 8, 0.31, -22),
        (177, 209, 3900, 7600, 12, -0.35, -19),
        (177, 209, 3300, 7100, 8, 0.37, -21),
        (181, 209, 3600, 7400, 10, 0.65, -20),
        (209, 253, 3900, 7800, 12, -0.52, -18.5),
        (209, 253, 3600, 7300, 10, 0.02, -20),
        (209, 253, 3400, 7000, 8, 0.55, -20.5),
        (253, 268, 4000, 1200, 12, -0.35, -21),
        (253, 268, 3600, 1000, 10, 0.10, -23),
        (253, 268, 3300, 900, 8, 0.48, -23),
    ):
        stage.add(engine(rng, end - start, rpm0, rpm1, cylinders), start, level, pan)

    # The white-stripe SUV completes the pass before the camera cuts.
    overtaking = pass_by(rng, 13.2, 5700, 8)
    stage.add(overtaking, 58.0, -15.5, pan=-0.92, pan_end=0.16)
    stage.add(shaped_noise(rng, 0.82, 8, 54), 67.1, -22, pan=-0.25)
    # It then climbs left after yellow.  The pitch remains audible above red.
    stage.add(engine(rng, 9.7, 5400, 6900, 8), 70.0, -18.5, pan=-0.52, pan_end=-0.78)
    # The amber-lamp SUV commits to blue's right-side freight lane.
    amber = pass_by(rng, 6.5, 5100, 8)
    stage.add(amber, 80.4, -17.5, pan=0.05, pan_end=0.88)
    stage.add(tire(rng, 0.72, 0.84), 84.9, -21, pan=0.75)
    # Rail joints establish the freight-yard path without covering radio calls.
    for time in (84.0, 84.58, 85.17, 85.76, 86.35):
        stage.add(click(0.13, 118), time, -26, pan=0.55)

    # Freight split and stopped attacker.
    stage.add(tire(rng, 2.8, 0.82), 105.7, -18, pan=0.65, pan_end=0.88)
    for time in (108.2, 109.25, 110.3, 111.35):
        stage.add(impact(rng, 0.22, 0.16), time, -30, pan=0.7)
    stage.add(horn(1.35, 210), 109.0, -26, pan=0.78)

    # Tunnel, mirror scrape and exit.
    tunnel = engine(rng, 46.0, 4000, 7000, 12)
    stage.room(tunnel, 131.0, -21, -0.12, 0.92)
    scrape = tire(rng, 1.65, 1.5)
    stage.room(scrape, 165.2, -14.5, 0.9, 0.95)
    for time in (165.48, 165.78, 166.07, 166.36):
        stage.add(impact(rng, 0.22, 0.25), time, -19, pan=0.94)

    # Construction barrier hit and one readable rollover.
    stage.add(tire(rng, 2.05, 1.22), 197.4, -15.8, pan=0.25, pan_end=0.79)
    stage.add(impact(rng, 1.18, 1.0), 199.72, -8.5, pan=0.76)
    for time, level, pan in ((202.22, -9.0, 0.72), (203.34, -11.5, 0.45), (204.55, -13.5, 0.70)):
        stage.add(impact(rng, 0.9, 0.82), time, level, pan)
    stage.add(shaped_noise(rng, 3.5, 13, 230), 202.3, -18.5, pan=0.68)
    stage.add(click(0.18, 1600), 206.6, -24, pan=0.55)

    # Bridge braking and grey-car spin after all three heroes clear it.
    stage.add(tire(rng, 1.2, 0.78), 242.2, -21, pan=0.05)
    stage.add(tire(rng, 4.1, 1.08), 245.7, -13.5, pan=0.10, pan_end=0.82)
    stage.add(impact(rng, 1.0, 0.74), 252.15, -10.8, pan=0.82)
    stage.add(shaped_noise(rng, 2.0, 9, 160), 250.7, -20, pan=0.66)

    # Arrival, brakes, doors and footsteps.
    for start, pan in ((260.6, -0.38), (262.1, 0.02), (263.2, 0.48)):
        stage.add(tire(rng, 0.8, 0.48), start, -25, pan)
        stage.add(click(0.22, 95), start + 1.18, -24, pan)
    for start, pan in ((268.9, -0.25), (269.36, 0.1), (269.82, 0.48)):
        stage.add(impact(rng, 0.28, 0.25), start, -23, pan)
    for time in np.arange(270.2, 280.0, 0.56):
        stage.add(impact(rng, 0.18, 0.11), float(time), -30, pan=float(-0.3 + (time % 1.8) / 3))


def add_props_and_port(stage: SoundStage, rng: np.random.Generator) -> None:
    # Box clasps, memory-card actions and read-only unit cues.
    for time, pan in ((13.55, -0.2), (14.02, 0.22), (17.38, 0.0), (18.05, 0.1), (21.15, 0.0),
                      (34.82, 0.35), (138.42, -0.08), (268.34, -0.12), (275.25, 0.18)):
        stage.add(click(0.16, 1400), time, -24, pan)
    stage.add(click(0.08, 2400), 18.23, -27, 0.0)
    stage.add(click(0.08, 2400), 268.52, -26, -0.1)
    # Opening and departure ferry identity is two short horns and one long horn.
    stage.add(horn(0.75, 83), 1.15, -23, -0.65)
    stage.add(horn(0.75, 83), 2.22, -23, -0.65)
    stage.add(horn(1.8, 78), 3.32, -21, -0.65)
    stage.add(horn(2.7, 76), 257.2, -18.5, -0.72)
    stage.add(horn(1.1, 94), 292.3, -23, -0.63)
    # Mooring rope and gulls at the final handoff.
    stage.add(shaped_noise(rng, 2.2, 54, 540), 287.2, -29, pan=-0.65)
    for time, pan, frequency in ((258.7, -0.6, 1660), (274.2, 0.35, 1940), (289.7, -0.22, 1740), (294.1, 0.52, 2050)):
        call = horn(0.38, frequency)
        stage.add(call, time, -34, pan)


def write_production(stage: SoundStage, target: Path, cues: list[tuple[float, float]]) -> dict[str, float]:
    target.parent.mkdir(parents=True, exist_ok=True)
    peak = 0.0
    rms_sum = 0.0
    samples = 0
    with wave.open(str(target), "wb") as output:
        output.setparams((2, 2, RATE, 0, "NONE", ""))
        chunk_frames = RATE * 2
        for first in range(0, FRAMES, chunk_frames):
            last = min(FRAMES, first + chunk_frames)
            block = np.array(stage.audio[first:last], dtype=np.float32)
            times = np.arange(first, last, dtype=np.float32) / RATE
            gain = np.ones(last - first, dtype=np.float32)
            for cue_start, cue_end in cues:
                left = max(cue_start - 0.12, first / RATE)
                right = min(cue_end + 0.18, last / RATE)
                if right > left:
                    gain[(times >= left) & (times <= right)] *= np.float32(db(-5.5))
            block *= gain[:, None]
            block = np.tanh(block * 1.08) / 1.08
            peak = max(peak, float(np.max(np.abs(block))))
            rms_sum += float(np.sum(block.astype(np.float64) ** 2))
            samples += block.size
            output.writeframesraw(np.int16(np.clip(block, -1, 1) * 32767).tobytes())
    return {
        "peak_dbfs": round(20 * math.log10(max(peak, 1e-9)), 2),
        "rms_dbfs": round(10 * math.log10(max(rms_sum / samples, 1e-12)), 2),
    }


def loudness(path: Path) -> dict[str, float]:
    command = [
        *FFMPEG,
        "-loglevel",
        "info",
        "-i",
        str(path),
        "-af",
        "loudnorm=I=-16:LRA=11:TP=-1.5:print_format=json",
        "-f",
        "null",
        "-",
    ]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    match = re.search(r"\{\s*\"input_i\".*?\}", result.stderr, re.DOTALL)
    if not match:
        raise RuntimeError("FFmpeg did not return loudness measurements")
    values = json.loads(match.group())
    return {
        "integrated_lufs": float(values["input_i"]),
        "loudness_range_lu": float(values["input_lra"]),
        "true_peak_dbfs": float(values["input_tp"]),
    }


def media_duration(path: Path) -> float:
    value = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        text=True,
    )
    return float(value.strip())


def render() -> None:
    for required in (READTHROUGH, SUBTITLES, CONTINUITY / "shots.json", REDLINE / "edit.json"):
        if not required.is_file():
            raise FileNotFoundError(required)
    if abs(media_duration(READTHROUGH) - SECONDS) > 0.025:
        raise ValueError("read-through must be exactly 300 seconds")

    OUTPUTS.mkdir(parents=True, exist_ok=True)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    buffer_path = RUNTIME / "production.f32"
    stage = SoundStage(buffer_path)
    try:
        add_location_beds(stage, rng)
        add_generated_production(stage)
        add_vehicle_story(stage, rng)
        add_props_and_port(stage, rng)
        stage.audio.flush()
        production_stats = write_production(stage, OUTPUTS / "production.wav", subtitles())
        source_counts = dict(sorted(stage.sources.items()))
    finally:
        stage.close()
        buffer_path.unlink(missing_ok=True)

    mix = OUTPUTS / "mix.wav"
    run(
        [
            *FFMPEG,
            "-y",
            "-i",
            str(READTHROUGH),
            "-i",
            str(OUTPUTS / "production.wav"),
            "-filter_complex",
            "[0:a]volume=-0.6dB[base];[1:a]volume=-1.8dB[fx];"
            "[base][fx]amix=inputs=2:normalize=0:dropout_transition=0,"
            "loudnorm=I=-16:LRA=11:TP=-1.5,"
            "alimiter=limit=0.841:attack=5:release=80:level=false:latency=true,"
            "atrim=0:300,afade=t=in:d=0.18,afade=t=out:st=299.0:d=1.0[mix]",
            "-map",
            "[mix]",
            "-ar",
            str(RATE),
            "-ac",
            "2",
            "-c:a",
            "pcm_s24le",
            str(mix),
        ]
    )
    duration = media_duration(mix)
    if abs(duration - SECONDS) > 0.025:
        raise ValueError(f"mix duration is {duration:.3f} seconds")
    measurement = loudness(mix)
    if measurement["true_peak_dbfs"] > -0.8:
        raise ValueError(f"unsafe true peak {measurement['true_peak_dbfs']:.2f} dBFS")
    if not -17.0 <= measurement["integrated_lufs"] <= -14.5:
        raise ValueError(f"unexpected integrated loudness {measurement['integrated_lufs']:.2f} LUFS")

    focus = OUTPUTS / "focus-51-87.m4a"
    run(
        [
            *FFMPEG,
            "-y",
            "-ss",
            "51",
            "-t",
            "36",
            "-i",
            str(mix),
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            str(focus),
        ]
    )

    report = {
        "duration_seconds": duration,
        "sample_rate": RATE,
        "channels": 2,
        "seed": SEED,
        "dialogue_duck_db": -5.5,
        "source_readthrough": {
            "path": str(READTHROUGH.relative_to(ROOT)),
            "sha256": digest(READTHROUGH),
        },
        "generated_take_sources": source_counts,
        "production": {
            "path": str((OUTPUTS / "production.wav").relative_to(ROOT)),
            "sha256": digest(OUTPUTS / "production.wav"),
            **production_stats,
        },
        "mix": {
            "path": str(mix.relative_to(ROOT)),
            "sha256": digest(mix),
            **measurement,
        },
        "focus_range_seconds": [51, 87],
        "focus_preview": {
            "path": str(focus.relative_to(ROOT)),
            "sha256": digest(focus),
            "duration_seconds": media_duration(focus),
        },
        "focus_design": [
            "white-stripe SUV audibly completes its pass from 58 to 71 seconds",
            "yellow and white-stripe engines climb to the left from 70 to 80 seconds",
            "amber-lamp SUV crosses to the right freight lane from 80 to 87 seconds",
        ],
    }
    (OUTPUTS / "sound-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    render()
