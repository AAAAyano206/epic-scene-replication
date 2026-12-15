#!/usr/bin/env python3
"""Build the final 48 kHz stereo sound mix for the Quayside chase.

The supplied WAV fixes both duration and the H3 production sound.  This script
adds deterministic original ambience and score, plus two hash-pinned CC0
recordings for engine detail and collision transients.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import time
import wave
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt


RATE = 48_000
SEED = 26121491
ROOT = Path(__file__).resolve().parents[2]
CC0_DIR = ROOT / ".runtime/impact/sound"
CC0 = {
    "rev": {
        "path": CC0_DIR / "rev.mp3",
        "creator": "Beetlemuse",
        "title": "Car Go Fast!",
        "page": "https://freesound.org/people/Beetlemuse/sounds/678961/",
        "license": "CC0 1.0",
        "sha256": "057e4a3990606ea5bda7302f2ae5f0f05c15b4276c2fe0910c26b3f26df744ea",
    },
    "crash": {
        "path": CC0_DIR / "crash.mp3",
        "creator": "squareal",
        "title": "Car Crash",
        "page": "https://freesound.org/people/squareal/sounds/237375/",
        "license": "CC0 1.0",
        "sha256": "6587ffc83281ecea17bf41a37e461c93d73424b478759e78dad35d71310823da",
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_source(path: Path) -> np.ndarray:
    rate, data = wavfile.read(path)
    if rate != RATE or data.ndim != 2 or data.shape[1] != 2:
        raise ValueError("--source must be a 48 kHz stereo WAV")
    if np.issubdtype(data.dtype, np.integer):
        info = np.iinfo(data.dtype)
        scale = float(max(abs(info.min), info.max))
        result = data.astype(np.float64) / scale
    elif np.issubdtype(data.dtype, np.floating):
        result = data.astype(np.float64)
    else:
        raise ValueError(f"Unsupported WAV sample type: {data.dtype}")
    if not np.all(np.isfinite(result)):
        raise ValueError("--source contains non-finite samples")
    return np.clip(result, -1, 1)


def decode_cc0(path: Path) -> np.ndarray:
    command = [
        "ffmpeg", "-v", "error", "-i", str(path), "-ar", str(RATE),
        "-ac", "2", "-f", "f32le", "-",
    ]
    data = subprocess.check_output(command)
    return np.frombuffer(data, dtype="<f4").reshape(-1, 2).astype(np.float64)


def write_pcm24(path: Path, data: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    values = np.rint(np.clip(data, -1, 1) * 8_388_607).astype(np.int32)
    unsigned = values.astype(np.uint32)
    packed = np.empty((*values.shape, 3), dtype=np.uint8)
    packed[..., 0] = unsigned & 0xFF
    packed[..., 1] = (unsigned >> 8) & 0xFF
    packed[..., 2] = (unsigned >> 16) & 0xFF
    with wave.open(str(path), "wb") as output:
        output.setnchannels(2)
        output.setsampwidth(3)
        output.setframerate(RATE)
        output.writeframes(packed.tobytes())


def envelope(length: int, attack: float, release: float) -> np.ndarray:
    result = np.ones(length)
    a = min(length, max(1, round(attack * RATE)))
    r = min(length, max(1, round(release * RATE)))
    result[:a] *= np.sin(np.linspace(0, math.pi / 2, a)) ** 2
    result[-r:] *= np.sin(np.linspace(math.pi / 2, 0, r)) ** 2
    return result


class Mixer:
    def __init__(self, duration: float) -> None:
        self.duration = duration
        self.frames = round(duration * RATE)
        self.time = np.arange(self.frames, dtype=np.float64) / RATE
        self.rng = np.random.default_rng(SEED)
        self.ambience = np.zeros((self.frames, 2), dtype=np.float64)
        self.score = np.zeros_like(self.ambience)
        self.foley = np.zeros_like(self.ambience)

    def filtered_noise(self, length: int, low: float, high: float) -> np.ndarray:
        raw = self.rng.normal(size=length)
        if low > 0:
            raw = sosfilt(butter(3, low, btype="highpass", fs=RATE, output="sos"), raw)
        if high < RATE / 2:
            raw = sosfilt(butter(3, high, btype="lowpass", fs=RATE, output="sos"), raw)
        rms = max(float(np.sqrt(np.mean(raw * raw))), 1e-9)
        return raw / rms

    @staticmethod
    def pan(signal: np.ndarray, position: np.ndarray | float) -> np.ndarray:
        pos = np.asarray(position)
        angle = (np.clip(pos, -1, 1) + 1) * math.pi / 4
        return np.column_stack((signal * np.cos(angle), signal * np.sin(angle)))

    def add(self, bus: np.ndarray, signal: np.ndarray, at: float, gain: float) -> None:
        start = round(at * RATE)
        source_start = max(0, -start)
        destination_start = max(0, start)
        length = min(len(signal) - source_start, self.frames - destination_start)
        if length > 0:
            bus[destination_start : destination_start + length] += (
                signal[source_start : source_start + length] * gain
            )

    def add_clip(
        self,
        bus: np.ndarray,
        clip: np.ndarray,
        at: float,
        offset: float,
        speed: float,
        seconds: float,
        gain: float,
        pan_start: float,
        pan_end: float,
    ) -> None:
        count = max(1, round(seconds * RATE))
        source = (offset * RATE) + np.arange(count) * speed
        good = source < len(clip) - 1
        source = source[good]
        index = source.astype(np.int64)
        fraction = (source - index)[:, None]
        audio = clip[index] * (1 - fraction) + clip[index + 1] * fraction
        mono = np.mean(audio, axis=1)
        positions = np.linspace(pan_start, pan_end, len(mono))
        shaped = self.pan(mono, positions)
        shaped *= envelope(len(shaped), 0.10, 0.19)[:, None]
        self.add(bus, shaped, at, gain)

    def build_ambience(self) -> None:
        n = self.frames
        # Independent channels avoid a flat, centered noise bed.  Slow envelopes
        # represent open water, gusts between buildings and fine tyre spray.
        gust = 0.70 + 0.18 * np.sin(2 * math.pi * 0.071 * self.time + 0.8)
        gust += 0.12 * np.sin(2 * math.pi * 0.137 * self.time)
        left = self.filtered_noise(n, 70, 8_700) * gust
        right = self.filtered_noise(n, 85, 9_400) * np.roll(gust, 7300)
        self.ambience[:, 0] += left * 0.019
        self.ambience[:, 1] += right * 0.018
        river = self.filtered_noise(n, 22, 920)
        self.ambience += self.pan(river, -0.45) * 0.008

        # Sparse wet-road passes keep the environment alive without a loop.
        for index, when in enumerate(np.arange(1.25, self.duration, 3.4)):
            length = min(round(1.65 * RATE), self.frames)
            x = np.linspace(-1, 1, length)
            spray = self.filtered_noise(length, 210, 6_900)
            spray *= np.exp(-3.8 * x * x)
            direction = -1 if index % 2 else 1
            self.add(
                self.ambience,
                self.pan(spray, np.linspace(-0.75 * direction, 0.75 * direction, length)),
                float(when) - 0.8,
                0.021,
            )

    def build_score(self, impact: float, escape: float) -> None:
        # A restrained 92 BPM low-string pulse.  Broadband bow texture and
        # detuned harmonics prevent exposed oscillator or alarm-like tones.
        beat = 60 / 92
        roots = (36.71, 32.70, 27.50, 30.87)
        for index, when in enumerate(np.arange(0, self.duration, beat)):
            length = min(round(0.52 * RATE), self.frames)
            t = np.arange(length) / RATE
            root = roots[(index // 4) % len(roots)]
            phase = 2 * math.pi * np.cumsum(
                root * (1.012 - 0.012 * np.minimum(t / 0.42, 1))
            ) / RATE
            tone = np.sin(phase) + 0.25 * np.sin(2.01 * phase + 0.5)
            tone += 0.12 * np.sin(3.04 * phase + 1.1)
            tone += 0.14 * self.filtered_noise(length, 28, 280)
            tone *= envelope(length, 0.016, 0.34)
            level = 0.021 if index % 4 else 0.029
            if when > impact - 0.4:
                level *= 0.55
            self.add(self.score, self.pan(tone, -0.12 if index % 2 else 0.12), float(when), level)

        # Textured sustained tension rises into the first collision, then returns
        # quietly for the escape.  The frequency cluster is deliberately moving.
        for start, end, gain in ((0.0, impact, 0.0085), (impact + 1.0, escape, 0.0055)):
            if end <= start:
                continue
            length = round((end - start) * RATE)
            t = np.arange(length) / RATE
            root = 55 + 1.1 * np.sin(2 * math.pi * 0.08 * t)
            layer = np.zeros(length)
            for ratio, detune in ((1, -0.006), (1.2, 0.004), (1.5, -0.003), (2, 0.007)):
                phase = 2 * math.pi * np.cumsum(root * ratio * (1 + detune)) / RATE
                layer += np.sin(phase + ratio) * (0.28 / ratio)
            layer += 0.34 * self.filtered_noise(length, 80, 3_400)
            layer *= envelope(length, 0.8, 0.7)
            rise = np.linspace(0.55, 1, length)
            self.add(self.score, self.pan(layer * rise, 0.08), start, gain)

    def synth_foley(self, impact: float, second: float, escape: float) -> None:
        # Brake scrub immediately before contact.
        brake_length = round(1.1 * RATE)
        brake = self.filtered_noise(brake_length, 420, 8_300)
        t = np.arange(brake_length) / RATE
        brake *= envelope(brake_length, 0.025, 0.22) * (0.65 + 0.35 * np.sin(51 * t) ** 2)
        self.add(
            self.foley,
            self.pan(brake, np.linspace(0.3, -0.15, brake_length)),
            impact - 0.72,
            0.045,
        )

        # Two impacts with several asynchronous body resonances and glass shards.
        for number, (when, pan, level) in enumerate(((impact, 0.17, 1.0), (second, -0.22, 0.74))):
            length = round(1.25 * RATE)
            t = np.arange(length) / RATE
            body = self.filtered_noise(length, 42, 7_900) * np.exp(-t * 7.5)
            phase = 2 * math.pi * np.cumsum(43 - 11 * np.minimum(t / 0.5, 1)) / RATE
            body += 1.25 * np.sin(phase) * np.exp(-t * 9.8)
            for delay, frequency in ((0.045, 283), (0.118, 451), (0.205, 197)):
                mask = t >= delay
                body[mask] += (
                    0.21
                    * np.sin(2 * math.pi * frequency * (t[mask] - delay))
                    * np.exp(-(t[mask] - delay) * 10)
                )
            self.add(self.foley, self.pan(body, pan), when, 0.11 * level)

            for shard in range(24 if number == 0 else 16):
                shard_length = round(self.rng.uniform(0.035, 0.14) * RATE)
                shard_t = np.arange(shard_length) / RATE
                frequency = self.rng.uniform(1_700, 9_200)
                glass = np.sin(2 * math.pi * frequency * shard_t + self.rng.uniform(0, 6.28))
                glass += 0.42 * self.filtered_noise(shard_length, 1_200, 14_000)
                glass *= np.exp(-shard_t * self.rng.uniform(24, 52))
                shard_pan = np.clip(pan + self.rng.uniform(-0.56, 0.56), -1, 1)
                self.add(
                    self.foley,
                    self.pan(glass, shard_pan),
                    when + self.rng.uniform(0.03, 0.63),
                    0.012 * level,
                )

        # A moving metal scrape connects the second collision to the escape.
        scrape_seconds = max(0.6, min(2.8, escape - second + 0.25))
        length = round(scrape_seconds * RATE)
        t = np.arange(length) / RATE
        grit = self.filtered_noise(length, 160, 11_500)
        grind = self.filtered_noise(length, 45, 1_700)
        modulation = 0.44 + 0.56 * np.sin(2 * math.pi * (7.5 + 1.6 * t) * t) ** 2
        scrape = (0.58 * grit + 0.48 * grind) * modulation
        scrape *= envelope(length, 0.025, 0.48)
        self.add(
            self.foley,
            self.pan(scrape, np.linspace(-0.2, 0.53, length)),
            second + 0.03,
            0.055,
        )

    def master(
        self,
        source: np.ndarray,
        include_source: bool,
        cc0: dict[str, np.ndarray],
        impact: float,
        second: float,
        escape: float,
    ) -> tuple[np.ndarray, dict]:
        self.build_ambience()
        self.build_score(impact, escape)
        self.synth_foley(impact, second, escape)

        # Real recordings supply short, non-looping details.  Different source
        # offsets and playback rates avoid obvious repetition.
        for args in (
            ("rev", 0.0, 0.3, 0.94, min(4.8, self.duration), 0.15, -0.42, 0.18),
            ("rev", max(0.0, impact - 3.6), 2.7, 1.055, 3.2, 0.17, 0.32, -0.10),
            ("rev", max(0.0, escape - 1.4), 0.8, 0.89, 1.8, 0.13, -0.15, 0.62),
            ("crash", impact - 0.44 / 0.92, 0.0, 0.92, 2.4, 0.46, 0.12, -0.17),
            ("crash", second - 0.44 / 0.72, 0.0, 0.72, 2.1, 0.31, -0.22, 0.29),
        ):
            self.add_clip(self.foley, cc0[args[0]], *args[1:])

        # H3 sound is the production base.  Normalize conservatively, retain its
        # dynamics and duck it only around the two hard collision transients.
        source_bus = np.zeros_like(self.ambience)
        source_gain = 0.0
        if include_source:
            source_rms = float(np.sqrt(np.mean(source * source)))
            source_gain = min(1.0, (10 ** (-20 / 20)) / max(source_rms, 1e-8))
            duck = np.ones(self.frames)
            for when, depth in ((impact, 0.58), (second, 0.68)):
                distance = np.abs(self.time - when)
                duck *= 1 - (1 - depth) * np.exp(-((distance / 0.24) ** 2))
            source_bus = source * source_gain * duck[:, None]

        # Music steps back during impacts.  Foley keeps its transient headroom.
        score_gain = np.ones(self.frames)
        for when in (impact, second):
            score_gain *= 1 - 0.72 * np.exp(-((self.time - when) / 0.46) ** 2)
        mix = source_bus + self.ambience + self.score * score_gain[:, None] + self.foley
        fade = np.interp(
            self.time,
            (0, min(0.18, self.duration / 3), max(0, self.duration - 0.65), self.duration),
            (0, 1, 1, 0),
        )
        mix *= fade[:, None]

        pre_peak = float(np.max(np.abs(mix)))
        # Soft-knee saturation followed by a -1 dBFS ceiling.  This is a peak
        # limiter, not loudness normalization, so the post-impact tail survives.
        mix = np.tanh(mix * 1.28) / math.tanh(1.28)
        mix -= np.mean(mix, axis=0)
        peak = float(np.max(np.abs(mix)))
        rms_before_gain = float(np.sqrt(np.mean(mix * mix)))
        # Aim around -18.5 dBFS RMS and only attenuate further for the ceiling.
        # Avoiding peak normalization preserves the intended quiet aftermath.
        program_gain = min(
            (10 ** (-18.5 / 20)) / max(rms_before_gain, 1e-9),
            (10 ** (-1 / 20)) / max(peak, 1e-9),
        )
        mix *= program_gain
        rms = float(np.sqrt(np.mean(mix * mix)))
        return mix, {
            "source_enabled": include_source,
            "source_gain": source_gain,
            "pre_limiter_peak": pre_peak,
            "peak": float(np.max(np.abs(mix))),
            "peak_dbfs": 20
            * math.log10(max(float(np.max(np.abs(mix))), 1e-12)),
            "program_gain": program_gain,
            "rms": rms,
            "rms_dbfs": 20 * math.log10(max(rms, 1e-12)),
            "clipped_samples": int(np.count_nonzero(np.abs(mix) > 1)),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--impact", required=True, type=float)
    parser.add_argument("--second", required=True, type=float)
    parser.add_argument("--escape", required=True, type=float)
    parser.add_argument("--bus", type=float)
    parser.add_argument("--gear", type=float)
    parser.add_argument("--no-source", action="store_true")
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    started = time.monotonic()

    source = read_source(args.source)
    duration = len(source) / RATE
    if not 0 < args.impact < args.second < args.escape < duration:
        parser.error("event times must satisfy 0 < impact < second < escape < WAV duration")

    clips: dict[str, np.ndarray] = {}
    catalog = {}
    for key, item in CC0.items():
        path = Path(item["path"])
        if not path.is_file() or sha256(path) != item["sha256"]:
            raise RuntimeError(f"Missing or changed CC0 input: {path}")
        clips[key] = decode_cc0(path)
        catalog[key] = {name: value for name, value in item.items() if name != "path"}

    mixer = Mixer(duration)
    if args.bus is not None:
        if not args.second < args.bus < args.escape:
            parser.error("bus must fall between second and escape")
        mixer.add_clip(mixer.foley, clips["crash"], args.bus - 0.44 / 1.15,
                       0.0, 1.15, 1.18, 0.34, 0.36, 0.04)
        t = np.arange(RATE) / RATE
        slam = (np.sin(2 * math.pi * (57 * t - 16 * t**2))
                + 0.65 * mixer.filtered_noise(len(t), 54, 950)) * np.exp(-7*t)
        mixer.add(mixer.foley, mixer.pan(slam, 0.2), args.bus, 0.14)
    if args.gear is not None:
        if not 0 < args.gear < args.impact:
            parser.error("gear must precede impact")
        for delay, level, tone in ((0, 0.16, 155), (0.073, 0.11, 305)):
            t = np.arange(7200) / RATE
            click = (np.cos(2 * math.pi * tone * t)
                     + 0.75 * mixer.filtered_noise(len(t), 270, 3400)) * np.exp(-60*t)
            mixer.add(mixer.foley, mixer.pan(click, -0.17), args.gear+delay, level)
    result, levels = mixer.master(
        source, not args.no_source, clips, args.impact, args.second, args.escape
    )
    output = args.output.resolve()
    write_pcm24(output, result)
    receipt_path = (args.receipt or output.with_suffix(".json")).resolve()
    receipt = {
        "source": str(args.source.resolve()),
        "source_sha256": sha256(args.source),
        "output": str(output),
        "output_sha256": sha256(output),
        "duration_seconds": duration,
        "sample_rate": RATE,
        "channels": 2,
        "sample_format": "signed 24-bit little-endian PCM",
        "frames": len(result),
        "seed": SEED,
        "events": {
            "gear_seconds": args.gear,
            "bus_seconds": args.bus,
            "impact_seconds": args.impact,
            "second_impact_seconds": args.second,
            "escape_seconds": args.escape,
        },
        "levels": levels,
        "cc0_sources": catalog,
        "render_seconds": round(time.monotonic() - started, 4),
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
