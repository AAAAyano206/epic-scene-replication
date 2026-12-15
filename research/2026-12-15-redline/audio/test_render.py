#!/usr/bin/env python3
"""Contract tests for a rendered 潮汐线 audio delivery."""

from __future__ import annotations

import argparse
import json
import subprocess
import wave
from pathlib import Path

import numpy as np


STEMS = ("rhythm", "low", "harmony", "theme")


def decode_pcm24(data: bytes) -> np.ndarray:
    packed = np.frombuffer(data, dtype=np.uint8).reshape(-1, 3)
    values = (
        packed[:, 0].astype(np.int32)
        | (packed[:, 1].astype(np.int32) << 8)
        | (packed[:, 2].astype(np.int32) << 16)
    )
    negative = (values & 0x800000) != 0
    values[negative] -= 1 << 24
    return values


def wave_contract(path: Path, expected_frames: int) -> None:
    with wave.open(str(path), "rb") as stream:
        assert stream.getframerate() == 48_000, path
        assert stream.getnchannels() == 2, path
        assert stream.getsampwidth() == 3, path
        assert stream.getnframes() == expected_frames, path


def ffprobe_contract(path: Path, expected_duration: float) -> None:
    command = [
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=sample_rate,channels,bits_per_sample,duration",
        "-of", "json", str(path),
    ]
    stream = json.loads(subprocess.run(command, check=True, capture_output=True, text=True).stdout)[
        "streams"
    ][0]
    assert int(stream["sample_rate"]) == 48_000, path
    assert int(stream["channels"]) == 2, path
    assert int(stream["bits_per_sample"]) == 24, path
    assert abs(float(stream["duration"]) - expected_duration) < 1 / 48_000, path


def reconstruction_error(output_dir: Path, frames: int) -> int:
    score = wave.open(str(output_dir / "redline-score.wav"), "rb")
    stems = [wave.open(str(output_dir / f"redline-{name}.wav"), "rb") for name in STEMS]
    maximum_error = 0
    try:
        remaining = frames
        while remaining:
            count = min(16_384, remaining)
            expected = decode_pcm24(score.readframes(count)).astype(np.int64)
            reconstructed = sum(
                (decode_pcm24(stream.readframes(count)).astype(np.int64) for stream in stems),
                start=np.zeros(count * 2, dtype=np.int64),
            )
            maximum_error = max(maximum_error, int(np.max(np.abs(expected - reconstructed))))
            remaining -= count
    finally:
        score.close()
        for stream in stems:
            stream.close()
    return maximum_error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    output_dir = args.output_dir.resolve()
    frames = 300 * 48_000
    for name in ("score", "editorial-mix", *STEMS):
        wave_contract(output_dir / f"redline-{name}.wav", frames)
    ffprobe_contract(output_dir / "redline-preview.wav", 42.0)
    error = reconstruction_error(output_dir, frames)
    assert error <= 3, f"stem reconstruction differs by {error} PCM quantization steps"
    receipt = json.loads((output_dir / "audio-receipt.json").read_text(encoding="utf-8"))
    score = receipt["outputs"]["score"]
    assert score["duration_seconds"] == 300.0
    assert score["sample_rate"] == 48_000
    assert score["channels"] == 2
    assert score["bits_per_sample"] == 24
    assert score["true_peak_dbtp"] is not None and score["true_peak_dbtp"] <= -1.0
    assert receipt["origin"]["preexisting_music"] is False
    assert receipt["origin"]["external_samples"] == []
    print(json.dumps({"delivery_contract": "pass", "stem_max_error_lsb": error}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
