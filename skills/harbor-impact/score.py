#!/usr/bin/env python3
"""Render deterministic original chase music and foley from an event timeline.

Every sound is synthesized in this file.  No recordings, samples, soundfonts,
or model outputs are read.  The renderer writes 48 kHz stereo PCM plus a JSON
receipt so the final edit can be reproduced after event times change.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
import wave
from collections import Counter
from pathlib import Path

import numpy as np

RATE = 48_000
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "research/2026-12-14-harbor-impact/outputs/score.wav"
DEFAULT_LOG = ROOT / "research/2026-12-14-harbor-impact/logs/score.json"
KINDS = {"engine", "brake", "pass", "hit", "roll", "scrape", "glass", "end"}


def envelope(length: int, attack: float, release: float) -> np.ndarray:
    result = np.ones(length, dtype=np.float64)
    a = min(length, max(1, round(attack * RATE)))
    r = min(length, max(1, round(release * RATE)))
    result[:a] = np.sin(np.linspace(0, math.pi / 2, a)) ** 2
    result[-r:] *= np.sin(np.linspace(math.pi / 2, 0, r)) ** 2
    return result


class Score:
    def __init__(self, duration: float, seed: int) -> None:
        self.duration = duration
        self.count = round(duration * RATE)
        self.t = np.arange(self.count, dtype=np.float64) / RATE
        self.rng = np.random.default_rng(seed)
        self.mix = np.zeros((self.count, 2), dtype=np.float64)

    def noise(
        self, length: int, low: float, high: float, slope: float = 0
    ) -> np.ndarray:
        """Return deterministic, normalized FFT-filtered noise."""
        raw = self.rng.normal(size=length)
        bins = np.fft.rfft(raw)
        frequencies = np.fft.rfftfreq(length, 1 / RATE)
        safe = np.maximum(frequencies, 1.0)
        highpass = 1 - np.exp(-((frequencies / max(low, 1.0)) ** 4))
        lowpass = 1 / np.sqrt(1 + (frequencies / max(high, 2.0)) ** 10)
        bins *= highpass * lowpass * (safe / 1000) ** slope
        bins[0] = 0
        signal = np.fft.irfft(bins, n=length)
        return signal / max(float(np.sqrt(np.mean(signal * signal))), 1e-9)

    def add(self, signal: np.ndarray, start: float, gain: float, pan: float) -> None:
        first = max(0, round(start * RATE))
        source_first = max(0, -round(start * RATE))
        available = min(len(signal) - source_first, self.count - first)
        if available <= 0:
            return
        angle = (np.clip(pan, -1, 1) + 1) * math.pi / 4
        part = signal[source_first : source_first + available] * gain
        self.mix[first : first + available, 0] += part * math.cos(angle)
        self.mix[first : first + available, 1] += part * math.sin(angle)

    def tone(
        self, duration: float, frequency: np.ndarray | float, harmonics: tuple
    ) -> np.ndarray:
        n = max(1, round(duration * RATE))
        freq = np.asarray(frequency, dtype=np.float64)
        if freq.ndim == 0:
            freq = np.full(n, float(freq))
        elif len(freq) != n:
            freq = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(freq)), freq)
        phase = 2 * math.pi * np.cumsum(freq) / RATE
        signal = np.zeros(n)
        for multiple, level, offset in harmonics:
            signal += level * np.sin(phase * multiple + offset)
        return signal

    def beds(self) -> None:
        """Continuous engines, wet-road spray, city air, and an original score."""
        n = self.count
        # Three vehicles with different cylinder colour and gentle gear changes.
        for index, (base, pan, level) in enumerate(
            ((64, -0.47, 0.057), (83, 0.18, 0.050), (48, 0.58, 0.035))
        ):
            rpm = base + (25 + 4 * index) * np.clip(
                self.t / max(self.duration, 1), 0, 1
            )
            for gear in (2.35, 4.8, 7.25, 10.4):
                rpm -= (12 - index) * np.exp(-0.5 * ((self.t - gear) / 0.12) ** 2)
            texture = self.noise(n, 17, 240, -0.28)
            phase = 2 * math.pi * np.cumsum(rpm * (1 + 0.004 * texture)) / RATE
            motor = (
                np.sin(phase)
                + 0.37 * np.sin(2 * phase + 0.3)
                + 0.16 * np.sin(3 * phase + 0.7)
            )
            motor += 0.12 * texture
            self.add(motor * envelope(n, 0.25, 0.7), 0, level, pan)

        # Wet tyres and diffuse exterior air are deliberately decorrelated.
        road_shape = 0.76 + 0.08 * np.sin(2 * math.pi * 0.31 * self.t)
        self.add(self.noise(n, 170, 5_900, 0.05) * road_shape, 0, 0.030, -0.38)
        self.add(self.noise(n, 190, 5_400, 0.03) * road_shape, 0, 0.029, 0.39)
        self.add(self.noise(n, 28, 2_200, -0.38), 0, 0.011, -0.18)

        # Original score at 96 BPM. Low percussion, pulse bass, and a bowed
        # minor-chord bed avoid an exposed pure-tone or mechanical-beep quality.
        beat = 60 / 96
        total_beats = math.ceil(self.duration / beat)
        roots = (36.71, 32.70, 27.50, 30.87)  # D2, C2, A1, B1
        for b in range(total_beats):
            when = b * beat
            root = roots[(b // 4) % len(roots)]
            bass_len = round(0.48 * RATE)
            freq = np.geomspace(root * 1.025, root, bass_len)
            bass = self.tone(0.48, freq, ((1, 1, 0), (2, 0.28, 0.2), (3, 0.12, 0.8)))
            bass *= envelope(bass_len, 0.018, 0.27)
            self.add(bass, when, 0.039 if b % 4 else 0.052, -0.08)
            if b % 2 == 0:
                kick_len = round(0.34 * RATE)
                kick_freq = np.geomspace(92, 38, kick_len)
                kick = self.tone(0.34, kick_freq, ((1, 1, 0), (2, 0.16, 0.2)))
                kick += 0.12 * self.noise(kick_len, 35, 700, -0.2)
                kick *= np.exp(-np.linspace(0, 8, kick_len))
                self.add(kick, when, 0.10, 0)
            if b % 2 == 1:
                tick_len = round(0.21 * RATE)
                tick = self.noise(tick_len, 700, 7_000, 0.14)
                tick *= np.exp(-np.linspace(0, 13, tick_len))
                self.add(tick, when, 0.013, 0.24 if b % 4 == 1 else -0.24)

        chord_seconds = 4 * beat
        for chord_index, when in enumerate(np.arange(0, self.duration, chord_seconds)):
            root = roots[chord_index % len(roots)] * 2
            length = min(chord_seconds + 0.2, self.duration - when)
            if length <= 0:
                continue
            m = round(length * RATE)
            tt = np.arange(m) / RATE
            bow = self.noise(m, 90, 5_800, -0.16)
            strings = np.zeros(m)
            for ratio, detune in ((1, -0.004), (1.2, 0.003), (1.5, -0.002), (2, 0.002)):
                frequency = (
                    root * ratio * (1 + detune + 0.002 * np.sin(2 * math.pi * 4.7 * tt))
                )
                strings += self.tone(
                    length, frequency, ((1, 0.54, 0), (2, 0.18, 0.4), (3, 0.08, 1.1))
                )
            strings = (strings + 0.16 * bow) * envelope(m, 0.28, 0.42)
            self.add(strings, float(when), 0.016, -0.22 if chord_index % 2 else 0.22)

    def event(self, kind: str, when: float, pan: float, gain: float) -> None:
        if kind == "engine":
            n = round(1.6 * RATE)
            freq = np.geomspace(74, 126, n)
            motor = self.tone(1.6, freq, ((1, 1, 0), (2, 0.35, 0.2), (3, 0.16, 0.7)))
            motor += 0.14 * self.noise(n, 25, 350, -0.25)
            self.add(motor * envelope(n, 0.14, 0.35), when - 0.25, 0.055 * gain, pan)
        elif kind == "brake":
            n = round(1.15 * RATE)
            scrub = self.noise(n, 380, 7_100, 0.08)
            scrub *= envelope(n, 0.025, 0.31) * (
                0.74 + 0.26 * np.sin(np.linspace(0, 43, n)) ** 2
            )
            self.add(scrub, when, 0.072 * gain, pan)
        elif kind == "pass":
            n = round(1.65 * RATE)
            x = np.linspace(-1, 1, n)
            freq = 112 - 48 / (1 + np.exp(-7 * x))
            motor = self.tone(1.65, freq, ((1, 1, 0), (2, 0.33, 0.4), (4, 0.09, 0.6)))
            whoosh = self.noise(n, 120, 6_800, 0.08)
            shape = np.exp(-4.2 * x * x)
            self.add(
                (0.54 * motor + 0.62 * whoosh) * shape, when - 0.82, 0.105 * gain, pan
            )
        elif kind == "hit":
            n = round(1.15 * RATE)
            tt = np.arange(n) / RATE
            thud = self.tone(
                1.15, 48 - 12 * np.clip(tt / 0.4, 0, 1), ((1, 1, 0), (2, 0.25, 0.5))
            )
            metal = self.noise(n, 90, 9_500, 0.03)
            body = (0.8 * thud + 0.55 * metal) * np.exp(-tt * 7.5)
            for delay, frequency in ((0.045, 310), (0.11, 487), (0.19, 226)):
                mask = tt >= delay
                body[mask] += (
                    0.13
                    * np.sin(2 * math.pi * frequency * (tt[mask] - delay))
                    * np.exp(-(tt[mask] - delay) * 9)
                )
            self.add(body, when, 0.22 * gain, pan)
        elif kind == "roll":
            for index, (delay, level) in enumerate(
                ((0, 1), (0.29, 0.78), (0.64, 0.58), (1.02, 0.42))
            ):
                n = round(0.75 * RATE)
                tt = np.arange(n) / RATE
                body = self.noise(n, 55, 5_200, -0.08) * np.exp(-tt * 9)
                body += self.tone(0.75, 42 + 4 * index, ((1, 1, 0),)) * np.exp(-tt * 12)
                self.add(
                    body,
                    when + delay,
                    0.15 * gain * level,
                    np.clip(pan + 0.12 * index, -1, 1),
                )
        elif kind == "scrape":
            n = round(2.05 * RATE)
            tt = np.arange(n) / RATE
            grit = self.noise(n, 190, 10_500, 0.13)
            grind = self.noise(n, 55, 1_900, -0.18)
            modulation = 0.42 + 0.58 * np.sin(2 * math.pi * (8 + 2 * tt) * tt) ** 2
            self.add(
                (0.66 * grit + 0.38 * grind) * modulation * envelope(n, 0.035, 0.37),
                when,
                0.10 * gain,
                pan,
            )
        elif kind == "glass":
            for index in range(18):
                delay = float(self.rng.uniform(0, 0.54))
                length = float(self.rng.uniform(0.045, 0.18))
                n = round(length * RATE)
                tt = np.arange(n) / RATE
                freq = float(self.rng.uniform(1_300, 6_800))
                shard = np.sin(
                    2 * math.pi * freq * tt + self.rng.uniform(0, 2 * math.pi)
                )
                shard += 0.38 * self.noise(n, 1_000, 13_500, 0.16)
                shard *= np.exp(-tt * self.rng.uniform(22, 48))
                spread = np.clip(pan + self.rng.uniform(-0.38, 0.38), -1, 1)
                self.add(shard, when + delay, 0.025 * gain * (1 - index / 28), spread)
        elif kind == "end":
            # End is a marker. The master fade is applied after all events.
            return

    def master(self, end_time: float | None) -> tuple[np.ndarray, dict]:
        if end_time is not None:
            fade_start = max(0, end_time - 0.65)
            fade_end = min(self.duration, end_time + 0.55)
            if fade_end > fade_start:
                gain = np.ones(self.count)
                mask = self.t >= fade_start
                gain[mask] = np.interp(
                    self.t[mask], (fade_start, fade_end), (1, 0.04), right=0.04
                )
                self.mix *= gain[:, None]
        # A transparent soft limiter tames coincident collision peaks.
        pre_peak = float(np.max(np.abs(self.mix)))
        mix = np.tanh(self.mix * 1.65) / math.tanh(1.65)
        mix -= np.mean(mix, axis=0)
        scale = (10 ** (-1 / 20)) / max(float(np.max(np.abs(mix))), 1e-9)
        mix *= scale
        peak = float(np.max(np.abs(mix)))
        rms = float(np.sqrt(np.mean(mix * mix)))
        return mix, {
            "pre_limiter_peak": pre_peak,
            "peak": peak,
            "peak_dbfs": 20 * math.log10(max(peak, 1e-12)),
            "rms": rms,
            "rms_dbfs": 20 * math.log10(max(rms, 1e-12)),
            "clipped_samples": int(np.count_nonzero(np.abs(mix) > 1)),
        }


def validate(data: dict) -> tuple[float, int, list[dict]]:
    if not isinstance(data, dict):
        raise ValueError("timeline must be a JSON object")
    duration = float(data.get("duration", 0))
    if not 1 <= duration <= 120:
        raise ValueError("duration must be between 1 and 120 seconds")
    seed = int(data.get("seed", 261214))
    events = data.get("events", [])
    if not isinstance(events, list):
        raise ValueError("events must be an array")
    clean = []
    for index, item in enumerate(events):
        if not isinstance(item, dict):
            raise ValueError(f"events[{index}] must be an object")
        kind = str(item.get("kind", ""))
        if kind not in KINDS:
            raise ValueError(f"events[{index}].kind must be one of {sorted(KINDS)}")
        when = float(item.get("time", -1))
        pan = float(item.get("pan", 0))
        gain = float(item.get("gain", 1))
        if not 0 <= when <= duration:
            raise ValueError(f"events[{index}].time is outside the score")
        if not -1 <= pan <= 1:
            raise ValueError(f"events[{index}].pan must be between -1 and 1")
        if not 0 <= gain <= 4:
            raise ValueError(f"events[{index}].gain must be between 0 and 4")
        clean.append({"time": when, "kind": kind, "pan": pan, "gain": gain})
    clean.sort(key=lambda event: event["time"])
    return duration, seed, clean


def write_wave(path: Path, mix: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.round(np.clip(mix, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(pcm.tobytes())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline", type=Path)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    args = parser.parse_args()
    started = time.monotonic()
    source = json.loads(args.timeline.read_text())
    duration, seed, events = validate(source)
    score = Score(duration, seed)
    score.beds()
    for event in events:
        score.event(event["kind"], event["time"], event["pan"], event["gain"])
    end_times = [event["time"] for event in events if event["kind"] == "end"]
    mix, levels = score.master(end_times[-1] if end_times else None)
    output = args.output.resolve()
    write_wave(output, mix)
    receipt = {
        "input": str(args.timeline.resolve()),
        "output": str(output),
        "duration_seconds": duration,
        "sample_rate": RATE,
        "channels": 2,
        "sample_format": "signed 16-bit little-endian PCM",
        "frames": len(mix),
        "seed": seed,
        "events": events,
        "event_counts": dict(
            sorted(Counter(event["kind"] for event in events).items())
        ),
        "levels": levels,
        "wav_sha256": sha256(output),
        "wav_bytes": output.stat().st_size,
        "render_seconds": round(time.monotonic() - started, 4),
        "sources": "All music, engines, tyres, impacts, glass, debris, scrape and ambience are synthesized by score.py; no external recordings or generated audio are used.",
        "limitations": "Programmatic foley is timed and reproducible but has not been human-listened in the final picture mix and does not model measured vehicle acoustics or room impulse responses.",
    }
    log = args.log.resolve()
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
