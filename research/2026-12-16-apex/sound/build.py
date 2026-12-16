#!/usr/bin/env python3
"""Build the V12 shot-87 physics-led contact and shoulder-drain sound pass.

The renderer is deliberately short-buffered: it synthesises two local effects,
patches two exact picture-frame intervals into the locked V11.1 programme, and
never allocates a five-minute PCM array.  All generated detail is deterministic
and uses no downloaded or third-party sound assets.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess as sp
from typing import Any

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCRATCH = ROOT / ".runtime/apex12/sound"
CUES_PATH = HERE / "cues.json"
CAPTIONS = ROOT / "research/2026-12-16-contact/sync/captions.tsv"
CONTACT_PROGRAM = ROOT / "research/2026-12-16-contact/sync/program.m4a"
PICTURE = ROOT / "research/2026-12-16-contact/screen/sampled.mp4"
RATE = 48_000
FPS = 24
SAMPLES_PER_FRAME = RATE // FPS
SEED = 12_121_687
FFMPEG = [
    "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2",
    "-filter_threads", "1", "-filter_complex_threads", "1", "-y",
]


def run(arguments: list[str]) -> None:
    sp.run(arguments, check=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def db(value: float) -> float:
    return 10.0 ** (value / 20.0)


def rms_dbfs(samples: np.ndarray) -> float:
    value = float(np.sqrt(np.mean(samples.astype(np.float64) ** 2)))
    return 20.0 * math.log10(max(value, 1.0e-12))


def spectral_filter(samples: np.ndarray, low: float, high: float) -> np.ndarray:
    """Apply a soft-edged band window to one short mono event buffer."""
    spectrum = np.fft.rfft(samples)
    frequencies = np.fft.rfftfreq(len(samples), 1.0 / RATE)
    low_width = max(10.0, low * 0.32)
    high_width = max(70.0, high * 0.16)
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
    return np.fft.irfft(spectrum * response, n=len(samples)).astype(np.float32)


def unit(samples: np.ndarray) -> np.ndarray:
    return samples / max(float(np.sqrt(np.mean(samples.astype(np.float64) ** 2))), 1.0e-8)


def smooth(values: np.ndarray, seconds: float) -> np.ndarray:
    width = max(1, round(seconds * RATE))
    kernel = np.ones(width, dtype=np.float32) / width
    return np.convolve(values, kernel, mode="same").astype(np.float32)


def equal_power_pan(mono: np.ndarray, position: np.ndarray | float) -> np.ndarray:
    values = np.asarray(position, dtype=np.float32)
    if values.ndim == 0:
        values = np.full(len(mono), values, dtype=np.float32)
    angle = (np.clip(values, -1.0, 1.0) + 1.0) * np.pi / 4.0
    return np.column_stack((mono * np.cos(angle), mono * np.sin(angle))).astype(np.float32)


def add_modal_hit(
    target: np.ndarray,
    rng: np.random.Generator,
    time_s: float,
    amplitude: float,
    pan_value: float,
    duration_s: float,
    frequencies: tuple[float, ...],
    brightness: float = 0.08,
) -> None:
    first = round(time_s * RATE)
    length = min(round(duration_s * RATE), len(target) - first)
    if length <= 0:
        return
    time = np.arange(length, dtype=np.float32) / RATE
    body = np.zeros(length, dtype=np.float32)
    for index, frequency in enumerate(frequencies):
        decay = duration_s / (3.1 + index * 0.55)
        phase_wander = 0.004 * np.sin(2.0 * np.pi * (2.1 + index * 0.37) * time)
        body += (
            np.sin(2.0 * np.pi * frequency * time + phase_wander)
            * np.exp(-time / max(decay, 0.012))
            / (1.0 + index * 0.48)
        )
    excitation = unit(spectral_filter(rng.standard_normal(length).astype(np.float32), 90, 3900))
    body = unit(body + brightness * excitation * np.exp(-time / 0.018))
    attack = np.minimum(1.0, time / 0.0025)
    hit = body * attack * np.exp(-time / max(duration_s / 3.5, 0.02)) * amplitude
    target[first:first + length] += equal_power_pan(hit, pan_value)


def dialogue_gain(duration_s: float, absolute_start_s: float, gain_db: float) -> np.ndarray:
    length = round(duration_s * RATE)
    result = np.ones(length, dtype=np.float32)
    with CAPTIONS.open(newline="", encoding="utf-8-sig") as source:
        rows = csv.DictReader(source, delimiter="\t")
        for row in rows:
            begin = float(row["start"]) - absolute_start_s
            end = float(row["end"]) - absolute_start_s
            if end <= 0.0 or begin >= duration_s:
                continue
            lo = max(0, round(begin * RATE))
            hi = min(length, round(end * RATE))
            result[lo:hi] = np.minimum(result[lo:hi], db(gain_db))
            edge = round(0.09 * RATE)
            if lo:
                first = max(0, lo - edge)
                result[first:lo] = np.minimum(
                    result[first:lo], np.linspace(1.0, db(gain_db), lo - first, dtype=np.float32)
                )
            if hi < length:
                last = min(length, hi + edge)
                result[hi:last] = np.minimum(
                    result[hi:last], np.linspace(db(gain_db), 1.0, last - hi, dtype=np.float32)
                )
    return result


def read_inputs() -> tuple[dict[str, Any], dict[str, Any]]:
    cues = json.loads(CUES_PATH.read_text(encoding="utf-8"))
    assert cues["picture_fps"] == FPS and cues["sample_rate"] == RATE
    assert cues["programme_duration_frames"] == FPS * 300
    events = cues["events"]
    assert len(events) == 2 and len({item["name"] for item in events}) == 2
    for event in events:
        assert event["absolute_frame"] >= 0 and event["duration_frames"] > 0
        assert event["absolute_frame"] + event["duration_frames"] <= FPS * 300
    physics_path = ROOT / cues["physics_96hz"]
    physics = json.loads(physics_path.read_text(encoding="utf-8"))
    assert physics["timing"]["fps"] == 96
    assert physics["timing"]["frame_count"] == 632
    assert physics["timing"]["main_timeline_frame_offset_24hz"] == 4602
    active = [row["frame_96hz"] for row in physics["frames"] if row["contact"]["active"]]
    expected = list(range(96, 126)) + list(range(143, 152))
    assert active == expected
    return cues, physics


def physics_arrays(physics: dict[str, Any], duration_s: float, time_scale: float) -> tuple[np.ndarray, np.ndarray]:
    source_times = np.asarray([row["time_s"] for row in physics["frames"]], dtype=np.float64)
    forces = np.asarray([row["contact"]["normal_force_n"] for row in physics["frames"]], dtype=np.float64)
    impulses = np.asarray(
        [row["contact"]["normal_impulse_this_frame_ns"] for row in physics["frames"]], dtype=np.float64
    )
    output_times = np.arange(round(duration_s * RATE), dtype=np.float64) / RATE / time_scale
    force = np.interp(output_times, source_times, forces, left=0.0, right=0.0).astype(np.float32)
    impulse = np.interp(output_times, source_times, impulses, left=0.0, right=0.0).astype(np.float32)
    return force, impulse


def contact_sound(
    physics: dict[str, Any],
    rng: np.random.Generator,
    time_scale: float = 1.0,
    include_dialogue_duck: bool = True,
) -> tuple[np.ndarray, dict[str, Any]]:
    duration_s = 158 / FPS * time_scale
    length = round(duration_s * RATE)
    time = np.arange(length, dtype=np.float32) / RATE
    source_time = time / time_scale
    force, impulse = physics_arrays(physics, duration_s, time_scale)
    peak_force = max(float(np.max(force)), 1.0)
    contact = np.sqrt(np.clip(force / peak_force, 0.0, 1.0)).astype(np.float32)
    contact = smooth(contact, 0.006 * time_scale)

    raw = rng.standard_normal(length).astype(np.float32)
    # Perspective bed: the cars remain fast, but neither broadband noise nor a tonal whistle is sustained.
    road = unit(spectral_filter(raw, 42, 420))
    wet = unit(spectral_filter(np.roll(raw, 317), 340, 2350))
    pressure = unit(spectral_filter(np.roll(raw, 911), 26, 210))
    tread_phase = 0.64 + 0.20 * np.maximum(0.0, np.sin(2 * np.pi * (15.2 + 1.1 * source_time) * source_time))
    perspective = np.interp(source_time, [0.0, 0.9, 1.65, 4.5, 6.583], [0.70, 1.0, 0.86, 0.72, 0.56])
    bed_mono = (0.055 * road * tread_phase + 0.022 * wet + 0.035 * pressure) * perspective
    bed_pan = np.interp(source_time, [0.0, 1.0, 2.0, 6.583], [-0.12, 0.0, 0.11, 0.28])
    bed = equal_power_pan(bed_mono, bed_pan)

    # Force-driven sheet stress and paint/metal scrape. The secondary contact remains deliberately light.
    stress_excitation = unit(spectral_filter(np.roll(raw, 1471), 72, 760))
    scrape_excitation = unit(spectral_filter(np.roll(raw, 2039), 470, 4550))
    coarse = 0.66 + 0.20 * np.sin(2 * np.pi * 33.0 * source_time) + 0.14 * np.sin(2 * np.pi * 51.7 * source_time + 0.7)
    low_mono = stress_excitation * contact * coarse * 0.42
    high_mono = scrape_excitation * contact * (0.20 + 0.12 * np.clip(impulse / max(float(np.max(impulse)), 1.0), 0, 1))
    contact_pan = np.interp(source_time, [0.99, 1.31, 1.49, 1.58], [-0.34, 0.11, 0.18, 0.27])
    low = equal_power_pan(low_mono, contact_pan)
    high = equal_power_pan(high_mono, contact_pan)

    detail = np.zeros((length, 2), dtype=np.float32)
    scale = time_scale
    # Main load, four near-simultaneous mount failures, and the much lighter second brush.
    add_modal_hit(detail, rng, 0.9946 * scale, 0.50, -0.29, 0.48 * scale, (86, 128, 191, 283), 0.055)
    mount_times = sorted(
        value
        for component in physics["summary"]["components"].values()
        for value in component["mount_failure_time_s"]
    )
    for index, event_time in enumerate(mount_times):
        add_modal_hit(
            detail, rng, event_time * scale + index * 0.0013 * scale,
            0.035 - index * 0.002, -0.22 + index * 0.055, 0.095 * scale,
            (690 + index * 41, 1260 + index * 67, 2440 + index * 83), 0.25,
        )
    add_modal_hit(detail, rng, 1.4896 * scale, 0.14, 0.22, 0.21 * scale, (104, 173, 316), 0.06)

    # Paint micro-fractures: irregular, low-level and bounded below 8 kHz.
    crack_times = (1.035, 1.087, 1.158, 1.232, 1.284, 1.505, 1.548)
    for index, event_time in enumerate(crack_times):
        add_modal_hit(
            detail, rng, event_time * scale, 0.026 * (0.93 ** index),
            -0.17 + 0.055 * index, 0.055 * scale,
            (930 + index * 61, 1710 + index * 87, 3230 + index * 109), 0.33,
        )

    # Two detached trim pieces move away from the contact, then make only tiny receding taps.
    receding = ((1.24, -0.42, 0.070), (1.42, 0.43, 0.057), (1.78, -0.66, 0.040), (2.17, 0.72, 0.029))
    for index, (event_time, position, amplitude) in enumerate(receding):
        add_modal_hit(
            detail, rng, event_time * scale, amplitude, position,
            (0.17 + 0.04 * index) * scale, (148 + index * 23, 362 + index * 41, 790 + index * 53), 0.13,
        )

    low += spectral_stereo(detail, 32, 560)
    high += spectral_stereo(detail, 430, 7900)
    if include_dialogue_duck:
        absolute_start_s = 4602 / FPS
        low *= dialogue_gain(duration_s, absolute_start_s, -4.0)[:, None]
        high *= dialogue_gain(duration_s, absolute_start_s, -9.0)[:, None]
    result = bed + low + high
    # The published gain is part of the cue contract; quarter-speed is authored slightly roomier.
    result *= db(-12.0 if time_scale == 1.0 else -10.0)
    result = soft_limit(result, 0.58)
    report = {
        "duration_s": duration_s,
        "time_scale": time_scale,
        "first_contact_s": 0.994583333 * time_scale,
        "second_contact_s": 1.487083333 * time_scale,
        "peak_force_n": peak_force,
        "rms_dbfs": round(rms_dbfs(result), 3),
        "peak_dbfs": round(20 * math.log10(max(float(np.max(np.abs(result))), 1.0e-12)), 3),
        "physics_samples": len(physics["frames"]),
    }
    return result.astype(np.float32), report


def spectral_stereo(samples: np.ndarray, low: float, high: float) -> np.ndarray:
    return np.column_stack(
        (spectral_filter(samples[:, 0], low, high), spectral_filter(samples[:, 1], low, high))
    ).astype(np.float32)


def soft_limit(samples: np.ndarray, threshold: float) -> np.ndarray:
    return (threshold * np.tanh(samples / threshold)).astype(np.float32)


def drain_sound(rng: np.random.Generator) -> tuple[np.ndarray, dict[str, Any]]:
    duration_s = 1.0
    length = RATE
    time = np.arange(length, dtype=np.float32) / RATE
    raw = rng.standard_normal(length).astype(np.float32)
    tyre = unit(spectral_filter(raw, 58, 710))
    water = unit(spectral_filter(np.roll(raw, 193), 620, 5200))
    grit = unit(spectral_filter(np.roll(raw, 673), 1800, 7100))
    tread = 0.70 + 0.22 * np.maximum(0.0, np.sin(2 * np.pi * (17.0 + 2.2 * time) * time))
    channel = np.interp(time, [0.0, 0.18, 0.48, 0.72, 1.0], [0.08, 0.52, 1.0, 0.46, 0.0])
    droplets = 0.25 + 0.75 * np.maximum(0.0, np.sin(2 * np.pi * 29.3 * time + 0.5)) ** 3
    mono = 0.16 * tyre * tread + 0.19 * water * channel + 0.045 * grit * droplets * channel
    position = np.interp(time, [0.0, 1.0], [0.08, 0.42])
    result = equal_power_pan(mono, position)
    # One road seam at local frame 13; it is suspension/body energy plus a short wet tail.
    add_modal_hit(result, rng, 13 / FPS, 0.32, 0.18, 0.24, (74, 119, 205, 347), 0.05)
    add_modal_hit(result, rng, 13 / FPS + 0.018, 0.055, 0.32, 0.075, (840, 1590, 2890), 0.24)
    envelope = np.minimum(1.0, time / 0.025) * np.minimum(1.0, (1.0 - time) / 0.07).clip(0.0, 1.0)
    result *= envelope[:, None] * db(-17.5)
    result = soft_limit(result, 0.44)
    return result, {
        "duration_s": duration_s,
        "seam_s": 13 / FPS,
        "rms_dbfs": round(rms_dbfs(result), 3),
        "peak_dbfs": round(20 * math.log10(max(float(np.max(np.abs(result))), 1.0e-12)), 3),
    }


def write_flac(samples: np.ndarray, name: str) -> Path:
    raw = SCRATCH / f"{name}.f32"
    samples.astype("<f4").tofile(raw)
    destination = HERE / f"{name}.flac"
    run(FFMPEG + [
        "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", str(raw),
        "-c:a", "flac", "-sample_fmt", "s32", str(destination),
    ])
    return destination


def extract_clean_segments(cues: dict[str, Any]) -> tuple[Path, Path]:
    clean_mix = ROOT / cues["clean_contact_mix"]
    # Keep the two short lossless clean beds beside the build.  This makes a
    # rerun independent of disposable historical runtime files while preserving
    # the exact dialogue/music timing used to remove the old post-mix collision.
    drain_clean = HERE / "drain-clean-base.flac"
    shot_clean = HERE / "shot87-clean-base.flac"
    if not drain_clean.exists():
        run(FFMPEG + [
            "-ss", f"{4386 / FPS:.9f}", "-t", f"{24 / FPS:.9f}", "-i", str(CONTACT_PROGRAM),
            "-ar", str(RATE), "-ac", "2", "-c:a", "flac", "-sample_fmt", "s32", str(drain_clean),
        ])
    if not shot_clean.exists():
        if not clean_mix.exists():
            raise FileNotFoundError(
                f"{clean_mix} is required once to create {shot_clean.name} without the previous post-mix contact"
            )
        run(FFMPEG + [
            "-ss", f"{4602 / FPS:.9f}", "-t", f"{158 / FPS:.9f}", "-i", str(clean_mix),
            "-ar", str(RATE), "-ac", "2", "-c:a", "flac", "-sample_fmt", "s32", str(shot_clean),
        ])
    return drain_clean, shot_clean


def mix_local(clean: Path, effect: Path, duration_s: float, name: str) -> Path:
    destination = SCRATCH / f"{name}-new.flac"
    run(FFMPEG + [
        "-i", str(clean), "-i", str(effect), "-filter_complex",
        f"[0:a][1:a]amix=inputs=2:duration=first:normalize=0,"
        f"alimiter=limit=0.835:attack=4:release=80:level=false:latency=true,"
        f"atrim=duration={duration_s:.9f}[out]",
        "-map", "[out]", "-ar", str(RATE), "-ac", "2", "-c:a", "flac", "-sample_fmt", "s32",
        str(destination),
    ])
    return destination


def build_program(base: Path, drain: Path, shot: Path) -> Path:
    destination = HERE / "program.m4a"
    drain_start = 4386 / FPS
    drain_end = 4410 / FPS
    shot_start = 4602 / FPS
    shot_end = 4760 / FPS
    graph = (
        f"[0:a]atrim=0:{drain_start:.9f},asetpts=PTS-STARTPTS[a0];"
        f"[1:a]atrim=duration={drain_end - drain_start:.9f},asetpts=PTS-STARTPTS[a1];"
        f"[0:a]atrim={drain_end:.9f}:{shot_start:.9f},asetpts=PTS-STARTPTS[a2];"
        f"[2:a]atrim=duration={shot_end - shot_start:.9f},asetpts=PTS-STARTPTS[a3];"
        f"[0:a]atrim={shot_end:.9f}:300,asetpts=PTS-STARTPTS[a4];"
        "[a0][a1][a2][a3][a4]concat=n=5:v=0:a=1,"
        "alimiter=limit=0.835:attack=4:release=80:level=false:latency=true,"
        "atrim=end_sample=14400000[out]"
    )
    run(FFMPEG + [
        "-i", str(base), "-i", str(drain), "-i", str(shot), "-filter_complex", graph,
        "-map", "[out]", "-c:a", "aac", "-b:a", "256k", "-ar", str(RATE), "-ac", "2",
        "-movflags", "+faststart", str(destination),
    ])
    return destination


def build_quarter(effect: np.ndarray) -> Path:
    raw = SCRATCH / "contact-quarter.f32"
    effect.astype("<f4").tofile(raw)
    destination = HERE / "contact-quarter.m4a"
    run(FFMPEG + [
        "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", str(raw),
        "-af", "alimiter=limit=0.78:attack=5:release=120:level=false:latency=true,atrim=end_sample=1264000",
        "-c:a", "aac", "-b:a", "256k", "-ar", str(RATE), "-ac", "2", "-movflags", "+faststart",
        str(destination),
    ])
    return destination


def build_ab(old_program: Path, new_shot: Path) -> Path:
    destination = HERE / "ab.mp4"
    start = 4602 / FPS
    duration = 158 / FPS
    # The same picture is shown twice. Only the first half carries V11.1 audio; the second carries V12 audio.
    graph = (
        f"[0:v]trim=0:{duration:.9f},setpts=PTS-STARTPTS,scale=-2:720,"
        "drawbox=x=0:y=0:w=iw:h=18:color=red@0.78:t=fill[v0];"
        f"[0:v]trim=0:{duration:.9f},setpts=PTS-STARTPTS,scale=-2:720,"
        "drawbox=x=0:y=0:w=iw:h=18:color=green@0.78:t=fill[v1];"
        f"[1:a]atrim={start:.9f}:{start + duration:.9f},asetpts=PTS-STARTPTS[a0];"
        f"[2:a]atrim=duration={duration:.9f},asetpts=PTS-STARTPTS[a1];"
        "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]"
    )
    run(FFMPEG + [
        "-i", str(PICTURE), "-i", str(old_program), "-i", str(new_shot),
        "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(destination),
    ])
    return destination


def main() -> None:
    SCRATCH.mkdir(parents=True, exist_ok=True, mode=0o700)
    cues, physics = read_inputs()
    base = ROOT / cues["base_programme"]
    physics_path = ROOT / cues["physics_96hz"]
    rng = np.random.default_rng(SEED)

    drain_effect, drain_report = drain_sound(rng)
    contact_effect, contact_report = contact_sound(physics, rng, 1.0, True)
    quarter_effect, quarter_report = contact_sound(physics, rng, 4.0, False)
    drain_effect_path = write_flac(drain_effect, "drain-sfx")
    contact_effect_path = write_flac(contact_effect, "contact-sfx")
    drain_clean, shot_clean = extract_clean_segments(cues)
    drain_new = mix_local(drain_clean, drain_effect_path, 1.0, "drain")
    shot_new = mix_local(shot_clean, contact_effect_path, 158 / FPS, "shot87")
    programme = build_program(base, drain_new, shot_new)
    quarter = build_quarter(quarter_effect)
    audition = build_ab(base, shot_new)

    outputs = (programme, audition, contact_effect_path, drain_effect_path, quarter)
    report = {
        "schema": "apex-v12-contact-sound-build-v1",
        "seed": SEED,
        "threads": 2,
        "inputs": {
            "base_programme": {"path": str(base.relative_to(ROOT)), "sha256": sha256(base)},
            "clean_contact_mix": {
                "path": str((ROOT / cues["clean_contact_mix"]).relative_to(ROOT)),
                "available": (ROOT / cues["clean_contact_mix"]).exists(),
                "sha256": sha256(ROOT / cues["clean_contact_mix"])
                if (ROOT / cues["clean_contact_mix"]).exists() else None,
            },
            "clean_local_beds": [
                {"path": str(path.relative_to(ROOT)), "sha256": sha256(path)}
                for path in (drain_clean, shot_clean)
            ],
            "physics_96hz": {"path": str(physics_path.relative_to(ROOT)), "sha256": sha256(physics_path)},
            "cues": {"path": str(CUES_PATH.relative_to(ROOT)), "sha256": sha256(CUES_PATH)},
        },
        "timing": {
            "drain_absolute_frames": [4386, 4409],
            "shot_087_absolute_frames": [4602, 4759],
            "first_contact_absolute_seconds": 4602 / FPS + 0.994583333,
            "second_contact_absolute_seconds": 4602 / FPS + 1.487083333,
            "quarter_first_contact_seconds": 0.994583333 * 4,
        },
        "render": {"drain": drain_report, "contact": contact_report, "quarter": quarter_report},
        "outputs": [
            {"path": str(path.relative_to(ROOT)), "sha256": sha256(path), "bytes": path.stat().st_size}
            for path in outputs
        ],
    }
    (HERE / "build.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
