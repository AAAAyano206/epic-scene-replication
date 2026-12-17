#!/usr/bin/env python3
"""Build the V15 unified-keel programme and native 120 Hz slow soundtrack.

The action pass is driven by the same 120 Hz state used by the picture.  The
script accepts a small, documented set of aliases so the dynamics producer can
refine field names without forcing hand-authored event timings into the mix.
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
SCRATCH = ROOT / ".runtime/keel15/sound"
MOTION = Path(os.environ.get("BREAKWATER_MOTION", HERE.parent / "physics/motion.npz"))
EVENTS = Path(os.environ.get("BREAKWATER_EVENTS", HERE.parent / "physics/events.json"))
STRUCTURE_EVENTS = Path(os.environ.get("BREAKWATER_STRUCTURE_EVENTS", HERE.parent / "structure/events.json"))
STRUCTURE_MANIFEST = Path(os.environ.get("BREAKWATER_STRUCTURE_MANIFEST", HERE.parent / "structure/manifest.json"))
STRUCTURE_STATE = Path(os.environ.get("BREAKWATER_STRUCTURE_STATE", HERE.parent / "structure/glass-120hz.npz"))
BASE = ROOT / "research/2026-12-16-breakwater/sound/program.m4a"
CLEAN_DIALOGUE = ROOT / "research/2026-12-16-structure/sound/outputs/dialogue.wav"
CLEAN_VOICE_SPACE = ROOT / "research/2026-12-16-structure/sound/outputs/voice-space.flac"
CLEAN_MUSIC = ROOT / "research/2026-12-16-structure/sound/outputs/music.flac"
CAPTIONS = ROOT / "research/2026-12-16-contact/sync/captions.tsv"
SAMPLE_DIR = HERE / "samples"
RECORDED = {
    "glass_short": SAMPLE_DIR / "recorded-glass-short.ogg",
    "glass_tail": SAMPLE_DIR / "recorded-glass-tail.ogg",
    "metal_short": SAMPLE_DIR / "recorded-metal-short.ogg",
    "metal_cold": SAMPLE_DIR / "recorded-metal-cold.ogg",
    "slam_heavy": SAMPLE_DIR / "recorded-slam-heavy.ogg",
}
RATE = 48_000
PHYSICS_RATE = 120
PICTURE_RATE = 24
SOURCE_FRAMES = 430
SOURCE_SECONDS = SOURCE_FRAMES / PICTURE_RATE
SLOW_FACTOR = 5
SLOW_SECONDS = SOURCE_SECONDS * SLOW_FACTOR
ABSOLUTE_START = 4602 / PICTURE_RATE
SEED = 14_121_687
FFMPEG = [
    "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
    "-threads", "2", "-filter_threads", "1", "-filter_complex_threads", "1",
]
FFMPEG_READ = [
    "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
    "-threads", "2", "-filter_threads", "1", "-filter_complex_threads", "1",
]


def run(args: list[str]) -> None:
    sp.run(args, check=True)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def smooth(values: np.ndarray, seconds: float) -> np.ndarray:
    width = max(1, round(seconds * RATE))
    kernel = np.ones(width, dtype=np.float32) / width
    return np.convolve(values, kernel, mode="same").astype(np.float32)


def band_noise(rng: np.random.Generator, length: int, low: float, high: float) -> np.ndarray:
    values = rng.standard_normal(length).astype(np.float32)
    spectrum = np.fft.rfft(values)
    hz = np.fft.rfftfreq(length, 1.0 / RATE)
    edge_low = max(8.0, low * 0.35)
    edge_high = max(50.0, high * 0.15)
    response = np.zeros_like(hz)
    response[(hz >= low) & (hz <= high)] = 1.0
    first = (hz >= max(0.0, low - edge_low)) & (hz < low)
    last = (hz > high) & (hz <= high + edge_high)
    response[first] = 0.5 - 0.5 * np.cos(np.pi * (hz[first] - low + edge_low) / edge_low)
    response[last] = 0.5 + 0.5 * np.cos(np.pi * (hz[last] - high) / edge_high)
    filtered = np.fft.irfft(spectrum * response, n=length).astype(np.float32)
    rms = float(np.sqrt(np.mean(filtered.astype(np.float64) ** 2)))
    return filtered / max(rms, 1.0e-8)


def pan(mono: np.ndarray, position: np.ndarray | float) -> np.ndarray:
    location = np.asarray(position, dtype=np.float32)
    if location.ndim == 0:
        location = np.full(len(mono), location, dtype=np.float32)
    angle = (np.clip(location, -1.0, 1.0) + 1.0) * np.pi / 4.0
    return np.column_stack((mono * np.cos(angle), mono * np.sin(angle))).astype(np.float32)


def aliases(data: Any, *names: str) -> np.ndarray | None:
    for name in names:
        if name in data:
            return np.asarray(data[name])
    return None


def append_event(events: dict[str, Any], label: str, sample: int, **details: Any) -> None:
    """Append one de-duplicated 120 Hz event derived from solver state."""
    if sample < 0 or sample >= 2150:
        return
    records = events.setdefault("events", [])
    if not isinstance(records, list):
        return
    for record in records:
        prior = str(record.get("type", record.get("name", "")))
        prior_sample = record.get("sample", record.get("frame", record.get("sample_120hz", -1)))
        if (
            prior == label and prior_sample is not None and int(prior_sample) == sample
            and record.get("source") == details.get("source")
        ):
            return
    records.append({"type": label, "sample": sample, "time_s": sample / PHYSICS_RATE, **details})


def merge_structure_state(events: dict[str, Any]) -> dict[str, Any]:
    """Convert actual glass and cage state changes into deterministic sound cues."""
    if not STRUCTURE_STATE.exists():
        return {"present": False, "derived_events": 0}
    count_before = len(events.get("events", [])) if isinstance(events.get("events"), list) else 0
    with np.load(STRUCTURE_STATE) as packed:
        state = {name: packed[name] for name in packed.files}

    crack = aliases(state, "laminated_crack_alpha")
    if crack is not None and crack.shape[0] == 2150:
        energy = np.maximum(0.0, np.diff(crack.astype(np.float32), axis=0, prepend=crack[:1]))
        energy = np.sum(energy, axis=tuple(range(1, energy.ndim)))
        threshold = max(float(np.percentile(energy[energy > 0], 70)) if np.any(energy > 0) else 0.0, 0.04)
        candidates = np.flatnonzero(energy >= threshold)
        kept: list[int] = []
        for sample in candidates:
            if not kept or sample - kept[-1] >= 5:
                kept.append(int(sample))
        for sample in kept[:24]:
            append_event(events, "laminated_crack", sample, energy=float(energy[sample]), source="laminated")

    delamination = aliases(state, "laminated_delamination")
    if delamination is not None and delamination.shape[0] == 2150:
        growth = np.maximum(0.0, np.diff(delamination.astype(np.float32), axis=0, prepend=delamination[:1]))
        for pane in range(growth.shape[1]):
            candidates = np.flatnonzero(growth[:, pane] > max(0.015, float(np.percentile(growth[:, pane], 97))))
            if len(candidates):
                append_event(events, "laminated_delamination", int(candidates[0]), source=f"laminated-{pane}")

    side_state = aliases(state, "side_piece_state")
    release_frame = aliases(state, "side_piece_release_frame")
    if release_frame is None and side_state is not None:
        release_frame = np.full(side_state.shape[1], -1, dtype=np.int32)
        for piece in range(side_state.shape[1]):
            released = np.flatnonzero(side_state[:, piece] >= 2)
            if len(released):
                release_frame[piece] = int(released[0])
    if release_frame is not None:
        unique, totals = np.unique(release_frame[release_frame >= 0].astype(np.int32), return_counts=True)
        for sample, total in zip(unique, totals):
            append_event(events, "glass_piece_release", int(sample), released_shards=int(total), source="side-window")

    component_release = aliases(state, "component_release_frame")
    if component_release is not None and not has_event(events, "component_detach"):
        for component, sample in enumerate(component_release.astype(np.int32).ravel()):
            if sample >= 0:
                append_event(events, "component_detach", int(sample), source_component=f"component-{component}")

    cage_broken = aliases(state, "cage_edge_broken")
    if cage_broken is not None and cage_broken.shape[0] == 2150:
        breaks = np.maximum(0, np.diff(cage_broken.astype(np.int8), axis=0, prepend=cage_broken[:1])).sum(axis=1)
        active = [int(sample) for sample in np.flatnonzero(breaks > 0)]
        groups: list[list[int]] = []
        for sample in active:
            if not groups or sample - groups[-1][-1] > 36:
                groups.append([sample])
            else:
                groups[-1].append(sample)
        for group in groups:
            append_event(
                events, "cage_edge_break", group[0], broken_edges=int(np.sum(breaks[group])),
                last_sample=group[-1], source="cage",
            )

    # Resolve two structural regions from the same 225-node body-in-white
    # lattice used by the renderer.  A short sequence of plastic-work peaks is
    # more representative of roof/door-frame collapse than one generic crash.
    cage_rest = aliases(state, "cage_rest_local")
    cage_plastic = aliases(state, "cage_plastic_local")
    if cage_rest is not None and cage_plastic is not None and cage_plastic.shape[0] == 2150:
        increment = np.linalg.norm(
            np.diff(cage_plastic.astype(np.float32), axis=0, prepend=cage_plastic[:1]), axis=2
        )
        regions = {
            "roof_yield": cage_rest[:, 2] > 1.34,
            "door_frame_yield": (np.abs(cage_rest[:, 0]) > 0.55) & (cage_rest[:, 2] > 0.52),
        }
        for label, mask in regions.items():
            work = increment[:, mask].sum(axis=1)
            positive = work[work > 1.0e-6]
            if not len(positive):
                continue
            candidates = np.flatnonzero(work >= max(float(np.percentile(positive, 73)), 0.0015))
            groups: list[list[int]] = []
            for sample in candidates:
                if not groups or sample - groups[-1][-1] > 16:
                    groups.append([int(sample)])
                else:
                    groups[-1].append(int(sample))
            for group in groups[:8]:
                peak = max(group, key=lambda sample: work[sample])
                append_event(
                    events, label, peak, plastic_work=float(work[group].sum()),
                    last_sample=group[-1], source="body-in-white",
                )

    # Approximate first road contact for the actual 33,280 tempered-glass
    # micro-fragments from their solved release state and ballistic velocity.
    # Events are grouped in six-frame bins so the mix becomes a decaying bed
    # of grains instead of thousands of simultaneous digital clicks.
    required = ("micro_parent", "micro_breakup_delay", "micro_velocity_world",
                "side_piece_release_frame", "side_piece_vertices_world")
    if all(name in state for name in required):
        parent = state["micro_parent"].astype(np.int32)
        parent_release = state["side_piece_release_frame"].astype(np.int32)[parent]
        valid_parent = parent_release >= 0
        release = parent_release + state["micro_breakup_delay"].astype(np.int32)
        valid = valid_parent & (release < 2150)
        landing: list[int] = []
        for shard in np.flatnonzero(valid):
            frame = int(release[shard])
            z = float(state["side_piece_vertices_world"][frame, parent[shard], :, 2].mean())
            vz = float(state["micro_velocity_world"][shard, 2])
            flight = max(0.0, (vz + math.sqrt(max(0.0, vz * vz + 2.0 * 9.81 * max(z, 0.02)))) / 9.81)
            landing.append(min(2149, frame + round(flight * PHYSICS_RATE)))
        if landing:
            bins = np.bincount(np.asarray(landing, dtype=np.int32) // 6, minlength=359)
            for bucket in np.flatnonzero(bins >= 24):
                append_event(
                    events, "glass_piece_land", int(bucket * 6), landed_shards=int(bins[bucket]),
                    source="tempered-micro-fragments",
                )

    count_after = len(events.get("events", [])) if isinstance(events.get("events"), list) else count_before
    return {
        "present": True,
        "sha256": sha256(STRUCTURE_STATE),
        "arrays": sorted(state),
        "derived_events": count_after - count_before,
    }


def has_event(events: dict[str, Any], *needles: str) -> bool:
    records = events.get("events", events)
    if not isinstance(records, list):
        return False
    return any(
        any(needle in str(record.get("type", record.get("name", ""))).lower() for needle in needles)
        for record in records
    )


def force_envelope(value: np.ndarray) -> np.ndarray:
    value = np.asarray(value, dtype=np.float32)
    if value.ndim >= 3:
        value = np.linalg.norm(value, axis=-1)
    if value.ndim == 2:
        value = np.max(value, axis=1)
    return value


def onset_samples(envelope: np.ndarray, fraction: float, gap: int = 18) -> list[int]:
    peak = float(np.max(envelope))
    if peak <= 0:
        return []
    active = np.flatnonzero(envelope >= peak * fraction)
    if not len(active):
        return []
    starts = [int(active[0])]
    starts.extend(int(value) for value, prior in zip(active[1:], active[:-1]) if value - prior > gap)
    return starts


def merge_physics_state(arrays: dict[str, np.ndarray], events: dict[str, Any]) -> dict[str, Any]:
    """Fill only missing labels from continuous force and velocity outputs."""
    derived: list[str] = []
    contact = aliases(arrays, "vehicle_contact_force", "side_contact_force")
    if contact is not None and not has_event(events, "yellow_side", "side_contact", "squeeze", "vehicle_contact"):
        envelope = force_envelope(contact)
        samples = onset_samples(envelope, 0.08, gap=20)
        for sample in samples[:4]:
            append_event(events, "vehicle_contact", sample, force_n=float(envelope[sample]), source="physics")
        if samples:
            derived.append("vehicle_contact")
        active = np.flatnonzero(envelope > float(np.max(envelope)) * 0.035)
        if len(active) and not has_event(events, "split", "separate", "diverge"):
            append_event(events, "split", min(2149, int(active[-1]) + 2), source="physics")
            derived.append("split")

    barrier = aliases(arrays, "barrier_force", "curb_force", "ramp_force")
    if barrier is not None and not has_event(events, "curb", "barrier", "ramp_impact"):
        envelope = force_envelope(barrier)
        samples = onset_samples(envelope, 0.06, gap=24)
        if samples:
            append_event(events, "curb", samples[0], force_n=float(envelope[samples[0]]), source="physics")
            derived.append("curb")

    body = aliases(arrays, "body_ground_force", "ground_force", "body_force")
    if body is not None:
        envelope = force_envelope(body)
        samples = onset_samples(envelope, 0.08, gap=28)
        if samples and not has_event(events, "ground_side", "side_land", "body_land", "side_impact"):
            append_event(events, "ground_side", samples[0], force_n=float(envelope[samples[0]]), source="physics")
            derived.append("ground_side")
        if len(samples) > 1 and not has_event(events, "ground_roof", "roof_impact", "roof_land"):
            append_event(events, "ground_roof", samples[1], force_n=float(envelope[samples[1]]), source="physics")
            derived.append("ground_roof")

    velocity = aliases(arrays, "lin_vel", "velocity", "vehicle_velocity")
    if velocity is not None and not has_event(events, "stop", "settled", "rest"):
        speed = np.linalg.norm(np.asarray(velocity)[:, 0, :2], axis=1)
        search_start = 1200
        candidates = np.flatnonzero((np.arange(len(speed)) >= search_start) & (speed < 1.0))
        for sample in candidates:
            if sample + 30 < len(speed) and np.all(speed[sample:sample + 30] < 1.0):
                append_event(events, "stop", int(sample), speed_mps=float(speed[sample]), source="physics")
                derived.append("stop")
                break
    return {"derived_labels": derived}


def resample(values: np.ndarray, length: int, scale: float = 1.0) -> np.ndarray:
    source = np.arange(len(values), dtype=np.float64) / PHYSICS_RATE
    target = np.arange(length, dtype=np.float64) / RATE / scale
    if values.ndim == 1:
        return np.interp(target, source, values, left=values[0], right=values[-1]).astype(np.float32)
    result = np.empty((length, *values.shape[1:]), dtype=np.float32)
    for index in np.ndindex(values.shape[1:]):
        result[(slice(None), *index)] = np.interp(
            target, source, values[(slice(None), *index)], left=values[0][index], right=values[-1][index]
        )
    return result


def normalise_signal(values: np.ndarray) -> np.ndarray:
    peak = float(np.percentile(np.abs(values), 99.7))
    return np.clip(values / max(peak, 1.0e-7), 0.0, 1.6).astype(np.float32)


def engine_tone(speed: np.ndarray, car: int, scale: float) -> np.ndarray:
    """Synthesize a restrained, vehicle-specific combustion and driveline bed."""
    # Gear selection is deterministic and continuous at shift points. The
    # harmonic families differ enough that the three cars remain identifiable.
    ratios = ((4.1, 2.7, 1.9, 1.42, 1.10), (3.7, 2.45, 1.72, 1.29, 1.0), (4.4, 2.9, 2.0, 1.48, 1.12))[car]
    cylinders = (8, 10, 8)[car]
    wheel_rpm = speed / (2.0 * np.pi * (0.39, 0.34, 0.35)[car]) * 60.0
    thresholds = (11.0, 19.0, 27.0, 36.0)
    gear = np.zeros(len(speed), dtype=np.int8)
    for threshold in thresholds:
        gear += speed > threshold
    ratio = np.take(np.asarray(ratios, dtype=np.float32), gear)
    rpm = np.clip(wheel_rpm * ratio * 3.25, 850.0, (6500.0, 7800.0, 7200.0)[car])
    firing_hz = rpm / 60.0 * cylinders / 2.0 / scale
    phase = np.cumsum(firing_hz, dtype=np.float64) * (2.0 * np.pi / RATE)
    tone = np.zeros(len(speed), dtype=np.float32)
    weights = ((1.0, 0.40, 0.21, 0.11), (1.0, 0.34, 0.18, 0.09), (1.0, 0.46, 0.25, 0.13))[car]
    for harmonic, weight in enumerate(weights, start=1):
        tone += np.sin(phase * harmonic + car * 0.71, dtype=np.float64).astype(np.float32) * weight
    throttle = np.clip(0.34 + np.gradient(speed) * RATE * 0.009 + speed / 58.0, 0.18, 1.0)
    return tone * throttle * (0.0085, 0.0105, 0.009)[car]


def load_physics() -> tuple[dict[str, np.ndarray], dict[str, Any], dict[str, Any]]:
    if not MOTION.exists():
        raise FileNotFoundError("physics/motion.npz is required")
    with np.load(MOTION) as packed:
        arrays = {name: packed[name] for name in packed.files}
    motion_digest = sha256(MOTION)
    events = json.loads(EVENTS.read_text(encoding="utf-8")) if EVENTS.exists() else {"events": []}
    if STRUCTURE_EVENTS.exists():
        structure = json.loads(STRUCTURE_EVENTS.read_text(encoding="utf-8"))
        source_digest = structure.get("source_motion_sha256")
        if source_digest and source_digest != motion_digest:
            raise AssertionError(f"structure/events.json was solved from a different motion input: {source_digest}")
        base_events = events.setdefault("events", [])
        extra_events = structure.get("events", structure)
        if isinstance(base_events, list) and isinstance(extra_events, list):
            base_events.extend(extra_events)
        if STRUCTURE_MANIFEST.exists():
            manifest = json.loads(STRUCTURE_MANIFEST.read_text(encoding="utf-8"))
            manifest_motion = manifest.get("inputs", {}).get("motion_sha256")
            manifest_dense = manifest.get("outputs", {}).get("dense_sha256")
            if manifest_motion and manifest_motion != motion_digest:
                raise AssertionError(f"structure/manifest.json was solved from a different motion input: {manifest_motion}")
            if STRUCTURE_STATE.exists() and manifest_dense and manifest_dense != sha256(STRUCTURE_STATE):
                raise AssertionError("structure/glass-120hz.npz does not match structure/manifest.json")
    elif STRUCTURE_MANIFEST.exists():
        # The structure pass records every shard's stable identity and first
        # release frame. Convert only the earliest real release into the sound
        # event interface, rather than guessing from the roof-impact label.
        structure = json.loads(STRUCTURE_MANIFEST.read_text(encoding="utf-8"))
        source_digest = structure.get("inputs", {}).get("motion_sha256")
        if source_digest and source_digest != motion_digest:
            raise AssertionError(f"structure/manifest.json was solved from a different motion input: {source_digest}")
        dense_digest = structure.get("outputs", {}).get("dense_sha256")
        if STRUCTURE_STATE.exists() and dense_digest and dense_digest != sha256(STRUCTURE_STATE):
            raise AssertionError("structure/glass-120hz.npz does not match structure/manifest.json")
        releases = [
            int(item["release_frame"])
            for item in structure.get("glass_shards", [])
            if int(item.get("release_frame", -1)) >= 0
        ]
        if releases:
            first = min(releases)
            events.setdefault("events", []).append(
                {"type": "glass", "sample": first, "time_s": first / PHYSICS_RATE}
            )
    pos = aliases(arrays, "pos", "vehicle_position", "positions")
    rot = aliases(arrays, "rot", "vehicle_rotation", "rotations")
    if pos is None or rot is None:
        raise AssertionError("motion.npz must contain pos and rot")
    if pos.shape != (2150, 3, 3) or rot.shape != (2150, 3, 3, 3):
        raise AssertionError((pos.shape, rot.shape))
    arrays["pos"] = pos
    arrays["rot"] = rot
    physics_summary = merge_physics_state(arrays, events)
    structure_summary = merge_structure_state(events)
    structure_summary.update(physics_summary)
    return arrays, events, structure_summary


def scalar_channel(arrays: dict[str, np.ndarray], names: tuple[str, ...], default: float = 0.0) -> np.ndarray:
    value = aliases(arrays, *names)
    if value is None:
        return np.full(2150, default, dtype=np.float32)
    value = np.asarray(value, dtype=np.float32)
    if value.ndim > 1:
        axes = tuple(range(1, value.ndim))
        value = np.linalg.norm(value, axis=axes) if value.shape[-1] in (2, 3) else np.sum(np.abs(value), axis=axes)
    if value.shape != (2150,):
        raise AssertionError((names, value.shape))
    return value


def modal_hit(
    target: np.ndarray,
    rng: np.random.Generator,
    time_s: float,
    amplitude: float,
    position: float,
    decay_s: float,
    frequencies: tuple[float, ...],
) -> None:
    first = round(time_s * RATE)
    length = min(round(max(decay_s * 5.0, 0.08) * RATE), len(target) - first)
    if length <= 0:
        return
    t = np.arange(length, dtype=np.float32) / RATE
    signal = np.zeros(length, dtype=np.float32)
    for index, frequency in enumerate(frequencies):
        signal += np.sin(2 * np.pi * frequency * t + index * 0.43) * np.exp(-t / (decay_s / (1 + index * 0.35))) / (1 + index * 0.5)
    signal += band_noise(rng, length, 130, 5400) * np.exp(-t / 0.018) * 0.045
    signal *= np.minimum(1.0, t / 0.0017) * amplitude
    target[first:first + length] += pan(signal, position)


def decode_recording(path: Path) -> np.ndarray:
    raw = sp.check_output(FFMPEG_READ + [
        "-i", str(path), "-map", "0:a:0", "-af", "highpass=f=34,lowpass=f=9200",
        "-f", "f32le", "-ar", str(RATE), "-ac", "1", "-",
    ])
    signal = np.frombuffer(raw, dtype="<f4").copy()
    signal -= float(np.mean(signal))
    peak = float(np.percentile(np.abs(signal), 99.8))
    return np.clip(signal / max(peak, 1.0e-7), -1.2, 1.2).astype(np.float32)


def recorded_hit(
    target: np.ndarray, clip: np.ndarray, time_s: float, gain: float,
    position: float, scale: float, stretch: float = 1.0,
) -> None:
    first = round(time_s * RATE)
    factor = stretch * (math.sqrt(scale) if scale > 1.0 else 1.0)
    length = max(2, round(len(clip) * factor))
    source = np.linspace(0.0, len(clip) - 1, length, dtype=np.float32)
    signal = np.interp(source, np.arange(len(clip), dtype=np.float32), clip).astype(np.float32)
    # Short attack and strong damping keep real object recordings from reading
    # as comic clangs when placed under a heavy vehicle impact.
    attack = min(length, round(0.004 * RATE * factor))
    release = min(length, round(0.12 * RATE * factor))
    signal[:attack] *= np.linspace(0.0, 1.0, attack, dtype=np.float32)
    signal[-release:] *= np.linspace(1.0, 0.0, release, dtype=np.float32)
    signal *= gain / math.sqrt(max(factor, 1.0))
    count = min(length, len(target) - first)
    if count > 0:
        target[first:first + count] += pan(signal[:count], position)


def event_time(events: dict[str, Any], *names: str) -> float | None:
    def value_time(value: Any) -> float | None:
        if isinstance(value, (float, int)):
            return float(value)
        if not isinstance(value, dict):
            return None
        for key in ("sample_120hz", "frame_120hz", "sample", "frame"):
            if key in value:
                return float(value[key]) / PHYSICS_RATE
        for key in ("time_s", "start_s", "at_s"):
            if key in value:
                return float(value[key])
        return None

    records = events.get("events", events)
    if isinstance(records, dict):
        for name in names:
            value = records.get(name)
            when = value_time(value)
            if when is not None:
                return when
    if isinstance(records, list):
        for record in records:
            label = str(record.get("name", record.get("type", ""))).lower()
            if any(name in label for name in names):
                when = value_time(record)
                if when is not None:
                    return when
    return None


def event_records(events: dict[str, Any], *names: str) -> list[tuple[float, dict[str, Any]]]:
    records = events.get("events", events)
    if not isinstance(records, list):
        return []
    found = []
    for record in records:
        label = str(record.get("name", record.get("type", ""))).lower()
        if not any(name in label for name in names):
            continue
        when = event_time({"events": [record]}, *names)
        if when is not None:
            found.append((when, record))
    return sorted(found, key=lambda item: item[0])


def action_sound(arrays: dict[str, np.ndarray], events: dict[str, Any], scale: float) -> tuple[np.ndarray, dict[str, Any]]:
    duration = SOURCE_SECONDS * scale
    length = round(duration * RATE)
    rng = np.random.default_rng(SEED + int(scale * 100))
    recordings = {name: decode_recording(path) for name, path in RECORDED.items()}
    time = np.arange(length, dtype=np.float32) / RATE
    source_time = time / scale
    # Only world X is required for stereo placement. Keeping the full 3-D state
    # at 4.3 million slow-motion samples would consume more than 150 MiB.
    pos_x = resample(np.asarray(arrays["pos"], dtype=np.float32)[:, :, 0], length, scale)
    velocity120 = aliases(arrays, "lin_vel", "velocity", "vehicle_velocity")
    if velocity120 is None:
        velocity120 = np.gradient(arrays["pos"], axis=0) * PHYSICS_RATE
    speed120 = np.linalg.norm(np.asarray(velocity120)[:, :, :2], axis=2)
    speed = resample(speed120.astype(np.float32), length, scale)
    compression120 = aliases(arrays, "wheel_compression", "suspension_compression", "tire_compression")
    if compression120 is None:
        compression120 = np.zeros((2150, 3, 4), dtype=np.float32)
    compression_mean120 = np.mean(np.asarray(compression120, dtype=np.float32), axis=2)
    compression = resample(compression_mean120, length, scale)
    tire_force120 = scalar_channel(arrays, ("tire_force", "wheel_normal_force", "suspension_force"))
    force_vector = aliases(arrays, "contact_force")
    contact_kind = aliases(arrays, "contact_kind")
    dominant_force = np.linalg.norm(force_vector[:, 0], axis=1) if force_vector is not None else np.zeros(2150)
    black_kind = contact_kind[:, 0] if contact_kind is not None else np.zeros(2150)
    barrier120 = aliases(arrays, "barrier_force", "barrier_impulse", "curb_impulse", "ramp_impulse")
    if barrier120 is None:
        barrier120 = dominant_force * np.isin(black_kind, (2, 3))
    body120 = aliases(arrays, "body_ground_force", "body_ground_impulse", "ground_impulse", "body_impulse")
    if body120 is None:
        body120 = dominant_force * np.isin(black_kind, (4, 5))
    contact120 = aliases(arrays, "vehicle_contact_force", "side_contact_force", "vehicle_contact_impulse", "side_contact_impulse")
    if contact120 is None:
        contact120 = np.zeros(2150, dtype=np.float32)
    scrape120 = aliases(arrays, "scrape_force", "roof_scrape_force", "sliding_force")
    if scrape120 is None:
        black_speed = np.linalg.norm(arrays["pos"][1:, 0, :2] - arrays["pos"][:-1, 0, :2], axis=1) * PHYSICS_RATE
        black_speed = np.r_[black_speed[0], black_speed]
        scrape120 = body120 * np.clip(black_speed / 20.0, 0.0, 1.5)
    barrier120 = np.asarray(barrier120, dtype=np.float32)
    body120 = np.asarray(body120, dtype=np.float32)
    contact120 = np.asarray(contact120, dtype=np.float32)
    scrape120 = np.asarray(scrape120, dtype=np.float32)
    if barrier120.ndim > 1:
        barrier120 = np.linalg.norm(barrier120, axis=tuple(range(1, barrier120.ndim)))
    if body120.ndim > 1:
        body120 = np.linalg.norm(body120, axis=tuple(range(1, body120.ndim)))
    if contact120.ndim > 1:
        contact120 = np.linalg.norm(contact120, axis=tuple(range(1, contact120.ndim)))
    if scrape120.ndim > 1:
        scrape120 = np.linalg.norm(scrape120, axis=tuple(range(1, scrape120.ndim)))
    tire_force = normalise_signal(resample(tire_force120, length, scale))
    barrier = normalise_signal(resample(barrier120, length, scale))
    body = normalise_signal(resample(body120, length, scale))
    contact = normalise_signal(resample(contact120, length, scale))
    scrape = normalise_signal(resample(scrape120, length, scale))

    # Three independent tyre/air beds. Their panning follows world-space X and
    # their level follows actual velocity and contact load.
    output = np.zeros((length, 2), dtype=np.float32)
    for car in range(3):
        low = band_noise(rng, length, 28 + 5 * car, 330 + 47 * car)
        wet = band_noise(rng, length, 420 + 80 * car, 3600 + 260 * car)
        air = band_noise(rng, length, 75 + 11 * car, 1250 + 170 * car)
        speed_gain = np.clip(speed[:, car] / 31.0, 0.0, 1.35)
        load = np.clip(compression[:, car] / 0.085, 0.0, 1.4)
        panning = np.clip(pos_x[:, car] / 7.0, -0.82, 0.82)
        tread = 0.78 + 0.22 * np.sin(2 * np.pi * (12.5 + car * 1.7) * source_time + car)
        mono = (
            0.019 * low
            + 0.017 * wet * tread * (0.45 + 0.55 * load)
            + 0.015 * air
            + engine_tone(speed[:, car], car, scale)
        ) * speed_gain
        output += pan(mono, panning)

    # Continuous structures are generated from actual impulses. Slow playback
    # uses a longer modal response but its level is not multiplied fivefold.
    metal = band_noise(rng, length, 64, 980) * smooth(contact, 0.004 * scale) * 0.14
    rubbing = band_noise(rng, length, 520, 5100) * smooth(contact + 0.55 * scrape, 0.003 * scale) * 0.075
    # Sliding loses high-frequency energy with the actual black-car speed.
    # This prevents a stationary overturned car from continuing to grind.
    slide_speed = np.clip(speed[:, 0] / 18.0, 0.0, 1.0)
    slide_decay = np.sqrt(slide_speed) * (0.22 + 0.78 * np.exp(-np.maximum(source_time - 10.1, 0.0) / 3.1))
    grinding = band_noise(rng, length, 95, 2550) * smooth(scrape, 0.008 * scale) * slide_decay * 0.13
    output += pan(metal + rubbing, np.clip((pos_x[:, 0] + pos_x[:, 1]) / 14.0, -0.7, 0.7))
    output += pan(grinding, np.clip(pos_x[:, 0] / 7.0, -0.75, 0.75))

    cage_state = aliases(arrays, "cage_edge_broken")
    if cage_state is not None:
        cage_break120 = np.maximum(
            0, np.diff(cage_state.astype(np.int8), axis=0, prepend=cage_state[:1])
        ).sum(axis=1).astype(np.float32)
        cage_break = normalise_signal(resample(cage_break120, length, scale))
        cage_stress = smooth(cage_break, 0.075 * scale)
        creak = band_noise(rng, length, 105, 1180) * cage_stress * 0.052
        output += pan(creak, np.clip(pos_x[:, 0] / 7.0, -0.72, 0.72))

    # Event times come from the physical event file. Peaks are never inferred
    # from a cut or written as fixed film-frame numbers.
    event_specs = [
        (("split", "separate", "diverge"), 0.065, 0.22, 0.08, (390, 670, 1170)),
        (("curb", "barrier", "ramp_impact"), 0.12, -0.25, 0.20, (61, 91, 142, 214)),
        (("bottom_edge_touch", "edge_touch"), 0.12, -0.12, 0.10, (118, 207, 371, 690)),
        (("ground_side", "side_land", "body_land", "side_impact"), 0.16, -0.10, 0.28, (48, 76, 119, 183)),
        (("ground_roof", "roof", "roof_impact", "roof_land", "invert"), 0.18, 0.05, 0.30, (43, 68, 104, 161)),
        (("stop", "slide_stop", "settled", "rest"), 0.10, 0.18, 0.12, (130, 233, 410)),
    ]
    selected: dict[str, Any] = {}
    side_events = event_records(events, "yellow_side", "side_contact", "squeeze", "vehicle_contact")
    if side_events:
        selected["yellow_side"] = [at for at, _ in side_events]
    for index, (at, _) in enumerate(side_events):
        modal_hit(
            output, rng, at * scale, 0.22 if index == 0 else 0.18, -0.15,
            0.17 * math.sqrt(scale), (82 + 7 * index, 127 + 11 * index, 194 + 13 * index, 289 + 17 * index),
        )
    for names, amplitude, position, decay, frequencies in event_specs:
        at = event_time(events, *names)
        if at is None:
            continue
        selected[names[0]] = at
        modal_hit(output, rng, at * scale, amplitude, position, decay * math.sqrt(scale), frequencies)
        if names[0] == "curb":
            recorded_hit(output, recordings["metal_short"], at * scale, 0.24, position, scale, 1.05)
        elif names[0] == "ground_side":
            recorded_hit(output, recordings["slam_heavy"], at * scale, 0.42, position, scale, 1.35)
            recorded_hit(output, recordings["metal_short"], (at + 0.018) * scale, 0.20, -0.30, scale, 1.15)
        elif names[0] == "ground_roof":
            recorded_hit(output, recordings["slam_heavy"], at * scale, 0.47, position, scale, 1.55)
            recorded_hit(output, recordings["metal_cold"], (at + 0.026) * scale, 0.16, 0.20, scale, 1.20)

    # Tempered panes first acquire delayed cracks, then release individual
    # pieces. Keep those two solver states acoustically separate.
    tempered_cracks = event_records(events, "side_window_crack")
    if tempered_cracks:
        selected["side_window_crack"] = [at for at, _ in tempered_cracks]
    for index, (at, record) in enumerate(tempered_cracks):
        source = str(record.get("source_component", ""))
        location = 0.38 if "right" in source else -0.38 if "left" in source else 0.0
        modal_hit(
            output, rng, at * scale, 0.012, location, 0.038 * math.sqrt(scale),
            (2280 + 59 * index, 4380 + 83 * index, 7860 + 101 * index),
        )

    # Glass energy is tied to the structure event time. Many tiny, decaying
    # events replace a single exaggerated shatter sample.
    glass_events = [
        item for item in event_records(events, "glass", "window_failure", "glass_piece_release", "windscreen")
        if "land" not in str(item[1].get("type", item[1].get("name", ""))).lower()
    ]
    if glass_events:
        selected["glass"] = [at for at, _ in glass_events]
    for event_index, (glass_at, record) in enumerate(glass_events):
        released = max(1, min(14, int(record.get("released_shards", record.get("released_pieces", 10)))))
        source = str(record.get("source_component", ""))
        glass_pan = 0.42 if "right" in source else -0.42 if "left" in source else 0.06
        for index in range(released):
            offset = index * (0.011 + 0.0017 * (index % 4))
            modal_hit(
                output, rng, (glass_at + offset) * scale,
                0.014 * math.exp(-index / 10.0),
                np.clip(glass_pan + 0.026 * (index - released / 2), -0.72, 0.72),
                0.045 * math.sqrt(scale),
                (
                    1180 + 83 * event_index + 29 * index,
                    2410 + 71 * event_index + 47 * index,
                    4160 + 59 * event_index + 31 * index,
                ),
            )
        if "failure" in str(record.get("type", "")):
            recorded_hit(
                output, recordings["glass_short" if event_index % 2 == 0 else "glass_tail"],
                glass_at * scale, 0.075, glass_pan, scale, 0.78,
            )

    # Laminated glass grows as a sequence of short cracks and adhesive-film
    # tears. It stays distinct from the harder, brighter side-window fragments.
    laminated = event_records(events, "laminated_crack")
    delamination = event_records(events, "laminated_delamination")
    if laminated:
        selected["laminated_crack"] = [at for at, _ in laminated]
    if delamination:
        selected["laminated_delamination"] = [at for at, _ in delamination]
    for index, (at, record) in enumerate(laminated):
        strength = np.clip(float(record.get("energy", 0.1)) * 0.025, 0.005, 0.022)
        modal_hit(
            output, rng, at * scale, strength, -0.08 + 0.16 * (index % 2),
            0.028 * math.sqrt(scale),
            (1760 + 31 * index, 3180 + 43 * index, 5840 + 71 * index),
        )
    for index, (at, _) in enumerate(delamination):
        modal_hit(
            output, rng, at * scale, 0.022, -0.10 + 0.20 * (index % 2),
            0.16 * math.sqrt(scale), (185, 337, 610, 1020),
        )

    component_events = event_records(events, "component_detach")
    if component_events:
        selected["component_detach"] = [at for at, _ in component_events]
    for index, (at, record) in enumerate(component_events):
        source = str(record.get("source_component", ""))
        location = 0.30 if "right" in source else -0.30 if "left" in source else 0.0
        modal_hit(
            output, rng, at * scale, 0.030, location, 0.065 * math.sqrt(scale),
            (310 + 23 * index, 690 + 37 * index, 1310 + 43 * index),
        )

    cage_events = event_records(events, "cage_edge_break")
    if cage_events:
        selected["cage_edge_break"] = [at for at, _ in cage_events]
    for index, (at, record) in enumerate(cage_events):
        broken = max(1, int(record.get("broken_edges", 1)))
        modal_hit(
            output, rng, at * scale, min(0.048, 0.010 + broken * 0.002), -0.12,
            0.24 * math.sqrt(scale),
            (126 + 7 * index, 244 + 11 * index, 470 + 17 * index, 880 + 23 * index),
        )

    # Progressive body-in-white failure.  Roof collapse carries a short low
    # flex mode; door-frame yielding adds colder, narrower metal releases.
    for label, frequencies, level, location in (
        ("roof_yield", (54, 79, 121, 188, 307), 0.060, 0.02),
        ("door_frame_yield", (176, 331, 612, 1090, 1870), 0.038, -0.18),
    ):
        records = event_records(events, label)
        if records:
            selected[label] = [at for at, _ in records]
        for index, (at, record) in enumerate(records):
            work = max(0.0, float(record.get("plastic_work", 0.0)))
            strength = level * np.clip(0.55 + 3.0 * math.sqrt(work), 0.55, 1.35)
            hit_position = location + 0.08 * ((index % 3) - 1)
            modal_hit(output, rng, at * scale, strength * 0.28, hit_position,
                      (0.13 if label == "roof_yield" else 0.07) * math.sqrt(scale), frequencies)
            recorded_hit(
                output, recordings["metal_cold" if label == "door_frame_yield" else "slam_heavy"],
                at * scale, strength * (2.8 if label == "roof_yield" else 2.1),
                hit_position, scale, 1.25 if label == "roof_yield" else 0.88,
            )

    # Tempered fragments arrive in physically derived six-frame landing bins.
    # Each bin fans into many quiet, bright grains with small stereo spread.
    landings = event_records(events, "glass_piece_land")
    if landings:
        selected["glass_piece_land"] = [at for at, _ in landings]
    for event_index, (at, record) in enumerate(landings):
        total = max(1, int(record.get("landed_shards", 1)))
        grains = min(18, max(4, round(math.sqrt(total) * 1.45)))
        for grain in range(grains):
            jitter = (grain / max(1, grains - 1)) * 0.045 + rng.uniform(0.0, 0.007)
            modal_hit(
                output, rng, (at + jitter) * scale,
                min(0.013, 0.0027 + total * 0.000034) * math.exp(-grain / 23.0),
                np.clip(-0.42 + 0.84 * grain / max(1, grains - 1), -0.68, 0.68),
                0.026 * math.sqrt(scale),
                (1850 + 37 * event_index + 41 * grain, 3760 + 53 * grain, 6940 + 71 * grain),
            )

    # Ensure a physical impulse is audible even when the event file uses an
    # unfamiliar label. This does not invent timing and is fully data-driven.
    for name, signal, amplitude, frequencies, explicit_events in (
        ("barrier_peak", barrier, 0.30, (58, 93, 147, 229), ("curb",)),
        ("body_peak", body, 0.36, (46, 72, 113, 174), ("ground_side", "ground_roof")),
    ):
        if not any(label in selected for label in explicit_events) and float(np.max(signal)) > 0.15:
            index = int(np.argmax(signal))
            at = index / RATE
            selected[name] = at / scale
            modal_hit(output, rng, at, amplitude, -0.15, 0.34 * math.sqrt(scale), frequencies)

    # Fade safely at the edit boundaries. Preserve dynamics while guaranteeing
    # headroom for the existing score and dialogue.
    edge = round(0.12 * RATE)
    output[:edge] *= np.linspace(0.0, 1.0, edge, dtype=np.float32)[:, None]
    output[-edge:] *= np.linspace(1.0, 0.0, edge, dtype=np.float32)[:, None]
    peak = float(np.max(np.abs(output)))
    if peak > 0.69:
        output *= 0.69 / peak
    metrics = {
        "duration_s": duration,
        "scale": scale,
        "events": selected,
        "peak_linear": float(np.max(np.abs(output))),
        "physics_arrays": sorted(arrays),
        "source_speed_mps": [float(np.min(speed120)), float(np.max(speed120))],
        "max_compression_m": float(np.max(compression120)),
    }
    return output, metrics


def write_f32(path: Path, values: np.ndarray) -> None:
    values.astype("<f4").tofile(path)


def decode_audio(path: Path, start: float, duration: float) -> np.ndarray:
    raw = sp.check_output(FFMPEG_READ + [
        "-ss", f"{start:.9f}", "-t", f"{duration:.9f}", "-i", str(path),
        "-map", "0:a:0", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-",
    ])
    values = np.frombuffer(raw, dtype="<f4")
    return values[: values.size // 2 * 2].reshape(-1, 2).copy()


def dialogue_mask() -> np.ndarray:
    length = round(SOURCE_SECONDS * RATE)
    mask = np.zeros(length, dtype=np.float32)
    with CAPTIONS.open(newline="", encoding="utf-8-sig") as source:
        for row in csv.DictReader(source, delimiter="\t"):
            begin = float(row["start"]) - ABSOLUTE_START
            end = float(row["end"]) - ABSOLUTE_START
            if end <= 0 or begin >= SOURCE_SECONDS:
                continue
            lo = max(0, round(begin * RATE))
            hi = min(length, round(end * RATE))
            mask[lo:hi] = 1.0
    return smooth(mask, 0.075)


def main() -> None:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    for required in (MOTION, BASE, CLEAN_DIALOGUE, CLEAN_VOICE_SPACE, CLEAN_MUSIC, CAPTIONS, *RECORDED.values()):
        if not required.exists():
            raise FileNotFoundError(required)
    arrays, events, structure_summary = load_physics()
    normal, normal_metrics = action_sound(arrays, events, 1.0)
    slow, slow_metrics = action_sound(arrays, events, SLOW_FACTOR)

    # Rebuild the local programme from independent stems. No sample of V12's
    # action effects is retained away from the two short edit crossfades. This
    # prevents a stale collision from sounding under the new physical event.
    base = decode_audio(BASE, ABSOLUTE_START, SOURCE_SECONDS)
    dialogue = decode_audio(CLEAN_DIALOGUE, ABSOLUTE_START, SOURCE_SECONDS)
    voice_space = decode_audio(CLEAN_VOICE_SPACE, ABSOLUTE_START, SOURCE_SECONDS)
    music = decode_audio(CLEAN_MUSIC, ABSOLUTE_START, SOURCE_SECONDS)
    expected = round(SOURCE_SECONDS * RATE)
    stems = {"base": base, "dialogue": dialogue, "voice_space": voice_space, "music": music}
    for name, stem in stems.items():
        if len(stem) < expected:
            stems[name] = np.pad(stem, ((0, expected - len(stem)), (0, 0)))
        stems[name] = stems[name][:expected]
    base, dialogue, voice_space, music = (stems[name] for name in ("base", "dialogue", "voice_space", "music"))
    mask = dialogue_mask()[:, None]
    clean_bed = music * (1.0 - 0.50 * mask) + dialogue * (10.0 ** (2.0 / 20.0)) + voice_space
    clean_bed += normal * (1.0 - 0.26 * mask)

    # Crossfade against the previous programme only at the splice boundaries.
    # Those 180 ms windows precede/follow every new collision event.
    crossfade_samples = round(0.18 * RATE)
    old_gain = np.zeros(expected, dtype=np.float32)
    old_gain[:crossfade_samples] = np.linspace(1.0, 0.0, crossfade_samples, dtype=np.float32)
    old_gain[-crossfade_samples:] = np.linspace(0.0, 1.0, crossfade_samples, dtype=np.float32)
    programme_action = base * old_gain[:, None] + clean_bed * (1.0 - old_gain[:, None])
    peak = float(np.max(np.abs(programme_action)))
    if peak > 0.82:
        programme_action *= 0.82 / peak

    normal_raw = SCRATCH / "normal.f32"
    slow_raw = SCRATCH / "slow.f32"
    action_raw = SCRATCH / "programme-action.f32"
    write_f32(normal_raw, normal)
    write_f32(slow_raw, slow)
    write_f32(action_raw, programme_action)
    run(FFMPEG + [
        "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", str(action_raw),
        "-c:a", "flac", str(HERE / "action.flac"),
    ])
    run(FFMPEG + [
        "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", str(slow_raw),
        "-af", "alimiter=limit=0.82:attack=5:release=80",
        "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(HERE / "slow.m4a"),
    ])

    # Splice by exact sample clock. The generated action already fades to zero
    # at both boundaries, so concatenation preserves all 14,400,000 samples.
    action_end = ABSOLUTE_START + SOURCE_SECONDS
    graph = (
        f"[0:a]atrim=start_sample=0:end_sample={round(ABSOLUTE_START * RATE)},asetpts=PTS-STARTPTS[p];"
        f"[0:a]atrim=start_sample={round(action_end * RATE)}:end_sample={300 * RATE},asetpts=PTS-STARTPTS[q];"
        f"[p][1:a][q]concat=n=3:v=0:a=1,atrim=end_sample={300 * RATE},apad=whole_len={300 * RATE}[a]"
    )
    run(FFMPEG + [
        "-i", str(BASE), "-i", str(HERE / "action.flac"),
        "-filter_complex", graph, "-map", "[a]", "-c:a", "aac", "-b:a", "256k",
        "-movflags", "+faststart", str(HERE / "program.m4a"),
    ])

    report = {
        "schema": "keel-v15-120hz-sound-build-v2",
        "seed": SEED,
        "rate": RATE,
        "source_frames": SOURCE_FRAMES,
        "source_seconds": SOURCE_SECONDS,
        "absolute_start_s": ABSOLUTE_START,
        "slow_factor": SLOW_FACTOR,
        "inputs": {
            str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path): {
                "sha256": sha256(path), "bytes": path.stat().st_size
            }
            for path in (
                MOTION, *([EVENTS] if EVENTS.exists() else []), BASE, CLEAN_DIALOGUE, CLEAN_VOICE_SPACE, CLEAN_MUSIC, CAPTIONS,
                *([STRUCTURE_EVENTS] if STRUCTURE_EVENTS.exists() else []),
                *([STRUCTURE_MANIFEST] if not STRUCTURE_EVENTS.exists() and STRUCTURE_MANIFEST.exists() else []),
                *([STRUCTURE_STATE] if STRUCTURE_STATE.exists() else []),
                *RECORDED.values(),
            )
        },
        "structure_state": structure_summary,
        "programme_bed": {
            "old_action_mix_retained_fraction": 0.0,
            "boundary_crossfade_s": crossfade_samples / RATE,
            "dialogue_gain_db": 2.0,
            "music_dialogue_duck_db": round(20 * math.log10(0.5), 3),
        },
        "normal": normal_metrics,
        "slow": slow_metrics,
        "outputs": {name: {"sha256": sha256(HERE / name), "bytes": (HERE / name).stat().st_size} for name in ("action.flac", "program.m4a", "slow.m4a")},
    }
    (HERE / "build.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
