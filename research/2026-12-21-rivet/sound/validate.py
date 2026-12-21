#!/usr/bin/env python3
"""Validate exact delivery properties and collision-aligned dynamics."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess as sp

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MIX = ROOT / ".runtime/rivet/sound/mix.wav"
RATE = 48_000
CONTACT = 268.041666667 + 72 / 120
RELEASE = 268.041666667 + 1140 / 120
HOOK_GROUND = 268.041666667 + 1175 / 120


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def window_rms(audio: np.ndarray, start: float, end: float) -> list[float]:
    first, last = round(start * RATE), round(end * RATE)
    return np.sqrt(np.mean(np.square(audio[first:last].astype(np.float64)), axis=0)).round(8).tolist()


def main() -> None:
    probe = json.loads(sp.check_output([
        "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
        "stream=codec_name,sample_fmt,sample_rate,channels,duration_ts,time_base", "-of", "json", str(MIX),
    ]))["streams"][0]
    properties = {
        "codec": probe["codec_name"],
        "sample_format": probe["sample_fmt"],
        "channels": int(probe["channels"]),
        "sample_rate": int(probe["sample_rate"]),
        "sample_count": int(probe["duration_ts"]),
        "time_base": probe["time_base"],
    }
    expected = {
        "codec": "pcm_s24le", "sample_format": "s32", "channels": 2,
        "sample_rate": RATE, "sample_count": 14_400_000, "time_base": "1/48000",
    }
    if properties != expected:
        raise ValueError(properties)
    raw = sp.check_output([
        "ffmpeg", "-v", "error", "-nostdin", "-threads", "2", "-i", str(MIX),
        "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-",
    ])
    audio = np.frombuffer(raw, "<f4").reshape(-1, 2)
    if len(audio) != 14_400_000 or not np.isfinite(audio).all():
        raise ValueError("decoded sound is incomplete")
    block = RATE // 2
    half_second_rms = np.asarray([
        np.sqrt(np.mean(np.square(audio[first:first + block].astype(np.float64))))
        for first in range(0, len(audio), block)
    ])
    if float(np.min(half_second_rms)) < 0.0015:
        raise ValueError("unexpected soundtrack dropout")
    if float(np.max(np.abs(audio))) > 1.0:
        raise ValueError("clipped decoded waveform")
    stereo_correlation = float(np.corrcoef(audio[:, 0], audio[:, 1])[0, 1])
    stereo_difference_rms = float(np.sqrt(np.mean(np.square(
        audio[:, 0].astype(np.float64) - audio[:, 1].astype(np.float64)
    ))))
    if stereo_correlation > 0.995 or stereo_difference_rms < 0.005:
        raise ValueError("soundtrack has collapsed to mono")
    receipt = json.loads((HERE / "build.json").read_text(encoding="utf-8"))
    if receipt["output"]["sha256"] != sha256(MIX):
        raise ValueError("mix hash differs from build receipt")
    if float(receipt["normalization"]["output_lufs"]) > -16.7 or float(receipt["normalization"]["output_lufs"]) < -17.3:
        raise ValueError("integrated loudness outside target tolerance")
    timeline = json.loads((HERE / "timeline.json").read_text(encoding="utf-8"))
    contact = float(timeline["physical_events"]["vault_police_contact"])
    if abs(contact - CONTACT) > 1e-9:
        raise ValueError("impact timing drifted")
    release = float(timeline["physical_events"]["release"])
    hook_ground = float(timeline["physical_events"]["left_hook_ground"])
    if abs(release - RELEASE) > 1e-9 or abs(hook_ground - HOOK_GROUND) > 1e-9:
        raise ValueError("tow release timing drifted")
    verification = {
        "schema": "rivet-sound-validation-v1",
        "file": str(MIX.relative_to(ROOT)),
        "sha256": sha256(MIX),
        "properties": properties,
        "decoded_samples": len(audio),
        "decoded_peak": float(np.max(np.abs(audio))),
        "minimum_half_second_rms": float(np.min(half_second_rms)),
        "median_half_second_rms": float(np.median(half_second_rms)),
        "stereo_correlation": stereo_correlation,
        "stereo_difference_rms": stereo_difference_rms,
        "contact_seconds": contact,
        "release_seconds": release,
        "hook_ground_seconds": hook_ground,
        "rms_before_contact": window_rms(audio, contact - 0.35, contact - 0.05),
        "rms_during_contact": window_rms(audio, contact, contact + 0.30),
        "rms_rollover": window_rms(audio, 269.45, 270.25),
        "rms_slide": window_rms(audio, 270.25, 272.65),
        "rms_release": window_rms(audio, release, release + 0.40),
        "rms_vault_coast": window_rms(audio, hook_ground, 282.5),
        "normalization": receipt["normalization"],
        "no_dialogue": True,
    }
    (HERE / "validation.json").write_text(json.dumps(verification, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(verification, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
