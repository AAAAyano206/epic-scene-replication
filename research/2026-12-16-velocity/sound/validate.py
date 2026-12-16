#!/usr/bin/env python3
"""Validate duration, frame/sample alignment, voice preservation and programme level."""

from __future__ import annotations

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

import build


HERE = Path(__file__).resolve().parent
RATE = build.RATE
FPS = build.FPS
FF = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2"]


def decode(path: Path, begin: float, duration: float) -> np.ndarray:
    payload = sp.check_output(FF + [
        "-ss", f"{begin:.9f}", "-t", f"{duration:.9f}", "-i", str(path),
        "-ar", str(RATE), "-ac", "2", "-f", "f32le", "-",
    ])
    return np.frombuffer(payload, dtype="<f4").reshape(-1, 2)


def rms(samples: np.ndarray) -> float:
    return 20 * math.log10(max(float(np.sqrt(np.mean(samples.astype(np.float64) ** 2))), 1e-9))


def stereo_rms(samples: np.ndarray) -> list[float]:
    return [round(rms(samples[:, channel]), 2) for channel in (0, 1)]


def loudness(path: Path) -> dict:
    process = sp.run([
        "ffmpeg", "-hide_banner", "-loglevel", "info", "-nostdin", "-threads", "2",
        "-i", str(path), "-filter_complex", "ebur128=peak=true", "-f", "null", "-",
    ], text=True, capture_output=True)
    text = process.stderr
    import re
    summary = text.rsplit("Summary:", 1)[-1]
    block = re.search(
        r"I:\s*(-?[0-9.]+) LUFS.*?LRA:\s*([0-9.]+) LU.*?Peak:\s*(-?[0-9.]+) dBFS",
        summary,
        re.S,
    )
    if not block:
        raise RuntimeError("ebur128 summary missing")
    return {"integrated_lufs": float(block.group(1)), "loudness_range_lu": float(block.group(2)), "true_peak_dbtp": float(block.group(3))}


