#!/usr/bin/env python3
"""Render the original 64-second dialogue-free soundtrack for Crosshaul."""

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
RATE = 48_000
DEFAULT_TIMELINE = HERE / "timeline.json"
DEFAULT_OUTPUT = HERE / "outputs"
DEFAULT_RUNTIME = ROOT / ".runtime/crosshaul-sound"
FFMPEG = [
    "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2",
    "-filter_threads", "1", "-filter_complex_threads", "1",
]
SAMPLE_PATHS = {
    "glass_short": ROOT / "research/2026-12-16-keel/sound/samples/recorded-glass-short.ogg",
    "glass_tail": ROOT / "research/2026-12-16-keel/sound/samples/recorded-glass-tail.ogg",
    "metal_cold": ROOT / "research/2026-12-16-keel/sound/samples/recorded-metal-cold.ogg",
    "metal_short": ROOT / "research/2026-12-16-keel/sound/samples/recorded-metal-short.ogg",
    "slam_heavy": ROOT / "research/2026-12-16-keel/sound/samples/recorded-slam-heavy.ogg",
}
SAMPLE_HASHES = {
    "glass_short": "1a767c588055d9db08b548fbe32e0fb5ef9d998318fda269973e31f2d459c431",
    "glass_tail": "4bd640a2bd50919f78076b4f204a63dabf76915e74e9e6e8457444a40fee737f",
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


def smoothstep(value: np.ndarray | float) -> np.ndarray:
    clipped = np.clip(value, 0.0, 1.0)
    return clipped * clipped * (3.0 - 2.0 * clipped)


def envelope(length: int, attack: float, release: float) -> np.ndarray:
    result = np.ones(length, dtype=np.float64)
    attack_n = min(length, max(1, round(attack * RATE)))
    release_n = min(length, max(1, round(release * RATE)))
    result[:attack_n] *= smoothstep(np.linspace(0.0, 1.0, attack_n, endpoint=False))
    result[-release_n:] *= smoothstep(np.linspace(1.0, 0.0, release_n))
    return result


def curve(length: int, start: float, end: float, times: list[float], values: list[float]) -> np.ndarray:
    if len(times) != len(values):
        raise ValueError("curve times and values must have equal length")
    positions = np.linspace(start, end, length, endpoint=False)
    return np.interp(positions, np.asarray(times, dtype=np.float64), np.asarray(values, dtype=np.float64))


def pan_stereo(mono: np.ndarray, pan: float | np.ndarray) -> np.ndarray:
    value = np.clip(np.asarray(pan, dtype=np.float64), -1.0, 1.0)
    left = np.sqrt((1.0 - value) * 0.5)
    right = np.sqrt((1.0 + value) * 0.5)
    return np.column_stack((mono * left, mono * right))


def oscillator(frequency: np.ndarray, phase: float = 0.0) -> np.ndarray:
    return np.sin(phase + 2.0 * math.pi * np.cumsum(frequency) / RATE)


def spectral_noise(
    rng: np.random.Generator,
    length: int,
    low_hz: float,
    high_hz: float,
    tilt: float = 0.0,
) -> np.ndarray:
    if length <= 0:
        return np.empty(0, dtype=np.float64)
    source = rng.standard_normal(length)
    spectrum = np.fft.rfft(source)
    frequencies = np.fft.rfftfreq(length, 1.0 / RATE)
    low_edge = max(1.0, low_hz * 0.70)
    high_edge = min(RATE * 0.499, high_hz * 1.28)
    shape = smoothstep((frequencies - low_edge) / max(low_hz - low_edge, 1.0))
    shape *= smoothstep((high_edge - frequencies) / max(high_edge - high_hz, 1.0))
    if tilt:
        reference = max(low_hz, 30.0)
        shape *= np.power(np.maximum(frequencies, reference) / reference, tilt)
    signal = np.fft.irfft(spectrum * shape, n=length)
    rms = float(np.sqrt(np.mean(signal * signal)))
    return signal / max(rms, 1.0e-9)


def midi_frequency(note: float) -> float:
    return 440.0 * 2.0 ** ((note - 69.0) / 12.0)


def decode_audio(path: Path, start: float = 0.0, duration: float | None = None, channels: int = 1) -> np.ndarray:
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


def pitch_sample(source: np.ndarray, pitch: float) -> np.ndarray:
    length = max(1, int(len(source) / pitch))
    positions = np.arange(length, dtype=np.float64) * pitch
    return np.interp(positions, np.arange(len(source), dtype=np.float64), source, left=0.0, right=0.0)


def lowpass(signal: np.ndarray, cutoff_hz: float) -> np.ndarray:
    spectrum = np.fft.rfft(signal)
    frequencies = np.fft.rfftfreq(len(signal), 1.0 / RATE)
    transition = max(80.0, cutoff_hz * 0.28)
    shape = 1.0 - smoothstep((frequencies - cutoff_hz) / transition)
    return np.fft.irfft(spectrum * shape, n=len(signal))


def write_pcm32(path: Path, audio: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    safe = np.clip(audio, -0.999999, 0.999999)
    data = np.round(safe * 2_147_483_647.0).astype("<i4")
    with wave.open(str(path), "wb") as target:
        target.setnchannels(2)
        target.setsampwidth(4)
        target.setframerate(RATE)
        target.writeframes(data.tobytes())


class Renderer:
    def __init__(self, duration: float, seed: int, samples: dict[str, np.ndarray]) -> None:
        self.duration = duration
        self.length = round(duration * RATE)
        self.rng = np.random.default_rng(seed)
        self.samples = samples
        self.stems = {
            name: np.zeros((self.length, 2), dtype=np.float32)
            for name in ("ambience", "vehicles", "tow", "effects", "score")
        }
        self.stats = {
            "melody_note_count": 0,
            "tow_contact_count": 0,
            "crash_count": 0,
            "barrel_tumble_count": 0,
            "rollover_count": 0,
            "siren_active_seconds": 0.0,
            "h3_segment_count": 0,
        }

    def add(self, stem: str, start: float, stereo: np.ndarray, gain_db: float = 0.0) -> None:
        first = round(start * RATE)
        source_first = max(0, -first)
        target_first = max(0, first)
        count = min(len(stereo) - source_first, self.length - target_first)
        if count <= 0:
            return
        self.stems[stem][target_first:target_first + count] += (
            stereo[source_first:source_first + count] * db(gain_db)
        ).astype(np.float32)

    def city_ambience(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        block = 8.0
        position = start
        while position < end:
            block_end = min(end, position + block)
            length = round((block_end - position) * RATE)
            t = np.arange(length) / RATE
            road_l = spectral_noise(self.rng, length, 95, 1_900, -0.58)
            road_r = spectral_noise(self.rng, length, 110, 2_100, -0.54)
            movement = 0.022 + 0.035 * np.square(np.sin(2 * math.pi * 0.083 * (t + position) + 0.7))
            low = spectral_noise(self.rng, length, 25, 130, -0.9) * 0.012
            stereo = np.column_stack((road_l * movement + low, road_r * movement * 0.92 + low * 0.88))
            stereo *= envelope(length, 0.35, 0.35)[:, None] * 0.32
            self.add("ambience", position, stereo, event["gain_db"])
            position = block_end
        # Rainwater drops and distant street contacts give the bed shape without
        # a continuous fan-like wash.
        for when in (1.3, 6.7, 11.8, 18.6, 22.1, 37.4, 42.8, 57.7, 62.2):
            length = round(0.16 * RATE)
            t = np.arange(length) / RATE
            drop = np.sin(2 * math.pi * self.rng.uniform(620, 1_800) * t) * np.exp(-t * 48.0)
            self.add("ambience", when, pan_stereo(drop * 0.07, self.rng.uniform(-0.9, 0.9)), event["gain_db"] - 2.0)

    def engine(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        times = [float(v) for v in event["key_times"]]
        character_shift = 1.0 if event["character"] == "yellow" else 0.963
        harmonic_phases = [partial * 0.31 for partial in range(1, 6)]
        firing_phase = 0.0
        position = start
        while position < end:
            block_end = min(end, position + 8.0)
            length = round((block_end - position) * RATE)
            absolute_t = np.arange(length) / RATE + position
            base = curve(length, position, block_end, times, [float(v) for v in event["base_hz"]])
            presence = curve(length, position, block_end, times, [float(v) for v in event["presence"]])
            pan = curve(length, position, block_end, times, [float(v) for v in event["pan"]])
            # Keep acceleration continuous.  The earlier low-rate sine modulation
            # read as a helicopter-like cyclic "whoop" on sustained shots.
            base *= character_shift
            firing_radians = firing_phase + 2.0 * math.pi * np.cumsum(base * 0.54) / RATE
            firing = 0.94 + 0.06 * np.sin(firing_radians)
            firing_phase = float(firing_radians[-1] % (2.0 * math.pi))
            motor = np.zeros(length, dtype=np.float64)
            for harmonic_index, (partial, weight) in enumerate(((1, 1.0), (2, 0.54), (3, 0.28), (4, 0.15), (5, 0.08))):
                radians = harmonic_phases[harmonic_index] + 2.0 * math.pi * np.cumsum(base * partial) / RATE
                motor += weight * np.sin(radians)
                harmonic_phases[harmonic_index] = float(radians[-1] % (2.0 * math.pi))
            texture = spectral_noise(self.rng, length, 45, 1_350, -0.50)
            wet_road = spectral_noise(self.rng, length, 160, 3_200, -0.32)
            intake = spectral_noise(self.rng, length, 80, 1_900, -0.38)
            load = np.clip(np.abs(np.gradient(base)) * 0.7 + 0.16, 0.14, 0.78)
            speed_layer = np.clip((base - 55.0) / 90.0, 0.0, 1.0)
            mono = (
                motor * firing * 0.115
                + texture * (0.038 + load * 0.035)
                + wet_road * (0.026 + speed_layer * 0.026)
                + intake * np.square(speed_layer) * 0.040
            ) * (0.08 + 0.92 * presence)
            block_envelope = envelope(length, 0.004 if position > start else 0.24, 0.004 if block_end < end else 0.55)
            mono *= block_envelope
            self.add("vehicles", position, pan_stereo(mono, pan), event["gain_db"])
            position = block_end

    def tow_system(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        times = [float(v) for v in event["key_times"]]
        cycle_offset = 0.0
        contact_index = 0
        position = start
        while position < end:
            block_end = min(end, position + 8.0)
            length = round((block_end - position) * RATE)
            speed = curve(length, position, block_end, times, [float(v) for v in event["speed"]])
            pan = curve(length, position, block_end, times, [float(v) for v in event["pan"]])
            rotation_hz = 0.65 + speed * 3.8
            cycles = cycle_offset + np.cumsum(rotation_hz) / RATE
            ground = spectral_noise(self.rng, length, 24, 105, -0.94) * (0.010 + speed * 0.018)
            mono = ground
            contacts = np.flatnonzero(np.diff(np.floor(cycles), prepend=math.floor(cycle_offset)) > 0)
            for local_position in contacts:
                contact_n = min(round((0.10 + speed[local_position] * 0.05) * RATE), length - local_position)
                ct = np.arange(contact_n) / RATE
                attack = 1.0 - np.exp(-ct * 380.0)
                frequency = 58.0 + speed[local_position] * 30.0 + (contact_index % 4) * 6.0
                body = np.sin(2 * math.pi * frequency * ct) * np.exp(-ct * 21.0)
                grit = spectral_noise(self.rng, contact_n, 75, 720, -0.68) * attack * np.exp(-ct * 34.0)
                mono[local_position:local_position + contact_n] += (body * 0.25 + grit * 0.055) * (0.22 + speed[local_position] * 0.78)
                contact_index += 1
            mono *= envelope(length, 0.004 if position > start else 0.20, 0.004 if block_end < end else 0.65)
            self.add("tow", position, pan_stereo(mono, pan), event["gain_db"])
            cycle_offset = float(cycles[-1])
            position = block_end
        self.stats["tow_contact_count"] += contact_index

    def cable_strain(self, event: dict) -> None:
        size = float(event.get("size", 1.0))
        length = round((1.7 + size * 0.8) * RATE)
        t = np.arange(length) / RATE
        tension = 122.0 + 48.0 * size - 34.0 * smoothstep(t / 0.55)
        metal = oscillator(tension) * np.exp(-t * (3.2 - 0.8 * size))
        metal += oscillator(tension * 2.71, 0.8) * np.exp(-t * 6.2) * 0.28
        groan = spectral_noise(self.rng, length, 45, 520, -0.78) * np.exp(-t * 3.8)
        sample = pitch_sample(self.samples["metal_cold"], 0.72 + 0.25 * (1.0 - size))
        mono = metal * 0.27 + groan * 0.13
        mono[:len(sample)] += sample * 0.48
        self.add("tow", event["start"], pan_stereo(mono, float(event.get("pan", 0.0))), event["gain_db"])

    def wet_spray(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        t = np.arange(length) / RATE
        wash = spectral_noise(self.rng, length, 180, 7_200, -0.26)
        pulse = 0.18 + 0.82 * np.square(np.clip(np.sin(2 * math.pi * (5.2 + 0.35 * t) * t), 0.0, 1.0))
        low = spectral_noise(self.rng, length, 45, 360, -0.76) * 0.10
        mono = (wash * pulse * 0.20 + low) * envelope(length, 0.06, 0.16)
        pans = [float(v) for v in event["pan"]]
        pan = np.linspace(pans[0], pans[-1], length)
        self.add("effects", start, pan_stereo(mono, pan), event["gain_db"])

    def spark_shower(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        duration = end - start
        count = max(12, round(duration * 24))
        for index, offset in enumerate(np.sort(self.rng.uniform(0.0, duration, count))):
            length = round(self.rng.uniform(0.018, 0.070) * RATE)
            t = np.arange(length) / RATE
            attack = 1.0 - np.exp(-t * 800.0)
            fizz = spectral_noise(self.rng, length, 1_200, 15_000, 0.22) * attack * np.exp(-t * self.rng.uniform(55, 120))
            ping = np.sin(2 * math.pi * self.rng.uniform(1_600, 5_800) * t) * np.exp(-t * self.rng.uniform(70, 150))
            pan = np.clip(float(event.get("pan", 0.0)) + self.rng.uniform(-0.55, 0.55), -1.0, 1.0)
            self.add("effects", start + float(offset), pan_stereo((fizz * 0.14 + ping * 0.08), pan), event["gain_db"])

    def siren(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        t = np.arange(length) / RATE
        tone = int(event.get("tone", 0))
        cycle = 1.58 + tone * 0.17
        sweep = 0.5 + 0.5 * np.sin(2 * math.pi * t / cycle + tone * 1.1)
        low = 545.0 + tone * 26.0
        high = 765.0 + tone * 34.0
        frequency = low + (high - low) * smoothstep(sweep)
        frequency *= 1.0 + 0.003 * np.sin(2 * math.pi * 4.4 * t)
        horn = oscillator(frequency) * 0.26
        horn += oscillator(frequency * 1.997, 0.7) * 0.105
        horn += oscillator(frequency * 3.01, 0.2) * 0.032
        texture = spectral_noise(self.rng, length, 240, 3_100, -0.62) * 0.018
        presence_values = [float(v) for v in event["presence"]]
        presence_times = [float(v) for v in event.get("presence_times", np.linspace(start, end, len(presence_values)).tolist())]
        presence = curve(length, start, end, presence_times, presence_values)
        pans = [float(v) for v in event["pan"]]
        pan_times = [float(v) for v in event.get("pan_times", np.linspace(start, end, len(pans)).tolist())]
        pan = curve(length, start, end, pan_times, pans)
        activity = np.zeros(length, dtype=np.float64)
        for window_start, window_end in event.get("activity_windows", [[start, end]]):
            first = max(0, round((float(window_start) - start) * RATE))
            last = min(length, round((float(window_end) - start) * RATE))
            if last <= first:
                continue
            activity[first:last] = envelope(last - first, 0.12, 0.18)
            self.stats["siren_active_seconds"] += float(window_end) - float(window_start)
        mono = (horn + texture) * presence * activity
        self.add("effects", start, pan_stereo(mono, pan), event["gain_db"])

    def vault_scrape(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        t = np.arange(length) / RATE
        contact = spectral_noise(self.rng, length, 95, 2_200, -0.52)
        gate = 0.18 + 0.82 * np.square(np.clip(np.sin(2 * math.pi * (4.1 + 0.24 * t) * t), 0.0, 1.0))
        resonance = np.sin(2 * math.pi * (176.0 + 22.0 * np.sin(2 * math.pi * 0.7 * t)) * t) * 0.12
        mono = (contact * gate * 0.16 + resonance) * envelope(length, 0.05, 0.20)
        pans = [float(v) for v in event["pan"]]
        pan = np.linspace(pans[0], pans[-1], length)
        self.add("tow", start, pan_stereo(mono, pan), event["gain_db"])
        for index, offset in enumerate(np.arange(0.18, end - start, 0.47)):
            sample = pitch_sample(self.samples["metal_short"], 0.82 + (index % 4) * 0.17)
            sample *= envelope(len(sample), 0.001, 0.06) * 0.24
            local_pan = np.interp(offset, [0.0, end - start], pans)
            self.add("tow", start + float(offset), pan_stereo(sample, local_pan), event["gain_db"] - 2.0)

    def tire_drift(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        t = np.arange(length) / RATE
        frequency = 970.0 - 260.0 * smoothstep(t / max(end - start, 0.1))
        frequency *= 1.0 + 0.021 * np.sin(2 * math.pi * 6.1 * t)
        squeal = oscillator(frequency) * 0.12 + oscillator(frequency * 1.93, 0.7) * 0.05
        spray = spectral_noise(self.rng, length, 260, 6_800, -0.22) * 0.16
        modulation = 0.58 + 0.34 * np.square(np.sin(2 * math.pi * 2.8 * t + 0.5))
        mono = (squeal + spray) * modulation * envelope(length, 0.12, 0.40)
        pans = [float(v) for v in event["pan"]]
        pan = np.linspace(pans[0], pans[-1], length)
        self.add("effects", start, pan_stereo(mono, pan), event["gain_db"])

    def vehicle_passby(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        closest = float(event["closest"])
        length = round((end - start) * RATE)
        absolute = np.arange(length) / RATE + start
        half_width = max(0.12, max(closest - start, end - closest))
        position = np.clip((absolute - closest) / half_width, -1.0, 1.0)
        proximity = np.exp(-5.5 * position * position)
        engine_frequency = 134.0 * (1.17 - 0.31 * smoothstep((position + 1.0) * 0.5))
        engine = oscillator(engine_frequency) * 0.22 + oscillator(engine_frequency * 2.01, 0.5) * 0.08
        air = spectral_noise(self.rng, length, 95, 7_200, 0.02) * 0.20
        wet = spectral_noise(self.rng, length, 320, 5_800, -0.12) * 0.10
        mono = (engine + air + wet) * proximity * envelope(length, 0.02, 0.06)
        pans = [float(v) for v in event["pan"]]
        pan = np.linspace(pans[0], pans[-1], length)
        self.add("effects", start, pan_stereo(mono, pan), event["gain_db"])

    def mass_swing(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        position = np.linspace(-1.0, 1.0, length, endpoint=False)
        proximity = np.exp(-4.8 * position * position)
        pressure = spectral_noise(self.rng, length, 24, 420, -0.74)
        air = spectral_noise(self.rng, length, 170, 3_200, -0.32)
        body_freq = 54.0 * (1.15 - 0.28 * smoothstep((position + 1.0) * 0.5))
        body = oscillator(body_freq) * 0.31
        scrape_gate = 0.20 + 0.80 * np.square(np.clip(np.sin(2 * math.pi * (2.0 + 0.8 * (position + 1.0)) * np.arange(length) / RATE), 0, 1))
        mono = (pressure * 0.19 + air * 0.045 + body + air * scrape_gate * 0.035) * proximity
        mono *= envelope(length, 0.08, 0.20)
        pans = [float(v) for v in event["pan"]]
        pan = np.linspace(pans[0], pans[-1], length)
        self.add("tow", start, pan_stereo(mono, pan), event["gain_db"])

    def crash(self, event: dict) -> None:
        start = float(event["start"])
        mass = float(event.get("mass", 1.0))
        pan = float(event.get("pan", 0.0))
        length = round((3.2 + mass * 1.4) * RATE)
        t = np.arange(length) / RATE
        sub_frequency = 53.0 - (22.0 + 9.0 * mass) * smoothstep(t / 0.58)
        sub = oscillator(sub_frequency) * np.exp(-t * (2.4 - mass * 0.45))
        structure = np.sin(2 * math.pi * (78.0 + 12.0 * mass) * t) * np.exp(-t * 3.7)
        body_noise = spectral_noise(self.rng, length, 30, 900, -0.82) * np.exp(-t * 2.8)
        fracture = spectral_noise(self.rng, length, 150, 8_000, -0.17) * np.exp(-t * 9.8)
        mono = sub * (0.52 + 0.25 * mass) + structure * 0.30 + body_noise * 0.19 + fracture * 0.10
        slam = pitch_sample(self.samples["slam_heavy"], 0.58 + (1.0 - mass) * 0.16)
        mono[:len(slam)] += slam * 0.95
        self.add("effects", start, pan_stereo(mono, pan), event["gain_db"])
        for delay, echo_pan, level in ((0.075, -0.82, -8.0), (0.158, 0.88, -11.0), (0.31, -0.28, -14.0)):
            echo = (body_noise * 0.29 + structure * 0.18) * np.exp(-t * 0.5)
            self.add("effects", start + delay, pan_stereo(echo, echo_pan), event["gain_db"] + level)
        if event.get("glass"):
            for index, delay in enumerate((0.035, 0.18, 0.46)):
                source = self.samples["glass_short" if index == 0 else "glass_tail"]
                glass = pitch_sample(source, (1.18, 0.91, 1.36)[index])
                glass *= envelope(len(glass), 0.001, 0.09) * (0.55 - index * 0.10)
                self.add("effects", start + delay, pan_stereo(glass, np.clip(pan + (-0.24 + index * 0.25), -1, 1)), event["gain_db"] - 3.0)
        for delay, fragment_pan, level in ((0.11, -0.75, 0.18), (0.34, 0.82, 0.15), (0.74, -0.30, 0.12), (1.35, 0.54, 0.08), (2.05, -0.66, 0.055)):
            n = round(0.30 * RATE)
            ft = np.arange(n) / RATE
            fragment = spectral_noise(self.rng, n, 250, 9_600, 0.02) * np.exp(-ft * 19.0)
            self.add("effects", start + delay, pan_stereo(fragment * level, fragment_pan), event["gain_db"])
        self.stats["crash_count"] += 1

    def barrel_tumble(self, event: dict) -> None:
        start = float(event["start"])
        pan = float(event.get("pan", 0.0))
        size = float(event.get("size", 0.6))
        for index, delay in enumerate((0.0, 0.14, 0.34, 0.67)):
            length = round((0.70 - index * 0.08) * RATE)
            t = np.arange(length) / RATE
            hollow = np.sin(2 * math.pi * (96.0 + index * 21.0) * t) * np.exp(-t * (5.6 + index))
            contact = spectral_noise(self.rng, length, 85, 2_700, -0.48) * np.exp(-t * 8.5)
            sample = pitch_sample(self.samples["metal_short"], 0.92 + index * 0.16)
            mono = hollow * 0.24 * size + contact * 0.08
            mono[:len(sample)] += sample * 0.22
            self.add("effects", start + delay, pan_stereo(mono, np.clip(pan + (-0.16 + index * 0.11), -1, 1)), event["gain_db"] - index * 0.8)
        self.stats["barrel_tumble_count"] += 1

    def body_fold(self, event: dict) -> None:
        start = float(event["start"])
        pan = float(event.get("pan", 0.0))
        size = float(event.get("size", 0.8))
        length = round(2.2 * RATE)
        t = np.arange(length) / RATE
        sheet = (
            np.sin(2 * math.pi * (118.0 - 32.0 * smoothstep(t / 0.48)) * t)
            + 0.46 * np.sin(2 * math.pi * 247.0 * t + 0.4)
        ) * np.exp(-t * 4.1)
        crease = spectral_noise(self.rng, length, 105, 3_100, -0.46) * np.exp(-t * 7.2)
        sample = pitch_sample(self.samples["metal_cold"], 0.68)
        mono = sheet * 0.34 * size + crease * 0.12
        mono[:len(sample)] += sample * 0.48
        self.add("effects", start, pan_stereo(mono, pan), event["gain_db"])

    def rollover(self, event: dict) -> None:
        start = float(event["start"])
        pan = float(event.get("pan", 0.0))
        size = float(event.get("size", 0.9))
        for index, delay in enumerate((0.0, 0.31, 0.70, 1.15)):
            length = round((1.35 - index * 0.13) * RATE)
            t = np.arange(length) / RATE
            body = np.sin(2 * math.pi * (64.0 + index * 18.0) * t) * np.exp(-t * (3.8 + index * 0.7))
            scrape = spectral_noise(self.rng, length, 48, 2_900, -0.58) * np.exp(-t * (5.0 + index))
            sample = pitch_sample(self.samples["slam_heavy" if index in (0, 3) else "metal_cold"], 0.70 + index * 0.12)
            mono = body * 0.44 * size + scrape * 0.13
            mono[:len(sample)] += sample * (0.50 - index * 0.055)
            self.add("effects", start + delay, pan_stereo(mono, np.clip(pan + (-0.12 + index * 0.16), -1, 1)), event["gain_db"] - index * 1.0)
        self.stats["rollover_count"] += 1

    def glass_land(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        count = 14
        pans = [float(v) for v in event["pan"]]
        for index, when in enumerate(np.sort(self.rng.uniform(start, end, count))):
            source = self.samples["glass_short" if index % 3 == 0 else "glass_tail"]
            sample = pitch_sample(source, self.rng.uniform(1.05, 1.85))
            sample *= envelope(len(sample), 0.001, 0.07) * self.rng.uniform(0.10, 0.28)
            progress = (when - start) / max(end - start, 0.001)
            pan = np.clip(np.interp(progress, [0, 1], pans) + self.rng.uniform(-0.32, 0.32), -1, 1)
            self.add("effects", float(when), pan_stereo(sample, pan), event["gain_db"])

    def underpass(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        length = round((end - start) * RATE)
        t = np.arange(length) / RATE
        roar = spectral_noise(self.rng, length, 42, 780, -0.72)
        rhythm = 0.18 + 0.82 * np.square(np.clip(np.sin(2 * math.pi * (1.7 + 0.08 * t) * t), 0, 1))
        body = (roar * 0.12 * rhythm + np.sin(2 * math.pi * 71.0 * t) * 0.05) * envelope(length, 0.35, 0.45)
        body_rms = float(np.sqrt(np.mean(body * body)))
        body *= 0.085 / max(body_rms, 1.0e-9)
        body = np.tanh(body * 2.2) / 2.2
        pans = [float(v) for v in event["pan"]]
        pan = np.linspace(pans[0], pans[-1], length)
        self.add("ambience", start, pan_stereo(body, pan), event["gain_db"])
        # Pillar reflections arrive as short, alternating low-mid tails.
        for when in np.arange(start + 1.1, end, 1.35):
            n = round(0.42 * RATE)
            et = np.arange(n) / RATE
            echo = spectral_noise(self.rng, n, 85, 720, -0.68) * np.exp(-et * 8.0)
            self.add("ambience", float(when), pan_stereo(echo * 0.09, -0.55 if int(when * 10) % 2 else 0.55), event["gain_db"])

    def debris_field(self, event: dict) -> None:
        start, end = float(event["start"]), float(event["end"])
        count = round((end - start) * 11)
        for when in np.sort(self.rng.uniform(start, end, count)):
            n = round(self.rng.uniform(0.025, 0.14) * RATE)
            t = np.arange(n) / RATE
            attack = 1.0 - np.exp(-t * 520.0)
            debris = spectral_noise(self.rng, n, 180, 9_800, 0.02) * attack * np.exp(-t * self.rng.uniform(24, 65))
            pan_progress = (when - start) / max(end - start, 0.01)
            pans = [float(v) for v in event["pan"]]
            pan = np.clip(np.interp(pan_progress, [0, 1], pans) + self.rng.uniform(-0.55, 0.55), -1, 1)
            self.add("effects", float(when), pan_stereo(debris * self.rng.uniform(0.05, 0.15), pan), event["gain_db"])

    def render_score(self, score: dict, gain_db: float = -12.0) -> None:
        root = int(score["root_midi"])
        motif = [int(v) for v in score["motif_intervals"]]
        note_index = 0
        for section in score["sections"]:
            start, end = float(section["start"]), float(section["end"])
            bpm0, bpm1 = [float(v) for v in section["bpm"]]
            energy0, energy1 = [float(v) for v in section["energy"]]
            transpose = int(section["transpose"])
            cursor = start
            while cursor < end - 0.05:
                progress = (cursor - start) / max(end - start, 0.001)
                bpm = bpm0 + (bpm1 - bpm0) * progress
                energy = energy0 + (energy1 - energy0) * progress
                beat = 60.0 / max(bpm, 30.0)
                # Keep the theme in cello / low-viola register.  The former
                # octave lift and clean sine partials sounded like a whistle.
                note = root + transpose + motif[note_index % len(motif)]
                duration = min(beat * (0.72 if note_index % 4 else 1.15), end - cursor)
                n = max(1, round(duration * RATE))
                t = np.arange(n) / RATE
                frequency = midi_frequency(note) * (1.0 + 0.0008 * np.sin(2 * math.pi * 4.3 * t))
                melody = oscillator(np.full(n, frequency)) * 0.18
                melody += oscillator(np.full(n, frequency * 2.0), 0.5) * 0.032
                melody += oscillator(np.full(n, frequency * 3.0), 1.1) * 0.012
                bow = spectral_noise(self.rng, n, 75, 1_250, -0.78) * 0.026
                phrase = (melody + bow) * envelope(n, min(0.12, duration * 0.28), min(0.22, duration * 0.38)) * energy
                phrase = lowpass(phrase, 1_150.0)
                pan = (-0.24, 0.18, -0.08, 0.26)[note_index % 4]
                self.add("score", cursor, pan_stereo(phrase, pan), gain_db)
                # Low-string pulse on every second melodic note.
                if note_index % 2 == 0:
                    low_n = round(min(beat * 1.2, 1.25) * RATE)
                    lt = np.arange(low_n) / RATE
                    low_frequency = midi_frequency(root + transpose - 12)
                    low = np.sin(2 * math.pi * low_frequency * lt) * np.exp(-lt * (3.2 + 1.2 * (1.0 - energy)))
                    low += spectral_noise(self.rng, low_n, 42, 260, -0.9) * np.exp(-lt * 6.0) * 0.10
                    self.add("score", cursor, pan_stereo(low * energy * 0.50, 0.0), gain_db)
                note_index += 1
                cursor += beat
        self.stats["melody_note_count"] = note_index
        for accent in score["accent_times"]:
            n = round(1.4 * RATE)
            t = np.arange(n) / RATE
            pitch = 46.0 - 18.0 * smoothstep(t / 0.42)
            thump = oscillator(pitch) * np.exp(-t * 4.2)
            texture = spectral_noise(self.rng, n, 45, 340, -0.92) * np.exp(-t * 6.4)
            sample = pitch_sample(self.samples["slam_heavy"], 0.82)
            mono = thump * 0.50 + texture * 0.11
            mono[:len(sample)] += sample * 0.20
            self.add("score", float(accent), pan_stereo(mono, 0.0), gain_db + 3.0)

    def h3_segment(self, event: dict) -> dict:
        if "h3" not in self.stems:
            self.stems["h3"] = np.zeros((self.length, 2), dtype=np.float32)
        source = Path(event["source"])
        gain_db = float(event.get("gain_db", -24.0))
        if gain_db > -18.0:
            raise ValueError("H3 engine segments must remain at or below -18 dB")
        duration = float(event["duration"])
        audio = decode_audio(source, float(event.get("source_in", 0.0)), duration, channels=2)
        target_n = round(duration * RATE)
        if len(audio) < target_n:
            audio = np.pad(audio, ((0, target_n - len(audio)), (0, 0)))
        audio = audio[:target_n]
        mono = audio.mean(axis=1)
        lowpass_hz = float(event.get("lowpass_hz", 0.0))
        if lowpass_hz > 0:
            mono = lowpass(mono, lowpass_hz)
        mono *= envelope(target_n, 0.06, 0.12)
        self.add("h3", float(event["timeline_start"]), pan_stereo(mono, float(event.get("pan", 0.0))), gain_db)
        self.stats["h3_segment_count"] += 1
        return {
            "sha256": sha256(source),
            "source_in": float(event.get("source_in", 0.0)),
            "timeline_start": float(event["timeline_start"]),
            "duration": duration,
            "gain_db": gain_db,
            "pan": float(event.get("pan", 0.0)),
            "lowpass_hz": lowpass_hz,
            "review_required": "engine-only, no dialogue or music",
        }

    def apply_duck_windows(self, windows: list[dict]) -> None:
        for window in windows:
            first = max(0, round(float(window["start"]) * RATE))
            last = min(self.length, round(float(window["end"]) * RATE))
            if last <= first:
                continue
            gain = db(float(window["gain_db"]))
            attack_n = min(last - first, max(1, round(float(window["fade_in"]) * RATE)))
            release_n = min(last - first, max(1, round(float(window["fade_out"]) * RATE)))
            shape = np.full(last - first, gain, dtype=np.float32)
            shape[:attack_n] = 1.0 + (gain - 1.0) * smoothstep(np.linspace(0, 1, attack_n))
            shape[-release_n:] = gain + (1.0 - gain) * smoothstep(np.linspace(0, 1, release_n))
            for stem in window["stems"]:
                self.stems[stem][first:last] *= shape[:, None]

    def apply_cabin_windows(self, windows: list[dict]) -> None:
        for window in windows:
            first = max(0, round(float(window["start"]) * RATE))
            last = min(self.length, round(float(window["end"]) * RATE))
            if last <= first:
                continue
            fade_n = min((last - first) // 2, max(1, round(float(window["fade_seconds"]) * RATE)))
            blend = np.ones(last - first, dtype=np.float64)
            blend[:fade_n] = smoothstep(np.linspace(0.0, 1.0, fade_n))
            blend[-fade_n:] = smoothstep(np.linspace(1.0, 0.0, fade_n))
            cutoff = float(window["lowpass_hz"])
            for stem in window["stems"]:
                if stem not in self.stems:
                    continue
                original = self.stems[stem][first:last].astype(np.float64)
                filtered = np.column_stack((lowpass(original[:, 0], cutoff), lowpass(original[:, 1], cutoff)))
                self.stems[stem][first:last] = (original * (1.0 - blend[:, None]) + filtered * blend[:, None]).astype(np.float32)

    def render_event(self, event: dict) -> None:
        handler = getattr(self, event["kind"], None)
        if handler is None:
            raise ValueError(f"unsupported event kind: {event['kind']}")
        handler(event)


def load_samples() -> tuple[dict[str, np.ndarray], dict[str, dict]]:
    decoded = {}
    receipt = {}
    for name, path in SAMPLE_PATHS.items():
        if not path.is_file():
            raise FileNotFoundError(path)
        actual = sha256(path)
        if actual != SAMPLE_HASHES[name]:
            raise RuntimeError(f"sample hash mismatch: {name}")
        decoded[name] = decode_audio(path)
        receipt[name] = {"path": str(path.relative_to(ROOT)), "sha256": actual, "license": "CC0-1.0"}
    return decoded, receipt


def measure_loudnorm(path: Path, target_i: float, target_tp: float, target_lra: float) -> dict:
    result = run([
        *FFMPEG, "-loglevel", "info", "-i", str(path), "-af",
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json", "-f", "null", "-",
    ], capture=True)
    match = re.search(r'\{\s*"input_i".*?\}', result.stderr, re.DOTALL)
    if not match:
        raise RuntimeError("loudnorm measurement missing")
    return json.loads(match.group())


def normalize(premaster: Path, destination: Path, target_i: float, target_tp: float, target_lra: float) -> dict:
    values = measure_loudnorm(premaster, target_i, target_tp, target_lra)
    filter_value = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:"
        f"measured_I={values['input_i']}:measured_TP={values['input_tp']}:"
        f"measured_LRA={values['input_lra']}:measured_thresh={values['input_thresh']}:"
        f"offset={values['target_offset']}:linear=true:print_format=summary"
    )
    run([*FFMPEG, "-y", "-i", str(premaster), "-af", filter_value, "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s24le", str(destination)])
    measured = measure_loudnorm(destination, target_i, target_tp, target_lra)
    correction = target_i - float(measured["input_i"])
    if correction < -0.05 or (correction > 0.05 and float(measured["input_tp"]) + correction <= target_tp):
        temporary = destination.with_name(f"{destination.stem}-gainfix{destination.suffix}")
        run([*FFMPEG, "-y", "-i", str(destination), "-af", f"volume={correction:.4f}dB", "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s24le", str(temporary)])
        os.replace(temporary, destination)
        measured = measure_loudnorm(destination, target_i, target_tp, target_lra)
    return {
        "input_lufs": float(values["input_i"]),
        "input_true_peak_dbtp": float(values["input_tp"]),
        "input_lra_lu": float(values["input_lra"]),
        "post_gain_correction_db": round(correction, 4),
        "output_lufs": float(measured["input_i"]),
        "output_true_peak_dbtp": float(measured["input_tp"]),
        "output_lra_lu": float(measured["input_lra"]),
    }


def validate_timeline(timeline: dict) -> None:
    if timeline["schema"] != "crosshaul-sound-timeline-v1":
        raise ValueError("unsupported timeline schema")
    if float(timeline["duration_seconds"]) != 64.0 or int(timeline["sample_rate"]) != RATE:
        raise ValueError("Crosshaul must be exactly 64 seconds at 48 kHz")
    if int(timeline["frame_rate"]) != 24 or int(timeline["total_frames"]) != 1536:
        raise ValueError("Crosshaul must be 1536 frames at 24 fps")
    ids = set()
    for event in timeline["events"]:
        if event["id"] in ids:
            raise ValueError(f"duplicate event id: {event['id']}")
        ids.add(event["id"])
        start = float(event["start"])
        end = float(event.get("end", start + 0.001))
        if start < 0 or end <= start or end > 64.001:
            raise ValueError(f"invalid event range: {event['id']}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeline", type=Path, default=DEFAULT_TIMELINE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--runtime-dir", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--h3-engine-manifest", type=Path, help="reviewed engine-only segment manifest")
    args = parser.parse_args()

    started = time.monotonic()
    timeline = json.loads(args.timeline.read_text(encoding="utf-8"))
    validate_timeline(timeline)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    args.runtime_dir.mkdir(parents=True, exist_ok=True)
    samples, sample_receipt = load_samples()
    renderer = Renderer(float(timeline["duration_seconds"]), int(timeline["seed"]), samples)
    for event in timeline["events"]:
        renderer.render_event(event)
    renderer.render_score(timeline["score"], gain_db=-12.0)

    h3_receipt = None
    if args.h3_engine_manifest:
        manifest = json.loads(args.h3_engine_manifest.read_text(encoding="utf-8"))
        if manifest.get("schema") != "crosshaul-h3-engine-manifest-v1":
            raise ValueError("unsupported H3 engine manifest")
        h3_receipt = {
            "manifest_sha256": sha256(args.h3_engine_manifest),
            "segments": [renderer.h3_segment(segment) for segment in manifest["segments"]],
        }
    renderer.apply_cabin_windows(timeline["mix"].get("cabin_windows", []))
    renderer.apply_duck_windows(timeline["mix"]["duck_windows"])

    stem_paths = {}
    for name, audio in renderer.stems.items():
        if name == "h3" and not np.any(audio):
            continue
        raw = args.runtime_dir / f"stem-{name}.wav"
        write_pcm32(raw, audio)
        target = args.output_dir / f"stem-{name}.flac"
        run([*FFMPEG, "-y", "-i", str(raw), "-ar", str(RATE), "-ac", "2", "-c:a", "flac", "-compression_level", "8", str(target)])
        stem_paths[name] = target

    premix = np.zeros((renderer.length, 2), dtype=np.float32)
    for audio in renderer.stems.values():
        premix += audio
    peak = float(np.max(np.abs(premix)))
    if peak > 0.96:
        premix *= 0.96 / peak
    premaster = args.runtime_dir / "premaster.wav"
    write_pcm32(premaster, premix)
    mix_wav = args.output_dir / "mix.wav"
    targets = timeline["mix"]
    normalization = normalize(premaster, mix_wav, float(targets["target_lufs"]), float(targets["target_true_peak_dbtp"]), float(targets["target_lra_lu"]))
    mix_m4a = args.output_dir / "mix.m4a"
    run([*FFMPEG, "-y", "-i", str(mix_wav), "-ar", str(RATE), "-ac", "2", "-c:a", "aac", "-b:a", "320k", str(mix_m4a)])

    outputs = {}
    for path in [*stem_paths.values(), mix_wav, mix_m4a]:
        outputs[path.name] = {"bytes": path.stat().st_size, "sha256": sha256(path)}
    receipt = {
        "schema": "crosshaul-sound-build-v1",
        "title": timeline["title"],
        "dialogue_free": True,
        "old_audio_reused": False,
        "duration_seconds": 64.0,
        "sample_rate": RATE,
        "channels": 2,
        "frame_rate": 24,
        "total_frames": 1536,
        "timeline_sha256": sha256(args.timeline),
        "events": [{"id": event["id"], "kind": event["kind"], "start": event["start"], "end": event.get("end")} for event in timeline["events"]],
        "score": {"motif_intervals": timeline["score"]["motif_intervals"], "sections": timeline["score"]["sections"]},
        "render_stats": renderer.stats,
        "cc0_samples_used": sample_receipt,
        "h3_engine": h3_receipt,
        "normalization": normalization,
        "cabin_windows": timeline["mix"].get("cabin_windows", []),
        "outputs": outputs,
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (HERE / "build.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
