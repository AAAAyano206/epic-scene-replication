#!/usr/bin/env python3
"""Add frame-locked speed perspective to the existing 300-second programme mix."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import subprocess as sp
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-contact/sync/program.m4a"
CAPTIONS = ROOT / "research/2026-12-16-contact/sync/captions.tsv"
PLAN = ROOT / "research/2026-12-16-velocity/edit/plan.json"
SCRATCH = ROOT / ".runtime/velocity11/sound"
OUTPUT = HERE / "program.m4a"
RATE = 48_000
FPS = 24
SAMPLES_PER_FRAME = RATE // FPS
TOTAL_SAMPLES = 300 * RATE
SEED = 11_121_626
FFMPEG = [
    "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2",
    "-filter_threads", "1", "-filter_complex_threads", "1", "-y",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def db(value: float) -> float:
    return 10.0 ** (value / 20.0)


def fade(length: int, attack: float, release: float) -> np.ndarray:
    time = np.arange(length, dtype=np.float32) / RATE
    duration = length / RATE
    return np.minimum(1.0, time / max(attack, 1e-4)) * np.minimum(
        1.0, (duration - time) / max(release, 1e-4)
    ).clip(0.0, 1.0)


def spectral_filter(samples: np.ndarray, low: float, high: float) -> np.ndarray:
    """Raised-cosine frequency window, applied only to short event buffers."""
    axis = 0 if samples.ndim == 2 else -1
    spectrum = np.fft.rfft(samples, axis=axis)
    frequencies = np.fft.rfftfreq(len(samples), 1.0 / RATE)
    low_width = max(12.0, low * 0.38)
    high_width = max(80.0, high * 0.18)
    response = np.ones_like(frequencies)
    response[frequencies <= max(0.0, low - low_width)] = 0.0
    rising = (frequencies > low - low_width) & (frequencies < low)
    response[rising] = 0.5 - 0.5 * np.cos(
        np.pi * (frequencies[rising] - (low - low_width)) / low_width
    )
    response[frequencies >= high + high_width] = 0.0
    falling = (frequencies > high) & (frequencies < high + high_width)
    response[falling] = 0.5 + 0.5 * np.cos(
        np.pi * (frequencies[falling] - high) / high_width
    )
    shaped = spectrum * (response[:, None] if samples.ndim == 2 else response)
    return np.fft.irfft(shaped, n=len(samples), axis=axis).astype(np.float32)


def band(noise: np.ndarray, low: float, high: float, order: int = 3) -> np.ndarray:
    del order
    return spectral_filter(noise, low, high)


def lowpass(samples: np.ndarray, cutoff: float, order: int = 3) -> np.ndarray:
    del order
    return spectral_filter(samples, 0.0, cutoff)


def unit(samples: np.ndarray) -> np.ndarray:
    peak = float(np.sqrt(np.mean(samples.astype(np.float64) ** 2)))
    return samples / max(peak, 1e-7)


def pan(samples: np.ndarray, position: np.ndarray) -> np.ndarray:
    """Equal-power stereo panning, where -1 is left and +1 is right."""
    angle = (np.clip(position, -1.0, 1.0) + 1.0) * np.pi / 4.0
    return np.column_stack((samples * np.cos(angle), samples * np.sin(angle))).astype(np.float32)


def speech_gain(first: int, length: int) -> np.ndarray:
    gain = np.ones(length, dtype=np.float32)
    with CAPTIONS.open(newline="", encoding="utf-8-sig") as source:
        rows = list(csv.DictReader(source, delimiter="\t"))
    for row in rows:
        begin = round(float(row["start"]) * RATE) - first
        end = round(float(row["end"]) * RATE) - first
        if end <= 0 or begin >= length:
            continue
        lo, hi = max(0, begin), min(length, end)
        gain[lo:hi] = np.minimum(gain[lo:hi], db(-5.5))
        edge = round(0.08 * RATE)
        if lo:
            a = max(0, lo - edge)
            gain[a:lo] = np.minimum(gain[a:lo], np.linspace(1.0, db(-5.5), lo - a))
        if hi < length:
            b = min(length, hi + edge)
            gain[hi:b] = np.minimum(gain[hi:b], np.linspace(db(-5.5), 1.0, b - hi))
    return gain


def intermittent(rng: np.random.Generator, duration: float, spacing: float) -> np.ndarray:
    points = np.arange(0.0, duration + spacing * 2.0, spacing)
    values = rng.uniform(0.28, 1.0, len(points)).astype(np.float32)
    return np.interp(np.arange(round(duration * RATE)) / RATE, points, values).astype(np.float32)


def pressure_pass(
    rng: np.random.Generator,
    duration: float,
    direction: int,
    intensity: float,
    closest: float,
) -> np.ndarray:
    length = round(duration * RATE)
    time = np.arange(length, dtype=np.float32) / RATE
    phase = time / duration
    closest = float(np.clip(closest, 0.2, 0.8))
    distance = np.sqrt(0.015 + ((phase - closest) / 0.27) ** 2)
    proximity = (1.0 / distance)
    proximity /= proximity.max()
    raw = rng.standard_normal(length).astype(np.float32)
    body = unit(band(raw, 38, 180)) * (0.46 + 0.54 * intensity)
    air = unit(band(np.roll(raw, 117), 170, 1550)) * 0.52
    grit = unit(band(np.roll(raw, 311), 1900, 7200)) * 0.13
    modulation = intermittent(rng, duration, 0.043)
    mono = (body + air + grit * modulation) * proximity * fade(length, 0.10, 0.34)
    # The pressure front is asymmetric. The tail is noisy spray, not a pitched whistle.
    tail = np.exp(-np.maximum(0.0, phase - closest) / 0.20)
    mono += unit(band(np.roll(raw, 701), 260, 3900)) * 0.17 * tail * (phase > closest)
    start, finish = (-0.86, 0.86) if direction < 0 else (0.86, -0.86)
    position = np.interp(phase, [0.0, closest, 1.0], [start, 0.08 * -direction, finish])
    return pan(mono, position)


def wheel(rng: np.random.Generator, duration: float, direction: int, intensity: float) -> np.ndarray:
    length = round(duration * RATE)
    time = np.arange(length, dtype=np.float32) / RATE
    raw = rng.standard_normal(length).astype(np.float32)
    tread = unit(band(raw, 55, 620))
    water = unit(band(np.roll(raw, 263), 700, 7200))
    pulse_hz = 13.0 + 9.0 * time / max(duration, 0.1)
    pulses = 0.70 + 0.30 * np.maximum(0.0, np.sin(2 * np.pi * pulse_hz * time))
    mono = (0.62 * tread * pulses + 0.18 * water * intermittent(rng, duration, 0.025))
    mono *= fade(length, 0.05, 0.11) * (0.72 + 0.28 * intensity)
    # One road seam. It has suspension/body energy and a short spray response.
    seam = min(length - 1, round(length * 0.66))
    hit_len = min(round(0.19 * RATE), length - seam)
    if hit_len > 0:
        hit = unit(band(rng.standard_normal(hit_len).astype(np.float32), 42, 310))
        hit *= np.exp(-np.arange(hit_len, dtype=np.float32) / (RATE * 0.047))
        mono[seam : seam + hit_len] += 0.52 * hit
    position = np.full(length, 0.36 if direction < 0 else -0.36, dtype=np.float32)
    return pan(mono, position)


def spray(rng: np.random.Generator, duration: float, direction: int, intensity: float) -> np.ndarray:
    """Short tyre-water events with a distinct stochastic contour on every cue."""
    length = round(duration * RATE)
    time = np.arange(length, dtype=np.float32) / RATE
    phase = time / max(duration, 1e-4)
    raw = rng.standard_normal(length).astype(np.float32)
    tread = unit(band(raw, 62 + rng.uniform(-8, 17), 490 + rng.uniform(-35, 80)))
    drops = unit(band(np.roll(raw, int(rng.integers(61, 419))), 900, 6900 + rng.uniform(-700, 900)))
    control_time = np.linspace(0.0, 1.0, int(rng.integers(6, 10)))
    control = rng.uniform(0.13, 1.0, len(control_time)).astype(np.float32)
    envelope = np.interp(phase, control_time, control).astype(np.float32)
    onset = np.exp(-((phase - rng.uniform(0.28, 0.58)) / rng.uniform(0.13, 0.24)) ** 2)
    mono = 0.29 * tread + 0.36 * drops * envelope + 0.22 * drops * onset
    mono *= fade(length, 0.025, 0.09) * intensity
    position = np.full(length, -0.27 if direction > 0 else 0.27, dtype=np.float32)
    position += np.linspace(0.08 * direction, -0.08 * direction, length, dtype=np.float32)
    return pan(mono, position)


def wide(rng: np.random.Generator, duration: float, intensity: float) -> np.ndarray:
    length = round(duration * RATE)
    time = np.arange(length, dtype=np.float32) / RATE
    raw = rng.standard_normal(length).astype(np.float32)
    mist = unit(band(raw, 75, 520)) * 0.40 + unit(band(np.roll(raw, 97), 900, 3400)) * 0.07
    # Two distant cars accelerate without becoming close-miked.
    rise = np.interp(time / duration, [0.0, 0.25, 0.72, 1.0], [0.46, 0.68, 0.86, 0.48])
    mist *= rise * fade(length, 0.15, 0.28) * intensity
    left = mist * (0.71 + 0.06 * np.sin(2 * np.pi * 0.63 * time))
    right = np.roll(mist, 43) * (0.71 + 0.06 * np.sin(2 * np.pi * 0.57 * time + 1.2))
    return np.column_stack((left, right)).astype(np.float32)


def render_event(event: dict, rng: np.random.Generator) -> np.ndarray:
    duration = event["duration_frames"] / FPS
    direction = int(event["direction"])
    intensity = float(event["intensity"])
    kind = event["kind"]
    if kind == "wheel":
        result = wheel(rng, duration, direction, intensity)
    elif kind in {"pass", "pier_pass"}:
        closest = (
            (int(event["closest_frame"]) - int(event["frame"])) / int(event["duration_frames"])
            if "closest_frame" in event
            else 0.58
        )
        result = pressure_pass(rng, duration, direction, intensity, closest)
        if kind == "pier_pass":
            # A short concrete reflection follows the car without becoming a second pass.
            delay = min(len(result) - 1, round(0.083 * RATE))
            reflected = np.zeros_like(result)
            reflected[delay:] = lowpass(result[:-delay], 2100)[:, ::-1]
            result += reflected * db(-14.0)
    elif kind == "wide":
        result = wide(rng, duration, intensity)
    elif kind == "spray":
        result = spray(rng, duration, direction, intensity)
    else:
        raise ValueError(f"unknown kind {kind!r}")
    first = int(event["frame"]) * SAMPLES_PER_FRAME
    result *= speech_gain(first, len(result))[:, None]
    result *= db(float(event["gain_db"]))
    return result


def read_cues() -> dict:
    cues = json.loads((HERE / "cues.json").read_text(encoding="utf-8"))
    assert cues["picture_fps"] == FPS and cues["sample_rate"] == RATE
    events = cues["events"]
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    assert events and len({event["name"] for event in events}) == len(events)
    for event in events:
        assert event["frame"] >= 0 and event["duration_frames"] > 0
        assert event["frame"] + event["duration_frames"] <= FPS * 300
        assert event["direction"] in (-1, 0, 1)
        assert 0.0 < float(event["intensity"]) <= 1.5
        matching = [row for row in plan if int(row["orig"]) == int(event["shot"])]
        first = int(event["frame"])
        last = first + int(event["duration_frames"])
        assert any(int(row["at"]) <= first and last <= int(row["at"]) + int(row["frames"]) for row in matching), (
            event["name"], [(row["at"], row["frames"]) for row in matching]
        )
        if event["kind"] in {"pass", "pier_pass"}:
            closest = int(event["closest_frame"])
            assert event["frame"] <= closest < event["frame"] + event["duration_frames"]
    return cues


def main() -> None:
    SCRATCH.mkdir(parents=True, exist_ok=True, mode=0o700)
    cues = read_cues()
    effects_path = SCRATCH / "velocity-effects.f32"
    with effects_path.open("wb") as target:
        target.truncate(TOTAL_SAMPLES * 2 * 4)
    effects = np.memmap(effects_path, dtype="<f4", mode="r+", shape=(TOTAL_SAMPLES, 2))
    effects[:] = 0.0
    rng = np.random.default_rng(SEED)
    records = []
    for event in cues["events"]:
        samples = render_event(event, rng)
        first = int(event["frame"]) * SAMPLES_PER_FRAME
        last = first + len(samples)
        effects[first:last] += samples
        records.append({
            "name": event["name"], "kind": event["kind"], "frame": event["frame"],
            "duration_frames": event["duration_frames"], "first_sample": first,
            "last_sample_exclusive": last,
            "peak": round(float(np.max(np.abs(samples))), 7),
            "rms_dbfs": round(20 * math.log10(max(float(np.sqrt(np.mean(samples ** 2))), 1e-9)), 3),
        })
    effects.flush()
    effect_flac = SCRATCH / "velocity-effects.flac"
    sp.run(FFMPEG + [
        "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", str(effects_path),
        "-c:a", "flac", "-sample_fmt", "s32", str(effect_flac),
    ], check=True)
    # Only the added layer is limited. The V10.2 programme remains at unity.
    sp.run(FFMPEG + [
        "-i", str(SOURCE), "-i", str(effect_flac), "-filter_complex",
        "[1:a]alimiter=limit=0.88:attack=5:release=60[s];[0:a][s]amix=inputs=2:duration=first:normalize=0,atrim=end_sample=14400000[out]",
        "-map", "[out]", "-c:a", "aac", "-b:a", "256k", "-ar", str(RATE),
        "-movflags", "+faststart", str(OUTPUT),
    ], check=True)
    report = {
        "source": {"path": str(SOURCE.relative_to(ROOT)), "sha256": sha256(SOURCE)},
        "cues_sha256": sha256(HERE / "cues.json"),
        "edit_plan_sha256": sha256(PLAN),
        "seed": SEED,
        "events": records,
        "output": {"path": str(OUTPUT.relative_to(ROOT)), "sha256": sha256(OUTPUT), "bytes": OUTPUT.stat().st_size},
    }
    (HERE / "build.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