def main() -> None:
    output = HERE / "program.m4a"
    probe = json.loads(sp.check_output([
        "ffprobe", "-v", "error", "-show_entries", "stream=codec_name,sample_rate,channels,duration",
        "-of", "json", str(output),
    ], text=True))["streams"][0]
    assert probe["codec_name"] == "aac" and int(probe["sample_rate"]) == RATE
    assert int(probe["channels"]) == 2 and abs(float(probe["duration"]) - 300.0) < 0.001
    cues = build.read_cues()
    report = json.loads((HERE / "build.json").read_text(encoding="utf-8"))
    assert report["output"]["sha256"] == build.sha256(output)
    event_checks = []
    effects_path = build.SCRATCH / "velocity-effects.flac"
    spray_waveforms = []
    for event in cues["events"]:
        first = event["frame"] / FPS
        duration = event["duration_frames"] / FPS
        before = decode(build.SOURCE, first, duration)
        after = decode(output, first, duration)
        delta = after - before
        effect = decode(effects_path, first, duration)
        third = len(effect) // 3
        spatial = {
            "first_third_lr_dbfs": stereo_rms(effect[:third]),
            "last_third_lr_dbfs": stereo_rms(effect[-third:]),
            "whole_lr_dbfs": stereo_rms(effect),
        }
        event_checks.append({
            "name": event["name"], "first_sample": event["frame"] * build.SAMPLES_PER_FRAME,
            "duration_samples": event["duration_frames"] * build.SAMPLES_PER_FRAME,
            "source_rms_dbfs": round(rms(before), 2), "output_rms_dbfs": round(rms(after), 2),
            "decoded_delta_rms_dbfs": round(rms(delta), 2),
            "spatial": spatial,
        })
        assert rms(delta) > (-55.0 if event["kind"] == "wide" else -49.0), event_checks[-1]
        assert rms(after) < -7.0, event_checks[-1]
        if event["kind"] == "pass":
            assert spatial["first_third_lr_dbfs"][0] > spatial["first_third_lr_dbfs"][1] + 2.0
            assert spatial["last_third_lr_dbfs"][1] > spatial["last_third_lr_dbfs"][0] + 2.0
        elif event["kind"] == "pier_pass":
            assert spatial["first_third_lr_dbfs"][1] > spatial["first_third_lr_dbfs"][0] + 2.0
            assert spatial["last_third_lr_dbfs"][0] > spatial["last_third_lr_dbfs"][1] + 2.0
        elif event["kind"] == "wheel":
            assert spatial["whole_lr_dbfs"][1] > spatial["whole_lr_dbfs"][0] + 2.0
        elif event["kind"] == "spray":
            spray_waveforms.append(effect.mean(axis=1))
            if event["direction"] > 0:
                assert spatial["whole_lr_dbfs"][0] > spatial["whole_lr_dbfs"][1] + 1.0
            else:
                assert spatial["whole_lr_dbfs"][1] > spatial["whole_lr_dbfs"][0] + 1.0
        elif event["kind"] == "wide":
            assert abs(spatial["whole_lr_dbfs"][0] - spatial["whole_lr_dbfs"][1]) < 1.0
        if "closest_frame" in event:
            frame_energy = [
                float(np.mean(effect[index * build.SAMPLES_PER_FRAME : (index + 1) * build.SAMPLES_PER_FRAME] ** 2))
                for index in range(event["duration_frames"])
            ]
            peak_frame = event["frame"] + int(np.argmax(frame_energy))
            assert abs(peak_frame - event["closest_frame"]) <= 1, (event["name"], peak_frame)
            event_checks[-1]["measured_pressure_peak_frame"] = peak_frame
    spray_correlations = []
    for left in range(len(spray_waveforms)):
        for right in range(left + 1, len(spray_waveforms)):
            length = min(len(spray_waveforms[left]), len(spray_waveforms[right]))
            correlation = float(np.corrcoef(spray_waveforms[left][:length], spray_waveforms[right][:length])[0, 1])
            spray_correlations.append(round(correlation, 4))
    assert spray_correlations and max(map(abs, spray_correlations)) < 0.25, spray_correlations
    # The low-level blue pass ends before the barrier contact. No new layer may cover the existing collision mix.
    collision_start = 4791 / FPS
    collision_duration = (5032 - 4791) / FPS
    collision_effect = decode(effects_path, collision_start, collision_duration)
    collision_source = decode(build.SOURCE, collision_start, collision_duration)
    collision_output = decode(output, collision_start, collision_duration)
    assert float(np.max(np.abs(collision_effect))) == 0.0
    collision_residue = rms(collision_output - collision_source)
    assert collision_residue < -45.0, collision_residue
    restored_start = 5291 / FPS
    restored_duration = 45 / FPS
    restored_effect = decode(effects_path, restored_start, restored_duration)
    restored_source = decode(build.SOURCE, restored_start, restored_duration)
    restored_output = decode(output, restored_start, restored_duration)
    assert float(np.max(np.abs(restored_effect))) == 0.0
    restored_residue = rms(restored_output - restored_source)
    assert restored_residue < -45.0, restored_residue
    cue_frames = {int(event["frame"]) for event in cues["events"]}
    assert 5291 not in cue_frames and 5688 not in cue_frames
    # Outside all designed cues the only difference should be AAC-generation residue.
    quiet = decode(output, 110.0, 1.0) - decode(build.SOURCE, 110.0, 1.0)
    assert rms(quiet) < -47.0, rms(quiet)
    level = loudness(output)
    assert -17.4 <= level["integrated_lufs"] <= -15.6, level
    assert level["true_peak_dbtp"] <= -1.0, level
    result = {
        "ok": True,
        "output": {"sha256": build.sha256(output), "bytes": output.stat().st_size, **probe},
        "picture_fps": FPS,
        "samples_per_frame": build.SAMPLES_PER_FRAME,
        "events": event_checks,
        "spray_pair_correlations": spray_correlations,
        "collision_window": {
            "range_frames": [4791, 5031],
            "added_layer_peak": float(np.max(np.abs(collision_effect))),
            "aac_residue_rms_dbfs": round(collision_residue, 2),
        },
        "restored_rejected_wide": {
            "range_frames": [5291, 5335],
            "added_layer_peak": float(np.max(np.abs(restored_effect))),
            "aac_residue_rms_dbfs": round(restored_residue, 2),
        },
        "outside_cue_aac_residue_rms_dbfs": round(rms(quiet), 2),
        "loudness": level,
    }
    (HERE / "validation.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
