#!/usr/bin/env python3
"""Render the original 300-second score and optional editorial mix for 潮汐线.

Only NumPy and ffmpeg are required.  The score is written in bounded-memory
chunks and contains no sampled or pre-existing music.  Every random decision is
seeded by timeline.json, so the render is reproducible until the cut is locked.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import resource
import shutil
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
DEFAULT_OUTPUT = REPO / ".runtime" / "redline-music"
STEM_NAMES = ("rhythm", "low", "harmony", "theme")


def amplitude(decibels: float) -> float:
    return 10.0 ** (decibels / 20.0)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def midi_frequency(note: float) -> float:
    return 440.0 * 2.0 ** ((note - 69.0) / 12.0)


def equal_power_pan(pan: float) -> tuple[float, float]:
    angle = (float(np.clip(pan, -1.0, 1.0)) + 1.0) * math.pi / 4.0
    return math.cos(angle), math.sin(angle)


def fade_envelope(
    length: int,
    rate: int,
    attack: float,
    release: float,
    attack_curve: float = 1.0,
    release_curve: float = 1.0,
) -> np.ndarray:
    result = np.ones(length, dtype=np.float32)
    attack_frames = min(length, max(1, round(attack * rate)))
    release_frames = min(length, max(1, round(release * rate)))
    result[:attack_frames] *= np.linspace(0, 1, attack_frames, dtype=np.float32) ** attack_curve
    result[-release_frames:] *= np.linspace(1, 0, release_frames, dtype=np.float32) ** release_curve
    return result


def smooth_noise(rng: np.random.Generator, length: int, width: int) -> np.ndarray:
    noise = rng.standard_normal(length + width).astype(np.float32)
    cumulative = np.cumsum(noise, dtype=np.float64)
    filtered = (cumulative[width:] - cumulative[:-width]) / math.sqrt(width)
    filtered = filtered[:length].astype(np.float32)
    peak = float(np.max(np.abs(filtered)))
    return filtered / max(peak, 1e-6)


class StemStore:
    """Disk-backed stems keep the resident set below the local memory limit."""

    def __init__(self, directory: Path, frames: int, rate: int) -> None:
        self.directory = directory
        self.frames = frames
        self.rate = rate
        directory.mkdir(parents=True, exist_ok=True)
        self.arrays: dict[str, np.memmap] = {}
        for name in STEM_NAMES:
            path = directory / f"{name}.f32"
            array = np.memmap(path, dtype="<f4", mode="w+", shape=(frames, 2))
            array[:] = 0
            self.arrays[name] = array

    def add_mono(
        self,
        stem: str,
        signal: np.ndarray,
        start_seconds: float,
        pan: float = 0.0,
        gain: float = 1.0,
        pan_end: float | None = None,
    ) -> None:
        start = round(start_seconds * self.rate)
        if start >= self.frames or start + len(signal) <= 0:
            return
        source_start = max(0, -start)
        target_start = max(0, start)
        count = min(len(signal) - source_start, self.frames - target_start)
        if count <= 0:
            return
        mono = signal[source_start : source_start + count] * np.float32(gain)
        target = self.arrays[stem][target_start : target_start + count]
        if pan_end is None or abs(pan_end - pan) < 1e-5:
            left, right = equal_power_pan(pan)
            target[:, 0] += mono * left
            target[:, 1] += mono * right
        else:
            positions = np.linspace(pan, pan_end, count, dtype=np.float32)
            angles = (positions + 1.0) * (math.pi / 4.0)
            target[:, 0] += mono * np.cos(angles)
            target[:, 1] += mono * np.sin(angles)

    def add_room(
        self,
        stem: str,
        signal: np.ndarray,
        start_seconds: float,
        pan: float,
        gain: float,
        room: float = 0.35,
    ) -> None:
        self.add_mono(stem, signal, start_seconds, pan, gain)
        for delay, reflection_gain, reflection_pan in (
            (0.071, 0.22, -pan * 0.45),
            (0.113, 0.16, pan * 0.25),
            (0.173, 0.11, -pan * 0.20),
            (0.257, 0.07, pan * 0.10),
        ):
            self.add_mono(
                stem,
                signal,
                start_seconds + delay * (0.8 + room * 0.5),
                reflection_pan,
                gain * reflection_gain * room,
            )

    def flush(self) -> None:
        for array in self.arrays.values():
            array.flush()

    def close(self) -> None:
        for array in self.arrays.values():
            array.flush()
            array._mmap.close()
        self.arrays.clear()


def sine_partials(
    frequency: float,
    duration: float,
    rate: int,
    partials: Iterable[tuple[float, float]],
    detune_cents: float = 0.0,
    vibrato_hz: float = 0.0,
    vibrato_cents: float = 0.0,
) -> np.ndarray:
    length = max(1, round(duration * rate))
    time_axis = np.arange(length, dtype=np.float64) / rate
    base_frequency = frequency * 2.0 ** (detune_cents / 1200.0)
    phase = 2 * math.pi * base_frequency * time_axis
    if vibrato_hz and vibrato_cents:
        phase += (base_frequency * vibrato_cents / 1200.0 / vibrato_hz) * np.sin(
            2 * math.pi * vibrato_hz * time_axis
        )
    result = np.zeros(length, dtype=np.float32)
    for ratio, level in partials:
        result += np.sin(phase * ratio).astype(np.float32) * np.float32(level)
    return result


def string_note(
    frequency: float,
    duration: float,
    rate: int,
    rng: np.random.Generator,
    articulation: str,
) -> np.ndarray:
    if articulation == "short":
        attack, release = 0.025, min(0.34, duration * 0.55)
        partials = ((1, 0.72), (2, 0.25), (3, 0.12), (4, 0.05))
    else:
        attack, release = min(0.75, duration * 0.22), min(1.3, duration * 0.32)
        partials = ((1, 0.68), (2, 0.23), (3, 0.11), (4, 0.045), (5, 0.02))
    ensemble = np.zeros(max(1, round(duration * rate)), dtype=np.float32)
    for cents, weight, vibrato_rate in ((-7.0, 0.28, 4.7), (0.0, 0.48, 5.1), (6.2, 0.27, 5.35)):
        ensemble += sine_partials(
            frequency,
            duration,
            rate,
            partials,
            cents,
            vibrato_rate,
            4.5,
        ) * weight
    bow = smooth_noise(rng, len(ensemble), 23)
    ensemble = np.tanh(ensemble * 1.1 + bow * 0.028).astype(np.float32)
    ensemble *= fade_envelope(len(ensemble), rate, attack, release, 1.5, 1.25)
    return ensemble


def brass_note(frequency: float, duration: float, rate: int) -> np.ndarray:
    note = sine_partials(
        frequency,
        duration,
        rate,
        ((1, 0.72), (2, 0.36), (3, 0.22), (4, 0.12), (5, 0.07)),
        vibrato_hz=4.4,
        vibrato_cents=3.0,
    )
    length = len(note)
    time_axis = np.arange(length, dtype=np.float32) / rate
    bloom = 0.58 + 0.42 * np.minimum(1.0, time_axis / max(0.3, duration * 0.35))
    note = np.tanh(note * bloom * 0.8).astype(np.float32)
    note *= fade_envelope(length, rate, min(0.35, duration * 0.25), min(0.8, duration * 0.4))
    return note


def felt_note(frequency: float, duration: float, rate: int) -> np.ndarray:
    note = sine_partials(
        frequency,
        duration,
        rate,
        ((1, 0.85), (2, 0.18), (3, 0.08), (4, 0.035)),
    )
    time_axis = np.arange(len(note), dtype=np.float32) / rate
    note *= np.exp(-time_axis * (1.8 + 0.004 * frequency)).astype(np.float32)
    note *= fade_envelope(len(note), rate, 0.006, min(0.4, duration * 0.4), 0.35, 1.5)
    return note


def bass_note(frequency: float, duration: float, rate: int, drive: float) -> np.ndarray:
    note = sine_partials(frequency, duration, rate, ((1, 0.92), (2, 0.21), (3, 0.08)))
    time_axis = np.arange(len(note), dtype=np.float32) / rate
    note *= (0.82 + 0.18 * np.sin(2 * math.pi * 0.37 * time_axis)).astype(np.float32)
    note = np.tanh(note * drive).astype(np.float32)
    note *= fade_envelope(len(note), rate, 0.018, min(0.28, duration * 0.45), 0.8, 1.2)
    return note


def synth_pulse(frequency: float, duration: float, rate: int) -> np.ndarray:
    note = sine_partials(frequency, duration, rate, ((1, 0.74), (2, 0.22), (3, 0.07)))
    time_axis = np.arange(len(note), dtype=np.float32) / rate
    note *= np.exp(-time_axis * 7.2).astype(np.float32)
    note *= fade_envelope(len(note), rate, 0.004, min(0.16, duration * 0.4), 0.4, 1.5)
    return np.tanh(note * 0.9).astype(np.float32)


def kick(rate: int, rng: np.random.Generator, strength: float) -> np.ndarray:
    duration = 0.62
    length = round(duration * rate)
    time_axis = np.arange(length, dtype=np.float64) / rate
    frequency = 42.0 + 66.0 * np.exp(-time_axis * 24.0)
    phase = 2 * math.pi * np.cumsum(frequency) / rate
    body = np.sin(phase).astype(np.float32) * np.exp(-time_axis * 7.4).astype(np.float32)
    transient = smooth_noise(rng, length, 4) * np.exp(-time_axis * 48.0).astype(np.float32)
    return np.tanh((body * 0.92 + transient * 0.16) * strength).astype(np.float32)


def taiko(rate: int, rng: np.random.Generator, pitch: float, strength: float) -> np.ndarray:
    duration = 1.45
    length = round(duration * rate)
    time_axis = np.arange(length, dtype=np.float64) / rate
    instantaneous = pitch + pitch * 0.34 * np.exp(-time_axis * 17.0)
    phase = 2 * math.pi * np.cumsum(instantaneous) / rate
    body = (np.sin(phase) + 0.22 * np.sin(phase * 1.97)).astype(np.float32)
    body *= np.exp(-time_axis * 4.15).astype(np.float32)
    skin = smooth_noise(rng, length, 11) * np.exp(-time_axis * 24.0).astype(np.float32)
    return np.tanh((body * 0.76 + skin * 0.14) * strength).astype(np.float32)


def snare(rate: int, rng: np.random.Generator, strength: float) -> np.ndarray:
    duration = 0.54
    length = round(duration * rate)
    time_axis = np.arange(length, dtype=np.float32) / rate
    noise = rng.standard_normal(length).astype(np.float32)
    # Band-limit the wire component so the hit reads as a recorded drum rather
    # than a full-band digital noise burst.
    smoothed = np.convolve(
        noise,
        np.array((0.08, 0.19, 0.46, 0.19, 0.08), dtype=np.float32),
        mode="same",
    ).astype(np.float32)
    delayed = np.empty_like(smoothed)
    delayed[:29] = 0
    delayed[29:] = smoothed[:-29]
    bright = smoothed - delayed * 0.84
    body = np.sin(2 * math.pi * 177.0 * time_axis) * np.exp(-time_axis * 14.0)
    result = bright * np.exp(-time_axis * 10.2) * 0.24 + body * 0.38
    return np.tanh(result * strength).astype(np.float32)


def metallic_hit(rate: int, rng: np.random.Generator, strength: float) -> np.ndarray:
    duration = 2.2
    length = round(duration * rate)
    time_axis = np.arange(length, dtype=np.float32) / rate
    signal = np.zeros(length, dtype=np.float32)
    for frequency, level in ((163, 0.25), (241, 0.18), (397, 0.14), (683, 0.08), (1079, 0.045)):
        signal += np.sin(2 * math.pi * frequency * time_axis + rng.uniform(-math.pi, math.pi)) * level
    signal *= np.exp(-time_axis * 2.25).astype(np.float32)
    signal += smooth_noise(rng, length, 5) * np.exp(-time_axis * 15.0).astype(np.float32) * 0.08
    return np.tanh(signal * strength).astype(np.float32)


def riser(rate: int, rng: np.random.Generator, duration: float) -> np.ndarray:
    length = round(duration * rate)
    time_axis = np.arange(length, dtype=np.float32) / rate
    noise = smooth_noise(rng, length, 31)
    shape = (time_axis / duration) ** 2.2
    low = np.sin(2 * math.pi * (38 * time_axis + 4.2 * time_axis * time_axis))
    result = noise * shape * 0.22 + low.astype(np.float32) * shape * 0.12
    result *= fade_envelope(length, rate, duration * 0.3, 0.04, 1.4, 0.25)
    return result.astype(np.float32)


def schedule_theme(
    store: StemStore,
    start: float,
    bpm: float,
    root_midi: int,
    config: dict[str, Any],
    rng: np.random.Generator,
    voice: str,
    gain: float,
) -> None:
    beat = 60.0 / bpm
    cursor = start
    intervals = config["theme"]["motif_semitones"]
    durations = config["theme"]["motif_beats"]
    for index, (interval, beats) in enumerate(zip(intervals, durations)):
        duration = float(beats) * beat
        frequency = midi_frequency(root_midi + int(interval))
        if voice == "felt":
            note = felt_note(frequency, max(0.55, duration * 1.6), store.rate)
        elif voice == "brass":
            note = brass_note(frequency, max(0.6, duration * 1.25), store.rate)
        else:
            note = string_note(
                frequency,
                max(0.55, duration * 1.35),
                store.rate,
                rng,
                "long" if duration > beat * 0.7 else "short",
            )
        pan = -0.26 if index % 2 == 0 else 0.25
        store.add_room("theme", note, cursor, pan, gain, 0.42)
        cursor += duration


def schedule_harmony(
    store: StemStore,
    section: dict[str, Any],
    rng: np.random.Generator,
) -> None:
    start, end = float(section["start"]), float(section["end"])
    bpm, intensity = float(section["bpm"]), float(section["intensity"])
    beat = 60.0 / bpm
    bar = beat * 4
    progression = ((50, 53, 57), (46, 50, 53), (53, 57, 60), (48, 52, 55))
    bar_index = 0
    cursor = start
    while cursor < end - 0.25:
        chord = progression[bar_index % len(progression)]
        duration = min(bar * 1.15, end - cursor + 0.35)
        for note_index, midi in enumerate(chord):
            note = string_note(midi_frequency(midi), duration, store.rate, rng, "long")
            pan = (-0.62, 0.04, 0.58)[note_index]
            store.add_room("harmony", note, cursor, pan, 0.054 + 0.028 * intensity, 0.54)
        if intensity >= 0.7 and bar_index % 2 == 1:
            brass = brass_note(midi_frequency(chord[0] - 12), min(bar * 0.95, duration), store.rate)
            store.add_room("harmony", brass, cursor + beat * 0.25, 0.0, 0.046 * intensity, 0.72)
        cursor += bar
        bar_index += 1


def schedule_ostinato(
    store: StemStore,
    section: dict[str, Any],
    rng: np.random.Generator,
) -> None:
    start, end = float(section["start"]), float(section["end"])
    bpm, intensity = float(section["bpm"]), float(section["intensity"])
    beat = 60.0 / bpm
    if intensity < 0.38:
        return
    step = beat / (2 if intensity < 0.82 else 4)
    pattern = (50, 57, 53, 57, 50, 57, 48, 55)
    cursor, index = start + beat * 0.5, 0
    while cursor < end:
        note_duration = min(step * 0.92, 0.42)
        frequency = midi_frequency(pattern[index % len(pattern)] + (12 if intensity > 0.65 else 0))
        note = string_note(frequency, note_duration, store.rate, rng, "short")
        pan = -0.52 if index % 2 == 0 else 0.52
        store.add_room("harmony", note, cursor, pan, 0.024 + intensity * 0.026, 0.24)
        if intensity >= 0.55 and index % 2 == 0:
            pulse = synth_pulse(frequency / 2.0, max(step * 0.78, 0.16), store.rate)
            store.add_mono("low", pulse, cursor, -pan * 0.35, 0.055 + 0.028 * intensity)
        cursor += step
        index += 1


def schedule_bass_and_drums(
    store: StemStore,
    section: dict[str, Any],
    rng: np.random.Generator,
) -> None:
    start, end = float(section["start"]), float(section["end"])
    bpm, intensity = float(section["bpm"]), float(section["intensity"])
    beat = 60.0 / bpm
    roots = (38, 34, 41, 36)
    beat_index = 0
    cursor = start
    while cursor < end:
        bar_index = beat_index // 4
        root = roots[bar_index % len(roots)]
        if intensity < 0.42:
            should_bass = beat_index % 4 == 0
        else:
            should_bass = beat_index % 2 == 0 or intensity > 0.82
        if should_bass:
            duration = min(beat * (1.75 if intensity < 0.6 else 0.92), end - cursor + 0.1)
            note = bass_note(midi_frequency(root), max(0.18, duration), store.rate, 1.15 + intensity * 0.55)
            store.add_mono("low", note, cursor, 0.0, 0.12 + intensity * 0.09)
        if intensity >= 0.43 and (beat_index % 4 in (0, 2) or intensity >= 0.85):
            drum = kick(store.rate, rng, 0.85 + intensity * 0.25)
            store.add_room("rhythm", drum, cursor, -0.06, 0.18 + intensity * 0.08, 0.24)
        if intensity >= 0.58 and beat_index % 4 in (1, 3):
            hit = snare(store.rate, rng, 0.78 + intensity * 0.25)
            store.add_room("rhythm", hit, cursor, 0.12, 0.12 + intensity * 0.05, 0.55)
        if intensity >= 0.72 and beat_index % 4 == 3:
            drum = taiko(store.rate, rng, 66 + (bar_index % 3) * 8, 0.8 + intensity * 0.25)
            pan = -0.38 if bar_index % 2 == 0 else 0.38
            store.add_room("rhythm", drum, cursor + beat * 0.5, pan, 0.12 + intensity * 0.06, 0.72)
        cursor += beat
        beat_index += 1


def schedule_section_transitions(
    store: StemStore,
    sections: list[dict[str, Any]],
    rng: np.random.Generator,
) -> None:
    for index, section in enumerate(sections):
        start = float(section["start"])
        if index:
            sweep = riser(store.rate, rng, min(3.6, max(1.6, 60.0 / float(section["bpm"]) * 6)))
            store.add_room("theme", sweep, start - len(sweep) / store.rate, 0.0, 0.24, 0.7)
            hit = metallic_hit(store.rate, rng, 0.8 + float(section["intensity"]) * 0.3)
            store.add_room("rhythm", hit, start, (-0.18, 0.18)[index % 2], 0.16, 0.74)
    # Narrative dropouts around reveal and collision make room for production sound.
    for when, pan, level in ((145.0, -0.1, 0.20), (185.0, 0.15, 0.24), (219.5, -0.2, 0.28), (240.0, 0.0, 0.30)):
        hit = taiko(store.rate, rng, 49, 1.1)
        store.add_room("rhythm", hit, when, pan, level, 0.9)


def compose_score(config: dict[str, Any], work_dir: Path) -> StemStore:
    rate = int(config["sample_rate"])
    frames = round(float(config["duration_seconds"]) * rate)
    store = StemStore(work_dir / "stems-raw", frames, rate)
    rng = np.random.default_rng(int(config["seed"]))
    sections = config["sections"]
    for section in sections:
        schedule_harmony(store, section, rng)
        schedule_ostinato(store, section, rng)
        schedule_bass_and_drums(store, section, rng)

    theme_cues = (
        (8.5, 72, 62, "felt", 0.16),
        (30.0, 72, 62, "strings", 0.11),
        (58.0, 96, 62, "strings", 0.13),
        (108.0, 128, 62, "brass", 0.11),
        (154.0, 104, 50, "felt", 0.15),
        (201.0, 134, 62, "brass", 0.14),
        (250.0, 144, 62, "brass", 0.17),
        (282.0, 76, 62, "felt", 0.18),
        (292.0, 76, 62, "strings", 0.10),
    )
    for start, bpm, root_midi, voice, gain in theme_cues:
        schedule_theme(store, start, bpm, root_midi, config, rng, voice, gain)
    schedule_section_transitions(store, sections, rng)
    store.flush()
    return store


def measure_sum(store: StemStore, gains: dict[str, float]) -> tuple[float, float, float]:
    energy = 0.0
    peak = 0.0
    sample_count = 0
    for start in range(0, store.frames, 65_536):
        end = min(store.frames, start + 65_536)
        block = np.zeros((end - start, 2), dtype=np.float32)
        for name in STEM_NAMES:
            block += store.arrays[name][start:end] * gains[name]
        energy += float(np.sum(block.astype(np.float64) ** 2))
        peak = max(peak, float(np.max(np.abs(block))))
        sample_count += block.size
    rms = math.sqrt(energy / max(1, sample_count))
    target_gain = amplitude(-19.0) / max(rms, 1e-9)
    target_gain = min(target_gain, amplitude(-1.3) / max(peak, 1e-9))
    return rms, peak, target_gain


def pcm24_bytes(block: np.ndarray) -> bytes:
    values = np.rint(np.clip(block, -1.0, 1.0) * ((1 << 23) - 1)).astype("<i4").reshape(-1)
    packed = np.empty((len(values), 3), dtype=np.uint8)
    packed[:, 0] = values & 0xFF
    packed[:, 1] = (values >> 8) & 0xFF
    packed[:, 2] = (values >> 16) & 0xFF
    return packed.tobytes()


def write_score_and_stems(
    store: StemStore,
    output_dir: Path,
    stem_gains: dict[str, float],
    master_gain: float,
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {"score": output_dir / "redline-score.wav"}
    paths.update({name: output_dir / f"redline-{name}.wav" for name in STEM_NAMES})
    handles: dict[str, wave.Wave_write] = {}
    try:
        for name, path in paths.items():
            stream = wave.open(str(path), "wb")
            stream.setnchannels(2)
            stream.setsampwidth(3)
            stream.setframerate(store.rate)
            handles[name] = stream
        for start in range(0, store.frames, 65_536):
            end = min(store.frames, start + 65_536)
            score = np.zeros((end - start, 2), dtype=np.float32)
            for name in STEM_NAMES:
                stem = store.arrays[name][start:end] * stem_gains[name] * master_gain
                score += stem
                handles[name].writeframesraw(pcm24_bytes(stem))
            handles["score"].writeframesraw(pcm24_bytes(score))
    finally:
        for stream in handles.values():
            stream.close()
    return paths


def decode_to_raw(path: Path, destination: Path, rate: int, frames: int) -> np.memmap:
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "1",
        "-filter_threads", "1", "-y", "-i", str(path),
        "-vn", "-ar", str(rate), "-ac", "2", "-f", "f32le", str(destination),
    ]
    subprocess.run(command, check=True)
    expected_bytes = frames * 2 * 4
    actual_bytes = destination.stat().st_size
    if actual_bytes < expected_bytes:
        with destination.open("ab") as stream:
            stream.truncate(expected_bytes)
    elif actual_bytes > expected_bytes:
        with destination.open("r+b") as stream:
            stream.truncate(expected_bytes)
    return np.memmap(destination, dtype="<f4", mode="r", shape=(frames, 2))


def dialogue_activity(dialogue: np.memmap, rate: int, config: dict[str, Any]) -> np.ndarray:
    hop = round(rate * 0.01)
    windows = math.ceil(len(dialogue) / hop)
    levels = np.zeros(windows, dtype=np.float32)
    for index in range(windows):
        block = dialogue[index * hop : min(len(dialogue), (index + 1) * hop)]
        if len(block):
            levels[index] = math.sqrt(float(np.mean(block.astype(np.float64) ** 2)))
    threshold = amplitude(float(config["dialogue_threshold_dbfs"]))
    target = np.clip((levels - threshold) / max(threshold * 4.0, 1e-8), 0.0, 1.0)
    attack = math.exp(-0.01 / (float(config["duck_attack_ms"]) / 1000.0))
    release = math.exp(-0.01 / (float(config["duck_release_ms"]) / 1000.0))
    activity = np.zeros_like(target)
    state = 0.0
    for index, value in enumerate(target):
        coefficient = attack if value > state else release
        state = coefficient * state + (1.0 - coefficient) * float(value)
        activity[index] = state
    return activity


def mix_editorial(
    score_path: Path,
    output_path: Path,
    production_path: Path | None,
    dialogue_path: Path | None,
    config: dict[str, Any],
    work_dir: Path,
) -> dict[str, Any]:
    rate = int(config["sample_rate"])
    frames = round(float(config["duration_seconds"]) * rate)
    settings = config["mixing"]
    score = decode_to_raw(score_path, work_dir / "score.f32", rate, frames)
    production = (
        decode_to_raw(production_path, work_dir / "production.f32", rate, frames)
        if production_path else None
    )
    dialogue = (
        decode_to_raw(dialogue_path, work_dir / "dialogue.f32", rate, frames)
        if dialogue_path else None
    )
    activity = dialogue_activity(dialogue, rate, settings) if dialogue is not None else None
    gains = {
        "score": amplitude(float(settings["score_gain_db"])),
        "production": amplitude(float(settings["production_gain_db"])),
        "dialogue": amplitude(float(settings["dialogue_gain_db"])),
    }
    peak = 0.0
    for start in range(0, frames, 65_536):
        end = min(frames, start + 65_536)
        score_gain = np.full(end - start, gains["score"], dtype=np.float32)
        production_gain = np.full(end - start, gains["production"], dtype=np.float32)
        if activity is not None:
            positions = np.arange(start, end, dtype=np.float64) / (rate * 0.01)
            envelope = np.interp(positions, np.arange(len(activity)), activity).astype(np.float32)
            score_gain *= amplitude(float(settings["score_duck_db"])) ** envelope
            production_gain *= amplitude(float(settings["production_duck_db"])) ** envelope
        block = score[start:end] * score_gain[:, None]
        if production is not None:
            block += production[start:end] * production_gain[:, None]
        if dialogue is not None:
            block += dialogue[start:end] * gains["dialogue"]
        peak = max(peak, float(np.max(np.abs(block))))
    master_gain = min(1.0, amplitude(float(settings["master_peak_dbfs"])) / max(peak, 1e-9))
    with wave.open(str(output_path), "wb") as stream:
        stream.setnchannels(2)
        stream.setsampwidth(3)
        stream.setframerate(rate)
        for start in range(0, frames, 65_536):
            end = min(frames, start + 65_536)
            score_gain = np.full(end - start, gains["score"], dtype=np.float32)
            production_gain = np.full(end - start, gains["production"], dtype=np.float32)
            if activity is not None:
                positions = np.arange(start, end, dtype=np.float64) / (rate * 0.01)
                envelope = np.interp(positions, np.arange(len(activity)), activity).astype(np.float32)
                score_gain *= amplitude(float(settings["score_duck_db"])) ** envelope
                production_gain *= amplitude(float(settings["production_duck_db"])) ** envelope
            block = score[start:end] * score_gain[:, None]
            if production is not None:
                block += production[start:end] * production_gain[:, None]
            if dialogue is not None:
                block += dialogue[start:end] * gains["dialogue"]
            stream.writeframesraw(pcm24_bytes(block * master_gain))
    return {
        "score_gain_db": float(settings["score_gain_db"]),
        "production_gain_db": float(settings["production_gain_db"]),
        "dialogue_gain_db": float(settings["dialogue_gain_db"]),
        "score_duck_db": float(settings["score_duck_db"]) if dialogue is not None else 0.0,
        "production_duck_db": float(settings["production_duck_db"]) if dialogue is not None else 0.0,
        "dialogue_activity_seconds": round(
            float(np.count_nonzero(activity > 0.1)) * 0.01, 3
        ) if activity is not None else 0.0,
        "maximum_dialogue_activity": round(float(np.max(activity)), 4)
        if activity is not None else 0.0,
        "safety_gain_db": round(20 * math.log10(max(master_gain, 1e-12)), 3),
    }


def create_preview(score_path: Path, preview_path: Path, ranges: list[list[float]]) -> None:
    filters = []
    labels = []
    for index, (start, end) in enumerate(ranges):
        filters.append(
            f"[0:a]atrim=start={start}:end={end},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=0.08,afade=t=out:st={end-start-0.15}:d=0.15[p{index}]"
        )
        labels.append(f"[p{index}]")
    filters.append("".join(labels) + f"concat=n={len(ranges)}:v=0:a=1[out]")
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "1",
        "-filter_threads", "1", "-y", "-i", str(score_path),
        "-filter_complex", ";".join(filters), "-map", "[out]", "-ar", "48000", "-ac", "2",
        "-c:a", "pcm_s24le", str(preview_path),
    ]
    subprocess.run(command, check=True)


def create_preview_mp3(preview_path: Path, mp3_path: Path) -> None:
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "1", "-y",
        "-i", str(preview_path), "-c:a", "libmp3lame", "-b:a", "192k", str(mp3_path),
    ]
    subprocess.run(command, check=True)


def measure_audio(path: Path) -> dict[str, Any]:
    probe_command = [
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=sample_rate,channels,bits_per_sample,duration",
        "-of", "json", str(path),
    ]
    probe = json.loads(subprocess.run(probe_command, check=True, capture_output=True, text=True).stdout)
    loudness_command = [
        "ffmpeg", "-hide_banner", "-nostats", "-threads", "1", "-filter_threads", "1",
        "-i", str(path),
        "-filter_complex", "ebur128=peak=true", "-f", "null", "-",
    ]
    result = subprocess.run(loudness_command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    text = result.stderr

    def final_number(pattern: str) -> float | None:
        matches = re.findall(pattern, text)
        return float(matches[-1]) if matches else None

    stream = probe["streams"][0]
    return {
        "path": str(path.relative_to(REPO)) if path.is_relative_to(REPO) else str(path),
        "sha256": sha256(path),
        "bytes": path.stat().st_size,
        "duration_seconds": float(stream["duration"]),
        "sample_rate": int(stream["sample_rate"]),
        "channels": int(stream["channels"]),
        "bits_per_sample": int(stream["bits_per_sample"]),
        "integrated_lufs": final_number(r"I:\s+(-?[0-9.]+) LUFS"),
        "loudness_range_lu": final_number(r"LRA:\s+(-?[0-9.]+) LU"),
        "true_peak_dbtp": final_number(r"Peak:\s+(-?[0-9.]+) dBFS"),
    }


def validate_config(config: dict[str, Any]) -> None:
    if float(config.get("duration_seconds", 0)) != 300:
        raise ValueError("duration_seconds must be exactly 300")
    if int(config.get("sample_rate", 0)) != 48_000 or int(config.get("channels", 0)) != 2:
        raise ValueError("delivery must be 48000 Hz stereo")
    sections = config.get("sections", [])
    if not sections or float(sections[0]["start"]) != 0 or float(sections[-1]["end"]) != 300:
        raise ValueError("sections must cover 0 through 300 seconds")
    previous_end = 0.0
    for section in sections:
        start, end = float(section["start"]), float(section["end"])
        if start != previous_end or end <= start:
            raise ValueError("sections must be contiguous and ordered")
        previous_end = end
    if len(config["theme"]["motif_semitones"]) != len(config["theme"]["motif_beats"]):
        raise ValueError("theme motif notes and durations must have the same length")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--production", type=Path, help="optional 300-second location/production WAV")
    parser.add_argument("--dialogue", type=Path, help="optional dialogue-only timeline WAV")
    parser.add_argument("--mix-only", action="store_true", help="reuse an existing redline-score.wav")
    parser.add_argument("--keep-work", action="store_true", help="retain disk-backed temporary floats")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()

    config_path = args.config.resolve()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    validate_config(config)
    if args.validate_only:
        print("timeline valid")
        return 0
    if args.production and not args.production.is_file():
        raise FileNotFoundError(args.production)
    if args.dialogue and not args.dialogue.is_file():
        raise FileNotFoundError(args.dialogue)

    started = time.monotonic()
    output_dir = args.output_dir.resolve()
    work_dir = output_dir / "work"
    output_dir.mkdir(parents=True, exist_ok=True)
    score_path = output_dir / "redline-score.wav"
    outputs: dict[str, Path]
    mastering: dict[str, Any] = {}
    if args.mix_only:
        if not score_path.is_file():
            raise FileNotFoundError(score_path)
        outputs = {"score": score_path}
    else:
        store = compose_score(config, work_dir)
        stem_gains = {"rhythm": 1.0, "low": 1.0, "harmony": 1.0, "theme": 1.0}
        raw_rms, raw_peak, master_gain = measure_sum(store, stem_gains)
        outputs = write_score_and_stems(store, output_dir, stem_gains, master_gain)
        store.close()
        mastering = {
            "pre_master_rms_dbfs": round(20 * math.log10(max(raw_rms, 1e-12)), 3),
            "pre_master_peak_dbfs": round(20 * math.log10(max(raw_peak, 1e-12)), 3),
            "linear_master_gain_db": round(20 * math.log10(max(master_gain, 1e-12)), 3),
        }
        create_preview(score_path, output_dir / "redline-preview.wav", config["preview_ranges"])
        outputs["preview"] = output_dir / "redline-preview.wav"
        create_preview_mp3(outputs["preview"], output_dir / "redline-preview.mp3")
        outputs["preview_mp3"] = output_dir / "redline-preview.mp3"

    mix_path = output_dir / "redline-editorial-mix.wav"
    mix_settings = mix_editorial(
        score_path,
        mix_path,
        args.production.resolve() if args.production else None,
        args.dialogue.resolve() if args.dialogue else None,
        config,
        work_dir / "mix",
    )
    outputs["editorial_mix"] = mix_path

    measured = {name: measure_audio(path) for name, path in outputs.items()}
    receipt = {
        "title": config["title"],
        "config": {
            "path": str(config_path.relative_to(REPO)) if config_path.is_relative_to(REPO) else str(config_path),
            "sha256": sha256(config_path),
            "seed": int(config["seed"]),
        },
        "origin": {
            "music": "100% deterministic original synthesis and composition in render.py",
            "preexisting_music": False,
            "external_samples": [],
            "dialogue_synthesized": False,
        },
        "inputs": {
            "production": str(args.production.resolve()) if args.production else None,
            "dialogue": str(args.dialogue.resolve()) if args.dialogue else None,
        },
        "mastering": mastering,
        "editorial_mix": mix_settings,
        "outputs": measured,
        "resource_report": {
            "render_seconds": round(time.monotonic() - started, 3),
            "max_resident_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024), 1),
            "threads_requested": 1,
        },
        "limitations": [
            "The score follows the current seven narrative ranges, not a frame-locked picture edit.",
            "Synthetic orchestration is a high-quality editorial score, not a live orchestra recording.",
            "Dialogue ducking is active only when a dialogue-only WAV is supplied.",
        ],
    }
    receipt_path = output_dir / "audio-receipt.json"
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not args.keep_work:
        shutil.rmtree(work_dir, ignore_errors=True)
    print(
        json.dumps(
            {
                "score": measured["score"],
                "preview": measured.get("preview"),
                "editorial_mix": measured["editorial_mix"],
                "receipt": str(receipt_path),
                "render_seconds": receipt["resource_report"]["render_seconds"],
                "max_resident_mb": receipt["resource_report"]["max_resident_mb"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    try:
        raise SystemExit(main())
    except (FileNotFoundError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(2)
