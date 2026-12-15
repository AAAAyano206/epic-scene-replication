#!/usr/bin/env python3
"""Render the sample-orchestra second score for 潮汐线.

Version two keeps the original renderer and outputs untouched.  It uses the
official CC0 VSCO 2 CE 50-sample pack for acoustic instruments and percussion,
with deterministic composition, bounded-memory disk stems and a dialogue-space
mastering notch.  No commercial song or pre-existing score is used.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import resource
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np

import render as audio_v1


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DEFAULT_CONFIG = HERE / "timeline-v2.json"
DEFAULT_ASSETS = REPO / ".runtime" / "redline-music" / "vsco-50"
DEFAULT_OUTPUT = REPO / ".runtime" / "redline-music" / "v2"
STEMS = ("percussion", "low_brass", "strings", "theme")

ASSET_ROOT_MIDI = {
    "7TbnEns_Stac_Bb2_ff_1.wav": 46,
    "7TbnEns_Stac_Bb2_mf_2.wav": 46,
    "7TbnEns_Sus_Bb2_fff.wav": 46,
    "CelloEns_spic_C1_v2_5.wav": 24,
    "CelloEns_spic_C3_v2_4.wav": 48,
    "CelloEns_susvib_C1_v1_1.wav": 24,
    "CelloEns_susvib_C3_v1_1.wav": 48,
    "Euph1_vib-solo_A#2_v1_1.wav": 46,
    "KHOboe_stac_Bb3_ff2.wav": 58,
    "KHOboe_vib_D5_ff1.wav": 74,
    "KSHarp_A2_f1.wav": 45,
    "KSHarp_A4_mf1.wav": 69,
    "LDFlute_expvib_D4_v1_1.wav": 62,
    "LLVln_ArcoVib_A3_mf.wav": 57,
    "LLVln_ArcoVib_A4_mf.wav": 69,
    "PSBassoon_A#0_v2_2.wav": 22,
    "PSBassoon_A#1_v2_2.wav": 34,
    "Tuba1_Stac_Bb1_f2.wav": 34,
    "Tuba2_sus_A#0_v3_1.wav": 22,
    "Tuba2_sus_A#1_v3_1.wav": 34,
    "trem_C3_v1_1.wav": 48,
    "trem_F4_v1_1.wav": 65,
    "trumpet_loud_F5_1.wav": 77,
}

PERCUSSION_ASSETS = {
    "cymbal_a": "cymbal_crash1_ff3.wav",
    "cymbal_b": "cymbal_crash2_fff1.wav",
    "snare_soft": "snare3_f_1.wav",
    "snare_hard": "snareNew_hit_fff1.wav",
    "snare_roll": "snareNew_roll_fff1.wav",
    "cymbal_rise": "susCymb1_cresc_4s.wav",
    "timpani_a": "timpani_2_hit_ff2.wav",
    "timpani_b": "timpani_3_hit_fff4.wav",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def amplitude(decibels: float) -> float:
    return 10.0 ** (decibels / 20.0)


def fade(signal: np.ndarray, rate: int, attack: float, release: float) -> np.ndarray:
    result = signal.copy()
    attack_frames = min(len(result), max(1, round(attack * rate)))
    release_frames = min(len(result), max(1, round(release * rate)))
    result[:attack_frames] *= np.linspace(0, 1, attack_frames, dtype=np.float32)[:, None]
    result[-release_frames:] *= np.linspace(1, 0, release_frames, dtype=np.float32)[:, None]
    return result


class SampleLibrary:
    def __init__(self, directory: Path, rate: int) -> None:
        self.directory = directory
        self.rate = rate
        self.cache: dict[str, np.ndarray] = {}
        self.used: set[str] = set()

    def load(self, name: str) -> np.ndarray:
        if name in self.cache:
            self.used.add(name)
            return self.cache[name]
        path = self.directory / name
        if not path.is_file():
            raise FileNotFoundError(f"missing VSCO sample {path}")
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "1",
            "-filter_threads", "1", "-i", str(path), "-ar", str(self.rate),
            "-ac", "2", "-f", "f32le", "pipe:1",
        ]
        process = subprocess.run(command, check=True, stdout=subprocess.PIPE)
        signal = np.frombuffer(process.stdout, dtype="<f4").reshape(-1, 2).copy()
        frame_peak = np.max(np.abs(signal), axis=1)
        active = np.flatnonzero(frame_peak > amplitude(-66))
        if len(active):
            lead = max(0, int(active[0]) - round(0.012 * self.rate))
            tail = min(len(signal), int(active[-1]) + round(0.35 * self.rate))
            signal = signal[lead:tail]
        peak = float(np.max(np.abs(signal)))
        if peak > 1e-7:
            signal *= 0.92 / peak
        self.cache[name] = signal.astype(np.float32)
        self.used.add(name)
        return self.cache[name]

    def pitched(self, name: str, target_midi: int, cents: float = 0.0) -> np.ndarray:
        source_midi = ASSET_ROOT_MIDI[name]
        source = self.load(name)
        semitones = target_midi - source_midi + cents / 100.0
        speed = 2.0 ** (semitones / 12.0)
        result_length = max(1, round(len(source) / speed))
        positions = np.arange(result_length, dtype=np.float64) * speed
        positions = np.minimum(positions, len(source) - 1.000001)
        low = positions.astype(np.int64)
        high = np.minimum(low + 1, len(source) - 1)
        fraction = (positions - low).astype(np.float32)[:, None]
        result = (source[low] * (1 - fraction) + source[high] * fraction).astype(np.float32)
        self.used.add(name)
        return result

    def records(self) -> list[dict[str, Any]]:
        return [
            {
                "file": name,
                "sha256": sha256(self.directory / name),
                "license": "CC0 1.0",
            }
            for name in sorted(self.used)
        ]


class DiskStems:
    def __init__(self, directory: Path, frames: int, rate: int) -> None:
        self.directory = directory
        self.frames = frames
        self.rate = rate
        directory.mkdir(parents=True, exist_ok=True)
        # V2 delivers a new master, not another set of editable stems.  A
        # single disk-backed orchestral bus avoids four 300-second float maps
        # competing with decoded real samples in limited local memory.
        self.arrays = {
            "mix": np.memmap(directory / "orchestra.f32", dtype="<f4", mode="w+", shape=(frames, 2))
        }

    def add(
        self,
        stem: str,
        signal: np.ndarray,
        when: float,
        gain: float,
        pan: float = 0.0,
    ) -> None:
        start = round(when * self.rate)
        if start >= self.frames or start + len(signal) <= 0:
            return
        source_start = max(0, -start)
        target_start = max(0, start)
        count = min(len(signal) - source_start, self.frames - target_start)
        if count <= 0:
            return
        source = signal[source_start : source_start + count]
        angle = (float(np.clip(pan, -1, 1)) + 1) * math.pi / 4
        left, right = math.cos(angle) * math.sqrt(2), math.sin(angle) * math.sqrt(2)
        target = self.arrays["mix"][target_start : target_start + count]
        target[:, 0] += source[:, 0] * gain * left
        target[:, 1] += source[:, 1] * gain * right

    def automate(self, start: float, end: float, floor: float) -> None:
        first, last = round(start * self.rate), round(end * self.rate)
        length = max(1, last - first)
        half = length // 2
        curve = np.empty(length, dtype=np.float32)
        curve[:half] = np.linspace(1, floor, half, dtype=np.float32)
        curve[half:] = np.linspace(floor, 1, length - half, dtype=np.float32)
        for array in self.arrays.values():
            array[first:last] *= curve[:, None]

    def close(self) -> None:
        for array in self.arrays.values():
            array.flush()
            array._mmap.close()
        self.arrays.clear()


def cropped_note(signal: np.ndarray, seconds: float, rate: int, attack: float = 0.008) -> np.ndarray:
    frames = min(len(signal), max(1, round(seconds * rate)))
    return fade(signal[:frames], rate, attack, min(0.22, seconds * 0.38))


def sub_support(rate: int, strength: float, pitch: float = 46.0) -> np.ndarray:
    duration = 1.05
    length = round(duration * rate)
    time_axis = np.arange(length, dtype=np.float64) / rate
    frequency = pitch + 21 * np.exp(-time_axis * 18)
    phase = 2 * math.pi * np.cumsum(frequency) / rate
    signal = np.sin(phase).astype(np.float32) * np.exp(-time_axis * 5.2).astype(np.float32)
    stereo = np.column_stack((signal, signal))
    return stereo * strength


def add_sample_note(
    stems: DiskStems,
    library: SampleLibrary,
    stem: str,
    name: str,
    midi: int,
    when: float,
    duration: float,
    gain: float,
    pan: float,
    rng: np.random.Generator,
) -> None:
    # Three deterministic tuning variants avoid exact repetition without
    # caching hundreds of full-length, nearly identical resamples.
    cents = float(rng.choice((-3.0, 0.0, 3.0)))
    signal = cropped_note(library.pitched(name, midi, cents), duration, stems.rate)
    stems.add(stem, signal, when, gain * float(rng.uniform(0.93, 1.07)), pan)


def schedule_pads(
    stems: DiskStems,
    library: SampleLibrary,
    section: dict[str, Any],
    rng: np.random.Generator,
) -> None:
    start, end = float(section["start"]), float(section["end"])
    intensity = float(section["intensity"])
    if section["id"] == "intercept-crash":
        start += 2.2
    progression = ((50, 53, 57), (46, 50, 53), (53, 57, 60), (48, 52, 55))
    span = 7.4 if intensity < 0.65 else 5.8
    cursor, chord_index = start, 0
    while cursor < end - 0.5:
        chord = progression[chord_index % len(progression)]
        duration = min(span + 0.8, end - cursor + 0.2)
        cello = "CelloEns_susvib_C3_v1_1.wav"
        violin = "LLVln_ArcoVib_A4_mf.wav"
        add_sample_note(stems, library, "strings", cello, chord[0], cursor, duration, 0.082, -0.28, rng)
        add_sample_note(stems, library, "strings", violin, chord[1] + 12, cursor + 0.08, duration, 0.052, 0.32, rng)
        add_sample_note(stems, library, "strings", violin, chord[2] + 12, cursor + 0.15, duration, 0.046, 0.58, rng)
        cursor += span
        chord_index += 1


def schedule_spiccato(
    stems: DiskStems,
    library: SampleLibrary,
    section: dict[str, Any],
    rng: np.random.Generator,
) -> None:
    intensity = float(section["intensity"])
    if intensity < 0.4 or section["id"] in {"tunnel-reveal", "dawn-reversal"}:
        return
    start, end = float(section["start"]), float(section["end"])
    beat = 60.0 / float(section["bpm"])
    step = beat / 2
    patterns = (
        (1.0, 0.0, 0.64, 0.0, 0.86, 0.0, 0.0, 0.70),
        (0.82, 0.0, 0.0, 0.58, 0.0, 0.74, 0.0, 0.0),
        (0.94, 0.0, 0.52, 0.0, 0.0, 0.78, 0.0, 0.61),
        (0.76, 0.0, 0.0, 0.68, 0.0, 0.0, 0.88, 0.0),
    )
    notes = (38, 45, 41, 45, 38, 45, 36, 43)
    bar = 0
    cursor = start
    while cursor < end:
        pattern = patterns[bar % len(patterns)]
        arc = 0.72 + 0.28 * math.sin((bar + 0.35) * 0.73) ** 2
        for index, velocity in enumerate(pattern):
            when = cursor + index * step
            if when >= end or velocity == 0:
                continue
            midi = notes[(index + bar * 3) % len(notes)]
            source = "CelloEns_spic_C3_v2_4.wav" if midi >= 40 else "CelloEns_spic_C1_v2_5.wav"
            duration = min(step * 0.78, 0.31)
            pan = -0.42 if (index + bar) % 2 == 0 else 0.42
            add_sample_note(
                stems, library, "strings", source, midi, when, duration,
                (0.055 + intensity * 0.038) * velocity * arc, pan, rng,
            )
        cursor += beat * 4
        bar += 1


def schedule_tunnel(
    stems: DiskStems,
    library: SampleLibrary,
    rng: np.random.Generator,
) -> None:
    for when, midi, gain in ((146, 38, 0.09), (153.4, 34, 0.11), (161.1, 29, 0.10), (169.2, 34, 0.12), (177.3, 26, 0.11)):
        add_sample_note(
            stems, library, "low_brass", "Tuba2_sus_A#1_v3_1.wav", midi,
            when, 6.0, gain, -0.08, rng,
        )
    for when, name, midi, pan in (
        (146.5, "trem_C3_v1_1.wav", 50, -0.5),
        (154.2, "trem_F4_v1_1.wav", 62, 0.45),
        (162.0, "trem_C3_v1_1.wav", 48, -0.35),
        (170.0, "trem_F4_v1_1.wav", 65, 0.52),
        (178.0, "trem_C3_v1_1.wav", 46, -0.4),
    ):
        add_sample_note(stems, library, "strings", name, midi, when, 7.2, 0.085, pan, rng)


def add_percussion_hit(
    stems: DiskStems,
    library: SampleLibrary,
    name: str,
    when: float,
    gain: float,
    pan: float,
    max_duration: float,
    event_log: list[dict[str, Any]],
) -> None:
    filename = PERCUSSION_ASSETS[name]
    signal = cropped_note(library.load(filename), max_duration, stems.rate, 0.002)
    stems.add("percussion", signal, when, gain, pan)
    event_log.append({"time": round(when, 3), "type": name, "gain": round(gain, 4)})


def schedule_percussion(
    stems: DiskStems,
    library: SampleLibrary,
    sections: list[dict[str, Any]],
    rng: np.random.Generator,
    event_log: list[dict[str, Any]],
) -> None:
    patterns = (
        (0.0, 1.5, 3.25),
        (0.0, 2.75),
        (0.0, 1.0, 2.6, 3.5),
        (0.0, 2.0, 3.65),
    )
    for section in sections:
        section_id = section["id"]
        if section_id not in {"first-pursuit", "intercept-crash", "bridge-sprint"}:
            continue
        start, end = float(section["start"]), float(section["end"])
        beat = 60.0 / float(section["bpm"])
        bar, cursor = 0, start
        while cursor < end:
            pattern = patterns[bar % len(patterns)]
            section_arc = 0.67 + 0.33 * min(1.0, (cursor - start) / max(8.0, end - start))
            if section_id == "intercept-crash" and cursor < 188:
                section_arc *= 0.48
            for hit_index, beat_offset in enumerate(pattern):
                when = cursor + beat_offset * beat
                if when >= end:
                    continue
                if 188 <= when < 200:
                    continue
                kind = "timpani_a" if (bar + hit_index) % 3 else "timpani_b"
                velocity = (0.11 + 0.075 * float(section["intensity"])) * section_arc
                velocity *= float(rng.uniform(0.72, 1.12))
                add_percussion_hit(
                    stems, library, kind, when, velocity,
                    -0.22 if hit_index % 2 == 0 else 0.19, 3.1, event_log,
                )
                stems.add("low_brass", sub_support(stems.rate, 0.08, 43 + hit_index * 3), when, velocity * 0.58)
            # Snares articulate selected phrase endings, never every beat.  The
            # rejected 188–200 second passage deliberately contains none.
            if bar % 3 == 1 or section_id == "bridge-sprint" and bar % 2 == 0:
                when = cursor + beat * (3.35 if bar % 2 else 2.65)
                if when < end and not 188 <= when < 200:
                    kind = "snare_hard" if section_id == "bridge-sprint" else "snare_soft"
                    add_percussion_hit(
                        stems, library, kind, when,
                        (0.075 + 0.035 * float(section["intensity"])) * float(rng.uniform(0.78, 1.08)),
                        0.12, 0.8, event_log,
                    )
            cursor += beat * 4
            bar += 1

    # The user-rejected passage is deliberately through-composed.  Four
    # differently sized low-drum arrivals leave long air gaps for engines and
    # carry no snare or metallic percussion.
    for index, (when, kind, gain) in enumerate(
        (
            (188.35, "timpani_a", 0.095),
            (191.18, "timpani_b", 0.142),
            (194.92, "timpani_a", 0.112),
            (198.63, "timpani_b", 0.168),
        )
    ):
        add_percussion_hit(
            stems, library, kind, when, gain,
            -0.22 if index % 2 == 0 else 0.20, 3.1, event_log,
        )
        stems.add("low_brass", sub_support(stems.rate, 0.08, 42 + index * 3), when, gain * 0.55)

    # Metal is reserved for structural transitions, not used as a pulse.
    for when, kind, gain in (
        (89.72, "cymbal_rise", 0.10),
        (90.0, "cymbal_a", 0.105),
        (144.82, "cymbal_b", 0.085),
        (184.78, "cymbal_rise", 0.095),
        (239.72, "cymbal_rise", 0.13),
        (240.0, "cymbal_b", 0.135),
        (274.72, "cymbal_a", 0.085),
    ):
        max_duration = 4.5 if kind == "cymbal_rise" else 5.5
        offset = -4.0 if kind == "cymbal_rise" else 0.0
        add_percussion_hit(stems, library, kind, when + offset, gain, 0.0, max_duration, event_log)
    add_percussion_hit(stems, library, "snare_roll", 267.0, 0.075, 0.08, 7.0, event_log)


def schedule_brass(
    stems: DiskStems,
    library: SampleLibrary,
    sections: list[dict[str, Any]],
    rng: np.random.Generator,
) -> None:
    for section in sections:
        if section["id"] not in {"first-pursuit", "intercept-crash", "bridge-sprint"}:
            continue
        start, end = float(section["start"]), float(section["end"])
        beat = 60.0 / float(section["bpm"])
        cursor, bar = start, 0
        chord_roots = (38, 34, 41, 36)
        while cursor < end:
            if bar % 2 == 0 or section["id"] == "bridge-sprint":
                root = chord_roots[bar % len(chord_roots)]
                for offset, midi, gain, pan in (
                    (0.0, root, 0.10, -0.12),
                    (beat * 1.72, root + 7, 0.075, 0.18),
                    (beat * 3.18, root + 3, 0.085, -0.05),
                ):
                    name = "Tuba1_Stac_Bb1_f2.wav" if midi < 43 else "7TbnEns_Stac_Bb2_ff_1.wav"
                    add_sample_note(stems, library, "low_brass", name, midi, cursor + offset, 1.0, gain, pan, rng)
            cursor += beat * 4
            bar += 1


def play_theme(
    stems: DiskStems,
    library: SampleLibrary,
    config: dict[str, Any],
    rng: np.random.Generator,
    when: float,
    bpm: float,
    root: int,
    instrument: str,
    gain: float,
) -> None:
    beat = 60.0 / bpm
    cursor = when
    for index, (interval, beats) in enumerate(
        zip(config["theme"]["motif_semitones"], config["theme"]["motif_beats"])
    ):
        midi = root + int(interval)
        duration = max(0.35, float(beats) * beat * 1.22)
        add_sample_note(
            stems, library, "theme", instrument, midi, cursor, duration,
            gain * (1.08 if index in {0, 2, 6} else 0.88),
            -0.24 if index % 2 == 0 else 0.24, rng,
        )
        cursor += float(beats) * beat


def schedule_themes(
    stems: DiskStems,
    library: SampleLibrary,
    config: dict[str, Any],
    rng: np.random.Generator,
) -> None:
    cues = (
        (9.0, 72, 62, "KSHarp_A4_mf1.wav", 0.10),
        (30.5, 72, 62, "LDFlute_expvib_D4_v1_1.wav", 0.075),
        (58.0, 96, 62, "LLVln_ArcoVib_A4_mf.wav", 0.085),
        (111.0, 128, 50, "7TbnEns_Stac_Bb2_mf_2.wav", 0.11),
        (154.0, 104, 50, "Euph1_vib-solo_A#2_v1_1.wav", 0.10),
        (205.0, 134, 50, "7TbnEns_Stac_Bb2_ff_1.wav", 0.125),
        (250.5, 144, 50, "7TbnEns_Stac_Bb2_ff_1.wav", 0.15),
        (259.0, 144, 62, "trumpet_loud_F5_1.wav", 0.09),
        (282.5, 76, 62, "LDFlute_expvib_D4_v1_1.wav", 0.095),
        (291.0, 76, 62, "LLVln_ArcoVib_A4_mf.wav", 0.08),
    )
    for cue in cues:
        play_theme(stems, library, config, rng, *cue)


def schedule_dawn(
    stems: DiskStems,
    library: SampleLibrary,
    rng: np.random.Generator,
) -> None:
    for when, midi, gain in ((276.0, 45, 0.065), (280.0, 52, 0.055), (286.0, 50, 0.06), (293.0, 57, 0.05)):
        add_sample_note(stems, library, "theme", "KSHarp_A2_f1.wav", midi, when, 5.5, gain, -0.15, rng)
    for when, midi in ((276.0, 50), (283.5, 53), (291.0, 57)):
        add_sample_note(
            stems, library, "strings", "LLVln_ArcoVib_A3_mf.wav", midi,
            when, 7.2, 0.07, 0.32, rng,
        )


def compose(config: dict[str, Any], assets: Path, work: Path) -> tuple[DiskStems, SampleLibrary, list[dict[str, Any]]]:
    rate = int(config["sample_rate"])
    frames = round(float(config["duration_seconds"]) * rate)
    stems = DiskStems(work / "stems", frames, rate)
    library = SampleLibrary(assets, rate)
    rng = np.random.default_rng(int(config["seed"]))
    for section in config["sections"]:
        schedule_pads(stems, library, section, rng)
        schedule_spiccato(stems, library, section, rng)
    schedule_tunnel(stems, library, rng)
    event_log: list[dict[str, Any]] = []
    schedule_percussion(stems, library, config["sections"], rng, event_log)
    schedule_brass(stems, library, config["sections"], rng)
    schedule_themes(stems, library, config, rng)
    schedule_dawn(stems, library, rng)
    # Make picture and engine transients legible around the reveal and crash.
    stems.automate(143.8, 146.2, 0.22)
    stems.automate(217.7, 220.2, 0.16)
    stems.automate(273.8, 276.2, 0.25)
    shape_program_dynamics(stems)
    return stems, library, sorted(event_log, key=lambda event: event["time"])


def shape_program_dynamics(stems: DiskStems) -> None:
    """Apply a film-score arc without flattening phrase-level sample dynamics."""
    knots = np.array(
        (
            (0.0, 0.42), (18.0, 0.52), (44.0, 0.61),
            (45.0, 0.64), (72.0, 0.76), (89.0, 0.88),
            (90.0, 0.91), (132.0, 1.00), (144.0, 0.80),
            (145.0, 0.53), (170.0, 0.60), (184.0, 0.70),
            (185.0, 0.72), (205.0, 0.92), (217.5, 0.98),
            (219.0, 0.33), (224.0, 0.91), (239.0, 1.00),
            (240.0, 1.03), (265.0, 1.18), (274.0, 0.78),
            (275.0, 0.43), (291.0, 0.36), (300.0, 0.20),
        ),
        dtype=np.float64,
    )
    for start in range(0, stems.frames, 65_536):
        end = min(stems.frames, start + 65_536)
        times = np.arange(start, end, dtype=np.float64) / stems.rate
        envelope = np.interp(times, knots[:, 0], knots[:, 1]).astype(np.float32)
        for array in stems.arrays.values():
            array[start:end] *= envelope[:, None]


def measure_sum(stems: DiskStems) -> tuple[float, float, float]:
    energy, peak, sample_count = 0.0, 0.0, 0
    for start in range(0, stems.frames, 65_536):
        end = min(stems.frames, start + 65_536)
        block = np.asarray(stems.arrays["mix"][start:end], dtype=np.float32)
        # A gentle bus curve catches isolated sample peaks without flattening
        # phrase-level dynamics.
        block = np.tanh(block * 1.16).astype(np.float32) / np.float32(math.tanh(1.16))
        energy += float(np.sum(block.astype(np.float64) ** 2))
        peak = max(peak, float(np.max(np.abs(block))))
        sample_count += block.size
    rms = math.sqrt(energy / sample_count)
    # The following floating-point mastering pass owns transient limiting, so
    # this gain can target programme energy without clipping an intermediate.
    gain = amplitude(-20.6) / max(rms, 1e-9)
    return rms, peak, gain


def write_pre_master(stems: DiskStems, path: Path, gain: float) -> None:
    with path.open("wb") as stream:
        for start in range(0, stems.frames, 65_536):
            end = min(stems.frames, start + 65_536)
            block = np.asarray(stems.arrays["mix"][start:end], dtype=np.float32)
            block = np.tanh(block * 1.16).astype(np.float32) / np.float32(math.tanh(1.16))
            stream.write((block * gain).astype("<f4").tobytes())


def finish_master(pre_master: Path, destination: Path) -> None:
    # The wide, shallow notch preserves dialogue intelligibility and leaves a
    # lane for engine harmonics while retaining orchestral body and air.
    filters = (
        "highpass=f=28,equalizer=f=2200:t=q:w=0.75:g=-2.6,lowpass=f=17500,"
        "alimiter=limit=0.78:attack=5:release=60:level=false"
    )
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "1",
        "-filter_threads", "1", "-y", "-f", "f32le", "-ar", "48000", "-ac", "2",
        "-i", str(pre_master), "-af", filters,
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s24le", str(destination),
    ]
    subprocess.run(command, check=True)


def create_preview(score: Path, preview: Path, ranges: list[list[float]]) -> None:
    filters, labels = [], []
    for index, (start, end) in enumerate(ranges):
        duration = end - start
        filters.append(
            f"[0:a]atrim=start={start}:end={end},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=0.08,afade=t=out:st={duration-0.18}:d=0.18[p{index}]"
        )
        labels.append(f"[p{index}]")
    filters.append("".join(labels) + f"concat=n={len(ranges)}:v=0:a=1[out]")
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "1",
            "-filter_threads", "1", "-y", "-i", str(score), "-filter_complex",
            ";".join(filters), "-map", "[out]", "-ar", "48000", "-ac", "2",
            "-c:a", "pcm_s24le", str(preview),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "1", "-y",
            "-i", str(preview), "-c:a", "libmp3lame", "-b:a", "192k",
            str(preview.with_suffix(".mp3")),
        ],
        check=True,
    )


def validate(config: dict[str, Any]) -> None:
    if config.get("version") != "sample-orchestra-v2":
        raise ValueError("timeline-v2 must declare sample-orchestra-v2")
    if config.get("duration_seconds") != 300 or config.get("sample_rate") != 48_000:
        raise ValueError("v2 delivery must be exactly 300 seconds at 48000 Hz")
    previous = 0
    for section in config["sections"]:
        if section["start"] != previous or section["end"] <= section["start"]:
            raise ValueError("v2 sections must be contiguous")
        previous = section["end"]
    if previous != 300:
        raise ValueError("v2 sections must end at 300 seconds")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--assets", type=Path, default=DEFAULT_ASSETS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--production", type=Path)
    parser.add_argument("--dialogue", type=Path)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--keep-work", action="store_true")
    args = parser.parse_args()

    config_path = args.config.resolve()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    validate(config)
    if args.validate_only:
        print("v2 timeline valid")
        return 0
    if not args.assets.is_dir():
        raise FileNotFoundError(f"VSCO asset directory not found at {args.assets}")

    started = time.monotonic()
    output = args.output_dir.resolve()
    work = output / "work"
    output.mkdir(parents=True, exist_ok=True)
    stems, library, events = compose(config, args.assets.resolve(), work)
    raw_rms, raw_peak, gain = measure_sum(stems)
    pre_master = work / "redline-v2-pre-master.f32"
    score = output / "redline-v2-score.wav"
    write_pre_master(stems, pre_master, gain)
    stems.close()
    finish_master(pre_master, score)
    preview = output / "redline-v2-preview.wav"
    create_preview(score, preview, config["preview_ranges"])

    outputs = {
        "score": audio_v1.measure_audio(score),
        "preview": audio_v1.measure_audio(preview),
        "preview_mp3": audio_v1.measure_audio(preview.with_suffix(".mp3")),
    }
    editorial_record = None
    if args.production or args.dialogue:
        mix_path = output / "redline-v2-editorial-mix.wav"
        editorial_record = audio_v1.mix_editorial(
            score,
            mix_path,
            args.production.resolve() if args.production else None,
            args.dialogue.resolve() if args.dialogue else None,
            config,
            work / "mix",
        )
        outputs["editorial_mix"] = audio_v1.measure_audio(mix_path)

    rejected_window = [event for event in events if 188 <= event["time"] < 200]
    receipt = {
        "title": config["title"],
        "version": config["version"],
        "config": {
            "path": str(config_path.relative_to(REPO)),
            "sha256": sha256(config_path),
            "seed": config["seed"],
        },
        "source_archive": {
            "official_url": "https://s3.amazonaws.com/VersilianStudios/50OrchestralSamples.rar",
            "sha256": "d6a758250a277e60dbe4a58c8c219325bebfe7c20e1d5ed82b3e80f52ba775b3",
            "license": "CC0 1.0",
            "license_page": "https://versilian-studios.com/vsco-community/",
        },
        "assets_used": library.records(),
        "composition": {
            "preexisting_song_or_score": False,
            "synthesized_dialogue": False,
            "percussion_events": events,
            "rejected_window_188_200": {
                "events": rejected_window,
                "metallic_events": sum(
                    event["type"].startswith("cymbal") for event in rejected_window
                ),
                "unique_timpani_gains": len(
                    {event["gain"] for event in rejected_window if event["type"].startswith("timpani")}
                ),
            },
        },
        "mastering": {
            "pre_master_rms_dbfs": round(20 * math.log10(max(raw_rms, 1e-12)), 3),
            "pre_master_peak_dbfs": round(20 * math.log10(max(raw_peak, 1e-12)), 3),
            "linear_gain_db": round(20 * math.log10(max(gain, 1e-12)), 3),
            "dialogue_engine_notch": "2200 Hz, Q 0.75, -2.6 dB",
        },
        "editorial_mix": editorial_record,
        "outputs": outputs,
        "resource_report": {
            "render_seconds": round(time.monotonic() - started, 3),
            "max_resident_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024), 1),
            "threads_requested": 1,
        },
        "limitations": [
            "The score follows narrative ranges and is not frame-locked to final picture.",
            "The 50-sample pack has limited round robins, mitigated with varied dynamics, spacing, pitch and panning.",
            "Final engine and dialogue balance requires the corresponding production WAV stems.",
        ],
    }
    receipt_path = output / "audio-receipt-v2.json"
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not args.keep_work:
        shutil.rmtree(work, ignore_errors=True)
    print(
        json.dumps(
            {
                "score": outputs["score"],
                "preview_mp3": outputs["preview_mp3"],
                "rejected_window": receipt["composition"]["rejected_window_188_200"],
                "assets_used": len(receipt["assets_used"]),
                "render_seconds": receipt["resource_report"]["render_seconds"],
                "max_resident_mb": receipt["resource_report"]["max_resident_mb"],
                "receipt": str(receipt_path),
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
