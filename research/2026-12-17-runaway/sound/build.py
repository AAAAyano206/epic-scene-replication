#!/usr/bin/env python3
"""Build the original, dialogue-free stereo soundtrack for the port rescue short.

Only NumPy and FFmpeg are required.  All creative timing is read from a JSON
timeline so the final edit can be retimed without rewriting the renderer.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess as sp
import time
import wave

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DEFAULT_TIMELINE = HERE / "timeline.json"
DEFAULT_OUTPUT = HERE / "outputs"
DEFAULT_RUNTIME = ROOT / ".runtime/runaway-sound"
RATE = 48_000
FFMPEG = [
    "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
    "-threads", "2", "-filter_threads", "1", "-filter_complex_threads", "1",
]
SAMPLES = {
    "metal_cold": ROOT / "research/2026-12-16-keel/sound/samples/recorded-metal-cold.ogg",
    "metal_short": ROOT / "research/2026-12-16-keel/sound/samples/recorded-metal-short.ogg",
    "slam_heavy": ROOT / "research/2026-12-16-keel/sound/samples/recorded-slam-heavy.ogg",
}
EXPECTED_SAMPLE_HASHES = {
    "metal_cold": "8f52c3a878e87ea2abb8f7a9fba90d0ec32034393661ddf87ba2b2b086024195",
    "metal_short": "545c2d698e72e1a3f0f22407fc0567a1f1041d9dbeff528bef0947284b45fdf2",
    "slam_heavy": "2bb8a5ddbe612ca930f449c05c60c0f80af023f497e9aef4af1ba5303fca30fd",
}


def run(command: list[str], *, capture: bool = False) -> sp.CompletedProcess[str]:
    return sp.run(command, check=True, text=True, capture_output=capture)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def db(value: float) -> float:
    return 10.0 ** (value / 20.0)


def smoothstep(value: np.ndarray) -> np.ndarray:
    clipped = np.clip(value, 0.0, 1.0)
    return clipped * clipped * (3.0 - 2.0 * clipped)


def envelope(length: int, attack: float = 0.02, release: float = 0.08) -> np.ndarray:
    result = np.ones(length, dtype=np.float64)
    attack_n = min(length, max(1, round(attack * RATE)))
    release_n = min(length, max(1, round(release * RATE)))
    result[:attack_n] *= smoothstep(np.linspace(0.0, 1.0, attack_n, endpoint=False))
    result[-release_n:] *= smoothstep(np.linspace(1.0, 0.0, release_n, endpoint=True))
    return result


def interp_curve(length: int, start: float, end: float, key_times: list[float], values: list[float]) -> np.ndarray:
    positions = np.linspace(start, end, length, endpoint=False)
    if len(values) == 1:
        return np.full(length, float(values[0]), dtype=np.float64)
    if len(key_times) != len(values):
        key_times = np.linspace(start, end, len(values)).tolist()
    return np.interp(positions, np.asarray(key_times), np.asarray(values))


def pan_stereo(mono: np.ndarray, pan: float | np.ndarray) -> np.ndarray:
    values = np.asarray(pan, dtype=np.float64)
    values = np.clip(values, -1.0, 1.0)
    left = np.sqrt((1.0 - values) * 0.5)
    right = np.sqrt((1.0 + values) * 0.5)
    return np.column_stack((mono * left, mono * right))


def spectral_noise(
    rng: np.random.Generator,
    length: int,
    low_hz: float,
    high_hz: float,
    *,
    tilt: float = 0.0,
) -> np.ndarray:
    """Return deterministic band-shaped noise without a SciPy dependency."""
    if length <= 0:
        return np.empty(0, dtype=np.float64)
    source = rng.standard_normal(length)
    spectrum = np.fft.rfft(source)
    frequencies = np.fft.rfftfreq(length, 1.0 / RATE)
    low_edge = max(1.0, low_hz * 0.72)
    high_edge = min(RATE * 0.499, high_hz * 1.28)
    low_ramp = smoothstep((frequencies - low_edge) / max(low_hz - low_edge, 1.0))
    high_ramp = smoothstep((high_edge - frequencies) / max(high_edge - high_hz, 1.0))
    shape = low_ramp * high_ramp
    if tilt:
        reference = max(low_hz, 30.0)
        shape *= np.power(np.maximum(frequencies, reference) / reference, tilt)
    signal = np.fft.irfft(spectrum * shape, n=length)
    rms = float(np.sqrt(np.mean(signal * signal)))
    return signal / max(rms, 1.0e-9)


def oscillator(frequency: float | np.ndarray, *, phase: float = 0.0) -> np.ndarray:
    values = np.asarray(frequency, dtype=np.float64)
    if values.ndim == 0:
        raise ValueError("oscillator frequency must be an array")
    radians = phase + 2.0 * math.pi * np.cumsum(values) / RATE
    return np.sin(radians)


def decode_audio(path: Path, *, start: float = 0.0, duration: float | None = None, channels: int = 1) -> np.ndarray:
    command = [*FFMPEG, "-ss", f"{start:.9f}"]
    if duration is not None:
        command.extend(["-t", f"{duration:.9f}"])
    command.extend(["-i", str(path), "-map", "0:a:0", "-f", "f32le", "-ar", str(RATE), "-ac", str(channels), "-"])
    result = sp.run(command, check=True, stdout=sp.PIPE)
    values = np.frombuffer(result.stdout, dtype="<f4").astype(np.float64)
    if channels == 1:
        return values
    usable = values.size // channels * channels
    return values[:usable].reshape(-1, channels)


def resample_pitch(source: np.ndarray, pitch: float) -> np.ndarray:
    if pitch <= 0:
        raise ValueError("pitch must be positive")
    output_length = max(1, int(len(source) / pitch))
    positions = np.arange(output_length, dtype=np.float64) * pitch
    return np.interp(positions, np.arange(len(source), dtype=np.float64), source, left=0.0, right=0.0)


def write_pcm32(path: Path, audio: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    safe = np.clip(audio, -0.999999, 0.999999)
    data = np.round(safe * 2_147_483_647.0).astype("<i4")
    with wave.open(str(path), "wb") as target:
        target.setnchannels(2)
        target.setsampwidth(4)
        target.setframerate(RATE)
        target.writeframes(data.tobytes())


class Soundtrack:
    def __init__(self, duration: float, seed: int, samples: dict[str, np.ndarray]) -> None:
        self.duration = duration
        self.length = round(duration * RATE)
        self.rng = np.random.default_rng(seed)
        self.samples = samples
        self.stems = {
            "ambience": np.zeros((self.length, 2), dtype=np.float64),
            "vehicles": np.zeros((self.length, 2), dtype=np.float64),
            "effects": np.zeros((self.length, 2), dtype=np.float64),
            "score": np.zeros((self.length, 2), dtype=np.float64),
            "native": np.zeros((self.length, 2), dtype=np.float64),
        }

    def add(self, stem: str, start: float, stereo: np.ndarray, gain_db: float = 0.0) -> None:
        first = round(start * RATE)
        if first >= self.length or first + len(stereo) <= 0:
            return
        source_first = max(0, -first)
        target_first = max(0, first)
        count = min(len(stereo) - source_first, self.length - target_first)
        if count > 0:
            self.stems[stem][target_first:target_first + count] += stereo[source_first:source_first + count] * db(gain_db)

    def port_ambience(self, event: dict) -> None:
        length = round((event["end"] - event["start"]) * RATE)
        t = np.arange(length) / RATE
        wind_l = spectral_noise(self.rng, length, 105, 2_100, tilt=-0.62)
        wind_r = spectral_noise(self.rng, length, 120, 2_300, tilt=-0.58)
        # Outdoor air is intentionally sparse.  Three broad gusts replace the
        # old constant broadband layer that could read as a fan.
        gust = np.full(length, 0.035)
        for centre, width, amount in ((4.8, 1.6, 0.11), (19.1, 2.3, 0.08), (35.8, 1.2, 0.06)):
            gust += amount * np.exp(-0.5 * ((t - centre) / width) ** 2)
        low_air = spectral_noise(self.rng, length, 28, 145, tilt=-0.8)
        stereo = np.column_stack((wind_l * gust + low_air * 0.018, wind_r * gust * 0.92 + low_air * 0.016))
        stereo *= envelope(length, 0.9, 1.3)[:, None] * 0.11
        self.add("ambience", event["start"], stereo, event["gain_db"])
        for when, pitch, pan in ((5.9, 0.86, -0.62), (12.4, 1.28, 0.72), (25.2, 1.05, -0.48)):
            sample = resample_pitch(self.samples["metal_cold"], pitch)
            sample *= envelope(len(sample), 0.002, 0.10) * 0.07
            self.add("ambience", float(event["start"]) + when, pan_stereo(sample, pan), event["gain_db"] - 2.0)

    def engine(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        key_times = [float(v) for v in event.get("key_times", [start, end])]
        base = interp_curve(length, start, end, key_times, [float(v) for v in event["base_hz"]])
        t = np.arange(length) / RATE
        base *= 1.0 + 0.007 * np.sin(2 * math.pi * 2.3 * t) + 0.003 * np.sin(2 * math.pi * 7.7 * t + 1.2)
        weight = event.get("weight", "sport")
        harmonic_weights = (1.0, 0.64, 0.43, 0.26, 0.16, 0.10) if weight == "sport" else (1.0, 0.56, 0.29, 0.18, 0.10)
        mono = np.zeros(length, dtype=np.float64)
        for index, weight_value in enumerate(harmonic_weights, 1):
            mono += weight_value * oscillator(base * index, phase=index * 0.41)
        noise = spectral_noise(self.rng, length, 95 if weight == "sport" else 45, 1_800 if weight == "sport" else 900, tilt=-0.25)
        load = np.clip(np.abs(np.gradient(base)) * 0.8 + 0.22, 0.18, 0.75)
        pans = event.get("pan", [0.0])
        if not isinstance(pans, list):
            pans = [float(pans)]
        pan = interp_curve(length, start, end, np.linspace(start, end, len(pans)).tolist(), [float(v) for v in pans])
        presence_values = event.get("presence", [0.45, 0.72, 0.55, 0.28])
        if not isinstance(presence_values, list):
            presence_values = [float(presence_values)]
        presence = interp_curve(length, start, end, key_times, [float(v) for v in presence_values])
        firing_phase = 2.0 * math.pi * np.cumsum(base * (0.42 if weight == "heavy" else 0.63)) / RATE
        firing = 0.67 + 0.33 * np.square(np.clip(np.sin(firing_phase), 0.0, 1.0))
        mono = (mono * 0.145 * firing + noise * load * 0.065) * (0.18 + 0.82 * presence)
        mono *= envelope(length, 0.22, 0.45)
        self.add("vehicles", start, pan_stereo(mono, pan), event["gain_db"])

    def score(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        t = np.arange(length) / RATE
        absolute = t + start
        chord_changes = np.asarray(event.get("chord_times", np.linspace(start, end, 7)), dtype=np.float64) - start
        roots = np.asarray(event.get("chord_roots_hz", [36.71, 43.65, 32.70, 36.71, 29.14, 32.70, 29.14]), dtype=np.float64)
        if len(chord_changes) != len(roots) or np.any(np.diff(chord_changes) <= 0):
            raise ValueError("score chord timeline must be strictly increasing and match chord roots")
        root = np.interp(t, chord_changes, roots)
        sections = event.get("sections", [])
        energy = np.zeros(length)
        bpm = np.full(length, 48.0)
        for section in sections:
            section_start = float(section["start"])
            section_end = float(section["end"])
            selected = (absolute >= section_start) & (absolute < section_end)
            if not np.any(selected):
                continue
            progress = np.clip((absolute[selected] - section_start) / max(section_end - section_start, 0.001), 0.0, 1.0)
            level_values = section.get("energy", [0.0, 0.0])
            bpm_values = section.get("bpm", [48.0, 48.0])
            if not isinstance(level_values, list):
                level_values = [float(level_values), float(level_values)]
            if not isinstance(bpm_values, list):
                bpm_values = [float(bpm_values), float(bpm_values)]
            energy[selected] = np.interp(progress, [0.0, 1.0], [float(level_values[0]), float(level_values[-1])])
            bpm[selected] = np.interp(progress, [0.0, 1.0], [float(bpm_values[0]), float(bpm_values[-1])])
        beat_phase = np.cumsum(bpm / 60.0) / RATE
        beat_fraction = np.mod(beat_phase, 1.0)
        pulse = np.exp(-beat_fraction * (8.5 + energy * 5.5))
        pulse *= 0.35 + 0.65 * np.square(np.sin(math.pi * np.minimum(beat_fraction / 0.34, 1.0)))
        strings = np.zeros(length, dtype=np.float64)
        for partial, level in ((1.0, 1.0), (2.0, 0.38), (3.0, 0.19), (4.01, 0.08)):
            strings += level * oscillator(root * partial * (1.0 + 0.0014 * np.sin(2 * math.pi * 0.07 * t + partial)))
        bow = spectral_noise(self.rng, length, 125, 1_850, tilt=-0.72)
        mono = strings * (0.020 + 0.16 * pulse) * energy + bow * (0.003 + 0.018 * pulse) * energy
        stereo = np.column_stack((mono, np.roll(mono, 31) * 0.985))
        stereo *= envelope(length, 0.5, 1.2)[:, None]
        self.add("score", start, stereo, event["gain_db"])
        for accent in event.get("accent_times", []):
            local = float(accent) - start
            if 0 <= local < end - start:
                hit_length = round(1.35 * RATE)
                ht = np.arange(hit_length) / RATE
                pitch = 43.0 - 17.0 * smoothstep(ht / 0.36)
                thump = oscillator(pitch) * np.exp(-ht * 4.4)
                texture = spectral_noise(self.rng, hit_length, 48, 290, tilt=-0.92) * np.exp(-ht * 6.1)
                self.add("score", float(accent), pan_stereo((thump * 0.54 + texture * 0.12), 0.0), event["gain_db"] + 4.0)

    def metal_snap(self, event: dict) -> None:
        sample = resample_pitch(self.samples["metal_cold"], 1.22)
        sample *= envelope(len(sample), 0.001, 0.08)
        length = round(0.75 * RATE)
        t = np.arange(length) / RATE
        ring = (np.sin(2 * math.pi * 186.0 * t) + 0.37 * np.sin(2 * math.pi * 421.0 * t)) * np.exp(-t * 8.2)
        mono = np.zeros(max(length, len(sample)))
        mono[:len(sample)] += sample * 0.75
        mono[:length] += ring * 0.18
        self.add("effects", event["start"], pan_stereo(mono, float(event.get("pan", 0.0))), event["gain_db"])

    def heavy_impact(self, event: dict) -> None:
        size = float(event.get("size", 1.0))
        sample = resample_pitch(self.samples["slam_heavy"], 0.72 + (1.0 - size) * 0.30)
        length = round((1.7 + size * 0.8) * RATE)
        t = np.arange(length) / RATE
        sub = oscillator(54.0 - 25.0 * smoothstep(t / 0.42)) * np.exp(-t * (4.0 - size * 0.8))
        debris = spectral_noise(self.rng, length, 85, 2_600, tilt=-0.7) * np.exp(-t * 5.8)
        mono = sub * 0.48 * size + debris * 0.10
        mono[:len(sample)] += sample * 0.88
        self.add("effects", event["start"], pan_stereo(mono, float(event.get("pan", 0.0))), event["gain_db"])

    def spool_roll(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        t = np.arange(length) / RATE
        key_times = [float(v) for v in event["key_times"]]
        speed = interp_curve(length, start, end, key_times, [float(v) for v in event["speed"]])
        rotation_hz = 0.9 + speed * 4.2
        cycles = np.cumsum(rotation_hz) / RATE
        phase = 2.0 * math.pi * cycles
        rumble = spectral_noise(self.rng, length, 24, 115, tilt=-0.92)
        floor_contact = 0.018 + 0.025 * np.square(np.sin(phase * 0.5))
        mono = rumble * floor_contact * (0.18 + 0.82 * speed)
        crossings = np.flatnonzero(np.diff(np.floor(cycles), prepend=np.floor(cycles[0])) > 0)
        for index, position in enumerate(crossings):
            contact_length = min(round((0.075 + 0.035 * speed[position]) * RATE), length - position)
            if contact_length <= 0:
                continue
            ct = np.arange(contact_length) / RATE
            body_frequency = 72.0 + 22.0 * speed[position] + (index % 3) * 9.0
            body = np.sin(2 * math.pi * body_frequency * ct) * np.exp(-ct * 27.0)
            contact_attack = 1.0 - np.exp(-ct * 420.0)
            grit = spectral_noise(self.rng, contact_length, 90, 850, tilt=-0.72) * np.exp(-ct * 38.0) * contact_attack
            mono[position:position + contact_length] += (body * 0.26 + grit * 0.065) * (0.25 + 0.75 * speed[position])
        mono *= envelope(length, 0.12, 0.45)
        pans = [float(v) for v in event["pan"]]
        pan_times = [float(v) for v in event.get("pan_times", np.linspace(start, end, len(pans)).tolist())]
        pan = interp_curve(length, start, end, pan_times, pans)
        self.add("effects", start, pan_stereo(mono, pan), event["gain_db"])
        # Irregular structural ticks are quieter than the heavy contact rhythm.
        for when, pitch, offset in ((7.2, 1.15, -0.10), (13.9, 0.92, 0.18), (21.8, 1.31, -0.22)):
            absolute = start + when
            if absolute < end:
                tick = resample_pitch(self.samples["metal_short"], pitch)
                tick *= envelope(len(tick), 0.001, 0.05)
                self.add("effects", absolute, pan_stereo(tick * 0.18, offset), event["gain_db"] - 1.0)

    def seam_flutter(self, event: dict) -> None:
        start = float(event["start"])
        pan = float(event.get("pan", 0.0))
        count = int(event.get("count", 7))
        spacing = float(event.get("spacing", 0.048))
        for index in range(count):
            length = round((0.28 - min(index, 5) * 0.018) * RATE)
            t = np.arange(length) / RATE
            frequency = 78.0 + index * 8.5
            body = np.sin(2 * math.pi * frequency * t) * np.exp(-t * (19.0 + index * 1.7))
            rattle = spectral_noise(self.rng, length, 120, 1_700, tilt=-0.64) * np.exp(-t * (31.0 + index * 2.0))
            mono = body * (0.46 - index * 0.035) + rattle * 0.10
            self.add("effects", start + index * spacing, pan_stereo(mono, np.clip(pan + (-0.08 + index * 0.025), -1.0, 1.0)), event["gain_db"] - index * 0.5)
        sample = resample_pitch(self.samples["slam_heavy"], 0.82)
        self.add("effects", start, pan_stereo(sample * 0.34, pan), event["gain_db"] - 2.0)

    def mass_passby(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        position = np.linspace(-1.0, 1.0, length, endpoint=False)
        proximity = np.exp(-7.0 * position * position)
        pressure = spectral_noise(self.rng, length, 24, 430, tilt=-0.72)
        air = spectral_noise(self.rng, length, 180, 3_700, tilt=-0.25)
        frequency = 58.0 * (1.15 - 0.30 * smoothstep((position + 1.0) * 0.5))
        body = oscillator(frequency) * 0.34
        mono = (pressure * 0.22 + air * 0.06 + body) * proximity * envelope(length, 0.025, 0.08)
        pans = event.get("pan", [-1.0, 1.0])
        pan = np.linspace(float(pans[0]), float(pans[-1]), length)
        self.add("effects", start, pan_stereo(mono, pan), event["gain_db"])

    def horn(self, event: dict) -> None:
        length = round((event["end"] - event["start"]) * RATE)
        t = np.arange(length) / RATE
        vibrato = 1.0 + 0.003 * np.sin(2 * math.pi * 5.2 * t)
        mono = (
            oscillator(np.full(length, 372.0) * vibrato) * 0.48
            + oscillator(np.full(length, 468.0) * vibrato, phase=0.7) * 0.37
            + oscillator(np.full(length, 744.0), phase=0.2) * 0.10
        )
        mono *= envelope(length, 0.025, 0.06) * 0.32
        self.add("effects", event["start"], pan_stereo(mono, float(event.get("pan", 0.0))), event["gain_db"])

    def tire_brake(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        t = np.arange(length) / RATE
        squeal_frequency = 890.0 - 290.0 * smoothstep(t / max(end - start, 0.1))
        squeal_frequency *= 1.0 + 0.018 * np.sin(2 * math.pi * 6.7 * t)
        harmonic = oscillator(squeal_frequency) * 0.11 + oscillator(squeal_frequency * 1.96, phase=0.7) * 0.045
        friction = spectral_noise(self.rng, length, 240, 5_200, tilt=-0.28) * 0.17
        pulse = 0.73 + 0.20 * np.sin(2 * math.pi * 3.3 * t + 0.8)
        mono = (harmonic + friction) * pulse * envelope(length, 0.08, 0.35)
        pans = event.get("pan", [0.0, 0.0])
        if not isinstance(pans, list):
            pans = [float(pans)]
        pan = np.linspace(float(pans[0]), float(pans[-1]), length)
        self.add("effects", start, pan_stereo(mono, pan), event["gain_db"])

    def passby(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        t = np.linspace(-1.0, 1.0, length, endpoint=False)
        proximity = np.exp(-4.8 * t * t)
        frequency = 128.0 * (1.0 - 0.23 * smoothstep((t + 1.0) / 2.0))
        motor = oscillator(frequency) * 0.22 + oscillator(frequency * 2.0, phase=0.4) * 0.10
        rush = spectral_noise(self.rng, length, 90, 7_000, tilt=0.05) * 0.24
        mono = (motor + rush) * proximity * envelope(length, 0.015, 0.06)
        pans = event.get("pan", [-1.0, 1.0])
        pan = np.linspace(float(pans[0]), float(pans[-1]), length)
        self.add("effects", start, pan_stereo(mono, pan), event["gain_db"])

    def air_brake(self, event: dict) -> None:
        length = round((event["end"] - event["start"]) * RATE)
        t = np.arange(length) / RATE
        hiss = spectral_noise(self.rng, length, 190, 7_800, tilt=-0.2)
        pressure = np.exp(-t * 2.7) * (1.0 - np.exp(-t * 45.0))
        mono = hiss * pressure * 0.24
        self.add("effects", event["start"], pan_stereo(mono, float(event.get("pan", 0.0))), event["gain_db"])

    def gravel(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        stereo = np.zeros((length, 2), dtype=np.float64)
        duration = end - start
        cluster_count = max(18, round(duration * 8.0))
        positions = np.sort(self.rng.integers(0, length, cluster_count))
        for index, position in enumerate(positions):
            progress = position / max(length - 1, 1)
            tail_n = min(round(self.rng.uniform(0.025, 0.095) * RATE), length - position)
            tail_t = np.arange(tail_n) / RATE
            grain_attack = 1.0 - np.exp(-tail_t * 520.0)
            spray = spectral_noise(self.rng, tail_n, 420, 10_500, tilt=0.18) * np.exp(-tail_t * self.rng.uniform(36.0, 74.0)) * grain_attack
            pebble = np.sin(2 * math.pi * self.rng.uniform(780, 3_900) * tail_t) * np.exp(-tail_t * self.rng.uniform(75.0, 140.0)) * grain_attack
            amount = (0.12 + 0.19 * smoothstep(np.asarray(progress))) * self.rng.uniform(0.65, 1.25)
            if progress > 0.72:
                amount *= max(0.18, 1.0 - (progress - 0.72) / 0.28)
            burst = (spray * 0.42 + pebble * 0.30) * amount
            local_pan = np.clip(np.interp(progress, [0.0, 1.0], [float(event["pan"][0]), float(event["pan"][-1])]) + self.rng.uniform(-0.65, 0.65), -1.0, 1.0)
            stereo[position:position + tail_n] += pan_stereo(burst, local_pan)
        # A low, irregular crunch connects the separate sprays without becoming
        # another broadband fan layer.
        t = np.arange(length) / RATE
        crunch = spectral_noise(self.rng, length, 38, 260, tilt=-0.82)
        gate = np.square(np.clip(np.sin(2 * math.pi * (2.8 + 0.7 * t / max(duration, 0.1)) * t), 0.0, 1.0))
        pan = np.linspace(float(event["pan"][0]), float(event["pan"][-1]), length)
        stereo += pan_stereo(crunch * gate * 0.045 * envelope(length, 0.08, 0.55), pan)
        self.add("effects", start, stereo, event["gain_db"])

    def barrel_crash(self, event: dict) -> None:
        pan = float(event.get("pan", 0.0))
        # The first contact carries the mass of the cable spool and ground.  It
        # is deliberately low and broad, with separate delayed yard reflections.
        main_length = round(4.2 * RATE)
        t = np.arange(main_length) / RATE
        sub_frequency = 48.0 - 27.0 * smoothstep(t / 0.58)
        sub = oscillator(sub_frequency) * np.exp(-t * 2.1)
        structure = (
            np.sin(2 * math.pi * 74.0 * t) * np.exp(-t * 3.3)
            + 0.52 * np.sin(2 * math.pi * 113.0 * t + 0.4) * np.exp(-t * 4.7)
        )
        body_noise = spectral_noise(self.rng, main_length, 32, 780, tilt=-0.88) * np.exp(-t * 2.45)
        fracture = spectral_noise(self.rng, main_length, 160, 7_800, tilt=-0.18) * np.exp(-t * 10.5)
        main = sub * 0.72 + structure * 0.31 + body_noise * 0.22 + fracture * 0.12
        slam = resample_pitch(self.samples["slam_heavy"], 0.54)
        main[:len(slam)] += slam * 1.05
        self.add("effects", event["start"], pan_stereo(main, pan), event["gain_db"])
        for delay, echo_pan, attenuation in ((0.083, -0.72, -7.0), (0.176, 0.86, -10.0), (0.322, -0.34, -13.0)):
            reflected = (body_noise * 0.34 + structure * 0.20) * np.exp(-t * 0.42)
            self.add("effects", float(event["start"]) + delay, pan_stereo(reflected, echo_pan), event["gain_db"] + attenuation)
        for index, offset in enumerate(event.get("hits", [0.0])):
            if index == 0:
                continue
            source_name = "slam_heavy" if index == 0 else ("metal_cold" if index % 2 else "metal_short")
            pitch = [0.74, 1.18, 0.91, 1.36, 0.82][index % 5]
            sample = resample_pitch(self.samples[source_name], pitch)
            tail_length = round((1.75 - min(index, 4) * 0.15) * RATE)
            t = np.arange(tail_length) / RATE
            body = np.sin(2 * math.pi * (67.0 + index * 23.0) * t) * np.exp(-t * (3.9 + index * 0.65))
            noise = spectral_noise(self.rng, tail_length, 70, 4_300, tilt=-0.48) * np.exp(-t * 6.4)
            mono = body * 0.38 + noise * 0.16
            mono[:len(sample)] += sample * 0.31
            hit_pan = np.clip(pan + [-0.08, 0.16, -0.22, 0.31, -0.13][index % 5], -1.0, 1.0)
            self.add("effects", event["start"] + float(offset), pan_stereo(mono, hit_pan), event["gain_db"] - 2.0 - index * 0.65)
        # Multi-direction stones and barrel fragments carry beyond the initial hit.
        for delay, fragment_pan, level in ((0.12, -0.78, 0.22), (0.29, 0.91, 0.18), (0.58, -0.35, 0.16), (1.03, 0.62, 0.13), (1.62, -0.88, 0.09), (2.25, 0.38, 0.07)):
            fragment_length = round(0.32 * RATE)
            ft = np.arange(fragment_length) / RATE
            fragment = spectral_noise(self.rng, fragment_length, 280, 9_800, tilt=0.05) * np.exp(-ft * 18.0)
            fragment += np.sin(2 * math.pi * (710.0 + delay * 930.0) * ft) * np.exp(-ft * 42.0) * 0.35
            self.add("effects", float(event["start"]) + delay, pan_stereo(fragment * level, fragment_pan), event["gain_db"])

    def dust_tail(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        t = np.arange(length) / RATE
        low = spectral_noise(self.rng, length, 28, 260, tilt=-0.86)
        grit = spectral_noise(self.rng, length, 720, 7_200, tilt=-0.12)
        decay = np.exp(-t * 0.78) * (1.0 - np.exp(-t * 11.0))
        flutter = 0.22 + 0.78 * np.square(np.clip(np.sin(2 * math.pi * (1.8 + 0.14 * t) * t), 0.0, 1.0))
        mono = (low * 0.18 + grit * 0.045 * flutter) * decay
        pans = event.get("pan", [0.0, 0.0])
        pan = np.linspace(float(pans[0]), float(pans[-1]), length)
        self.add("effects", start, pan_stereo(mono, pan), event["gain_db"])

    def native_segment(self, source: Path, event: dict) -> None:
        start = float(event["start"])
        duration = float(event["end"]) - start
        decoded = decode_audio(source, start=float(event.get("source_in", 0.0)), duration=duration, channels=2)
        target_length = round(duration * RATE)
        if len(decoded) < target_length:
            decoded = np.pad(decoded, ((0, target_length - len(decoded)), (0, 0)))
        decoded = decoded[:target_length]
        decoded *= envelope(len(decoded), 0.10, 0.20)[:, None]
        self.add("native", start, decoded, float(event.get("gain_db", -30.0)))

    def render_event(self, event: dict) -> None:
        handler = getattr(self, event["kind"], None)
        if handler is None:
            raise ValueError(f"unsupported event kind: {event['kind']}")
        handler(event)

    def apply_duck_windows(self, windows: list[dict]) -> None:
        for window in windows:
            start = float(window["start"])
            end = float(window["end"])
            first = max(0, round(start * RATE))
            last = min(self.length, round(end * RATE))
            if last <= first:
                continue
            gain = db(float(window["gain_db"]))
            fade_in = min(last - first, max(1, round(float(window.get("fade_in", 0.08)) * RATE)))
            fade_out = min(last - first, max(1, round(float(window.get("fade_out", 0.015)) * RATE)))
            curve = np.full(last - first, gain, dtype=np.float64)
            curve[:fade_in] = 1.0 + (gain - 1.0) * smoothstep(np.linspace(0.0, 1.0, fade_in))
            curve[-fade_out:] = gain + (1.0 - gain) * smoothstep(np.linspace(0.0, 1.0, fade_out))
            for stem_name in window["stems"]:
                self.stems[stem_name][first:last] *= curve[:, None]


def load_samples() -> tuple[dict[str, np.ndarray], dict[str, dict[str, str]]]:
    decoded: dict[str, np.ndarray] = {}
    receipt: dict[str, dict[str, str]] = {}
    for name, path in SAMPLES.items():
        if not path.is_file():
            raise FileNotFoundError(path)
        actual_hash = sha256(path)
        if actual_hash != EXPECTED_SAMPLE_HASHES[name]:
            raise RuntimeError(f"sample hash mismatch: {name}")
        decoded[name] = decode_audio(path, channels=1)
        receipt[name] = {"path": str(path.relative_to(ROOT)), "sha256": actual_hash, "license": "CC0-1.0"}
    return decoded, receipt


def loudnorm(premaster: Path, destination: Path, target_i: float, target_tp: float, target_lra: float) -> dict[str, float]:
    measurement = run([
        *FFMPEG, "-loglevel", "info", "-i", str(premaster), "-af",
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
        "-f", "null", "-",
    ], capture=True)
    match = re.search(r'\{\s*"input_i".*?\}', measurement.stderr, re.DOTALL)
    if not match:
        raise RuntimeError("FFmpeg loudnorm measurement missing")
    values = json.loads(match.group())
    filter_value = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:"
        f"measured_I={values['input_i']}:measured_TP={values['input_tp']}:"
        f"measured_LRA={values['input_lra']}:measured_thresh={values['input_thresh']}:"
        f"offset={values['target_offset']}:linear=true:print_format=summary"
    )
    run([*FFMPEG, "-y", "-i", str(premaster), "-af", filter_value, "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s24le", str(destination)])
    output_measurement = run([
        *FFMPEG, "-loglevel", "info", "-i", str(destination), "-af",
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
        "-f", "null", "-",
    ], capture=True)
    output_match = re.search(r'\{\s*"input_i".*?\}', output_measurement.stderr, re.DOTALL)
    if not output_match:
        raise RuntimeError("FFmpeg output loudness measurement missing")
    output_values = json.loads(output_match.group())
    correction_db = target_i - float(output_values["input_i"])
    if correction_db < -0.05 or (
        correction_db > 0.05
        and float(output_values["input_tp"]) + correction_db <= target_tp
    ):
        corrected = destination.with_name(f"{destination.stem}-gainfix{destination.suffix}")
        run([
            *FFMPEG, "-y", "-i", str(destination), "-af", f"volume={correction_db:.4f}dB",
            "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s24le", str(corrected),
        ])
        os.replace(corrected, destination)
        output_measurement = run([
            *FFMPEG, "-loglevel", "info", "-i", str(destination), "-af",
            f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
            "-f", "null", "-",
        ], capture=True)
        output_match = re.search(r'\{\s*"input_i".*?\}', output_measurement.stderr, re.DOTALL)
        if not output_match:
            raise RuntimeError("FFmpeg corrected loudness measurement missing")
        output_values = json.loads(output_match.group())
    return {
        "input_lufs": float(values["input_i"]),
        "input_true_peak_dbtp": float(values["input_tp"]),
        "input_lra_lu": float(values["input_lra"]),
        "target_offset_lu": float(values["target_offset"]),
        "post_gain_correction_db": round(correction_db, 4),
        "output_lufs": float(output_values["input_i"]),
        "output_true_peak_dbtp": float(output_values["input_tp"]),
        "output_lra_lu": float(output_values["input_lra"]),
    }


def validate_timeline(data: dict) -> None:
    if data.get("schema") != "runaway-port-sound-timeline-v1":
        raise ValueError("unsupported timeline schema")
    if int(data["sample_rate"]) != RATE:
        raise ValueError("timeline sample rate must be 48000")
    duration = float(data["duration_seconds"])
    if not 30.0 <= duration <= 45.0:
        raise ValueError("timeline duration must stay within 30–45 seconds")
    ids: set[str] = set()
    for event in data["events"]:
        event_id = str(event["id"])
        if event_id in ids:
            raise ValueError(f"duplicate event id: {event_id}")
        ids.add(event_id)
        start = float(event["start"])
        end = float(event.get("end", start + 0.001))
        if start < 0 or start >= duration or end <= start or end > duration + 0.001:
            raise ValueError(f"invalid event range: {event_id}")
        if "dialog" in event["kind"] or "voice" in event["kind"]:
            raise ValueError(f"dialogue is forbidden in this version: {event_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeline", type=Path, default=DEFAULT_TIMELINE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--runtime-dir", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--native-bed", type=Path, help="optional reviewed source clip containing ambience only")
    parser.add_argument("--native-in", type=float, default=0.0, help="source in point for --native-bed")
    parser.add_argument("--native-gain-db", type=float, default=-30.0)
    args = parser.parse_args()

    started = time.monotonic()
    timeline = json.loads(args.timeline.read_text(encoding="utf-8"))
    validate_timeline(timeline)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    args.runtime_dir.mkdir(parents=True, exist_ok=True)
    samples, sample_receipt = load_samples()
    soundtrack = Soundtrack(float(timeline["duration_seconds"]), int(timeline["seed"]), samples)
    for event in timeline["events"]:
        soundtrack.render_event(event)
    for event in timeline.get("native_segments", []):
        source = Path(event["source"])
        soundtrack.native_segment(source, event)
    native_receipt = None
    if args.native_bed:
        if args.native_gain_db > -24.0:
            raise ValueError("native bed must remain at or below -24 dB")
        event = {
            "start": 0.0,
            "end": float(timeline["duration_seconds"]),
            "source_in": args.native_in,
            "gain_db": args.native_gain_db,
        }
        soundtrack.native_segment(args.native_bed, event)
        native_receipt = {
            "sha256": sha256(args.native_bed),
            "source_in": args.native_in,
            "gain_db": args.native_gain_db,
            "review_required": "speech-and-music-free ambience only",
        }

    soundtrack.apply_duck_windows(timeline["mix"].get("duck_windows", []))

    stem_paths = {}
    for stem_name, audio in soundtrack.stems.items():
        if stem_name == "native" and not np.any(audio):
            continue
        raw_path = args.runtime_dir / f"{stem_name}.wav"
        write_pcm32(raw_path, audio)
        final_path = args.output_dir / f"stem-{stem_name}.flac"
        run([*FFMPEG, "-y", "-i", str(raw_path), "-ar", str(RATE), "-ac", "2", "-c:a", "flac", "-compression_level", "8", str(final_path)])
        stem_paths[stem_name] = final_path

    premix = sum(soundtrack.stems.values())
    peak = float(np.max(np.abs(premix)))
    if peak > 0.96:
        premix *= 0.96 / peak
    premaster = args.runtime_dir / "premaster.wav"
    write_pcm32(premaster, premix)
    mix_wav = args.output_dir / "mix.wav"
    mix_targets = timeline["mix"]
    normalize_receipt = loudnorm(
        premaster,
        mix_wav,
        float(mix_targets["target_lufs"]),
        float(mix_targets["target_true_peak_dbtp"]),
        float(mix_targets["target_lra_lu"]),
    )
    mix_m4a = args.output_dir / "mix.m4a"
    run([*FFMPEG, "-y", "-i", str(mix_wav), "-ar", str(RATE), "-ac", "2", "-c:a", "aac", "-b:a", "320k", str(mix_m4a)])

    outputs = {}
    for path in [*stem_paths.values(), mix_wav, mix_m4a]:
        outputs[path.name] = {"bytes": path.stat().st_size, "sha256": sha256(path)}
    receipt = {
        "schema": "runaway-port-sound-build-v3",
        "title": timeline["title"],
        "dialogue_free": True,
        "duration_seconds": timeline["duration_seconds"],
        "sample_rate": RATE,
        "channels": 2,
        "timeline_sha256": sha256(args.timeline),
        "events": [{"id": event["id"], "kind": event["kind"], "start": event["start"], "end": event.get("end")} for event in timeline["events"]],
        "cc0_samples_used": sample_receipt,
        "native_bed": native_receipt,
        "normalization": normalize_receipt,
        "duck_windows": timeline["mix"].get("duck_windows", []),
        "outputs": outputs,
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (HERE / "build.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
