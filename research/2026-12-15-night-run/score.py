#!/usr/bin/env python3
"""Render the original score and vehicle sound design for ``night-run``.

The renderer is deliberately self contained.  It uses the shared ``motion``
timeline when available and falls back to the documented edit beats while the
picture simulation is being built.  Every sound is procedural.  No sample,
recording, film score, or generative-audio asset is read by this program.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import re
import subprocess
import sys
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np
from scipy.signal import butter, sosfilt

HERE = Path(__file__).resolve().parent
OUTPUTS = HERE / "outputs"
LOG = HERE / "logs" / "sound.json"
MOTION_PATH = HERE / "motion.py"
RATE = 48_000
DURATION = 60.0
FRAMES = round(RATE * DURATION)
CONTROL_RATE = 200
SEED = 26121560

# These are also the edit's fallback beats.  ``load_motion`` replaces matching
# entries when motion.events exposes a usable event name and timestamp.
DEFAULT_EVENTS = {
    "first_close_start": 9.8,
    "first_close_end": 12.6,
    "second_close_start": 32.6,
    "second_close_end": 36.4,
    "second_bend": 48.0,
    "steer": 49.0,
    "hard_brake": 50.1,
    "slide_start": 50.8,
    "slide_end": 52.2,
    "first_impact": 52.25,
    "second_impact": 54.15,
    "escape": 56.0,
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    if edge1 <= edge0:
        return (x >= edge1).astype(np.float32)
    u = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return (u * u * (3.0 - 2.0 * u)).astype(np.float32)


def window(t: np.ndarray, start: float, end: float, fade: float = 0.15) -> np.ndarray:
    return smoothstep(start, start + fade, t) * (1.0 - smoothstep(end - fade, end, t))


def gaussian(t: np.ndarray, centre: float, width: float) -> np.ndarray:
    return np.exp(-0.5 * np.square((t - centre) / width)).astype(np.float32)


def band_noise(
    rng: np.random.Generator,
    length: int,
    low: float,
    high: float,
    order: int = 3,
) -> np.ndarray:
    padding = 2048
    source = rng.normal(size=length + padding).astype(np.float32)
    sos = butter(order, (low, high), btype="bandpass", fs=RATE, output="sos")
    out = sosfilt(sos, source)[padding:].astype(np.float32)
    rms = float(np.sqrt(np.mean(np.square(out), dtype=np.float64)))
    return out / max(rms, 1e-9)


def low_noise(
    rng: np.random.Generator, length: int, cutoff: float, order: int = 3
) -> np.ndarray:
    padding = 2048
    source = rng.normal(size=length + padding).astype(np.float32)
    sos = butter(order, cutoff, btype="lowpass", fs=RATE, output="sos")
    out = sosfilt(sos, source)[padding:].astype(np.float32)
    rms = float(np.sqrt(np.mean(np.square(out), dtype=np.float64)))
    return out / max(rms, 1e-9)


def add_pan(
    target: np.ndarray,
    mono: np.ndarray,
    pan: float | np.ndarray,
    gain: float | np.ndarray = 1.0,
) -> None:
    position = np.clip(np.asarray(pan, dtype=np.float32), -1.0, 1.0)
    angle = (position + 1.0) * (math.pi / 4.0)
    scaled = mono * gain
    target[:, 0] += scaled * np.cos(angle)
    target[:, 1] += scaled * np.sin(angle)


def add_event_pan(
    target: np.ndarray,
    mono: np.ndarray,
    start: int,
    pan_start: float,
    pan_end: float | None = None,
    gain: float = 1.0,
) -> None:
    if start >= len(target) or start + len(mono) <= 0:
        return
    source_start = max(0, -start)
    target_start = max(0, start)
    amount = min(len(mono) - source_start, len(target) - target_start)
    if amount <= 0:
        return
    p1 = pan_start if pan_end is None else pan_end
    pan = np.linspace(pan_start, p1, amount, dtype=np.float32)
    angle = (pan + 1.0) * (math.pi / 4.0)
    signal = mono[source_start : source_start + amount] * gain
    target[target_start : target_start + amount, 0] += signal * np.cos(angle)
    target[target_start : target_start + amount, 1] += signal * np.sin(angle)


def phase_from_frequency(frequency: np.ndarray) -> np.ndarray:
    return (2.0 * math.pi * np.cumsum(frequency, dtype=np.float64) / RATE).astype(
        np.float32
    )


def fallback_motion(control_t: np.ndarray) -> dict[str, dict[str, np.ndarray]]:
    """Plausible provisional motion, used only before motion.py is available."""

    def speed_curve(points: list[tuple[float, float]]) -> np.ndarray:
        return np.interp(control_t, *zip(*points)).astype(np.float32)

    red_speed = speed_curve(
        [(0, 12), (10, 25), (30, 34), (48, 31), (50.1, 30), (51.1, 18),
         (52.5, 14), (54.3, 17), (56, 22), (60, 38)]
    )
    black_speed = speed_curve(
        [(0, 9), (10, 28), (30, 36), (48, 34), (52.25, 27), (54.15, 15),
         (55.5, 2), (60, 0)]
    )
    silver_speed = speed_curve(
        [(0, 14), (20, 25), (40, 29), (52, 25), (54.15, 17), (56, 8), (60, 6)]
    )

    result: dict[str, dict[str, np.ndarray]] = {}
    for name, speed, dbase in (
        ("red", red_speed, 0.15),
        ("black", black_speed, 2.9),
        ("silver", silver_speed, -3.1),
    ):
        dt = 1.0 / CONTROL_RATE
        s = np.cumsum(speed, dtype=np.float64).astype(np.float32) * dt
        d = np.full_like(control_t, dbase, dtype=np.float32)
        brake = np.zeros_like(control_t, dtype=np.float32)
        if name == "red":
            d += 0.8 * gaussian(control_t, 51.5, 0.75)
            brake = smoothstep(50.05, 50.18, control_t) * (
                1.0 - smoothstep(51.7, 52.35, control_t)
            )
        elif name == "black":
            d -= 2.3 * gaussian(control_t, 11.3, 0.85)
            d -= 2.0 * gaussian(control_t, 34.5, 1.1)
            d -= 1.8 * gaussian(control_t, 52.35, 0.35)
            brake = smoothstep(53.7, 54.1, control_t)
        else:
            brake = smoothstep(54.0, 54.35, control_t)
        result[name] = {"speed": speed, "s": s, "d": d, "brake": brake}
    return result


def event_time(value: Any, *, end: bool = False) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, dict):
        keys = ("t1", "end", "end_seconds") if end else (
            "t0", "time", "t", "seconds", "time_seconds", "start", "start_seconds"
        )
        for key in keys:
            if key in value and isinstance(value[key], (int, float)):
                return float(value[key])
    return None


def load_motion() -> tuple[dict[str, dict[str, np.ndarray]], dict[str, float], dict[str, Any]]:
    control_t = np.arange(round(DURATION * CONTROL_RATE) + 1, dtype=np.float64) / CONTROL_RATE
    events = dict(DEFAULT_EVENTS)
    provenance: dict[str, Any] = {"mode": "documented fallback timeline"}
    if not MOTION_PATH.exists():
        return fallback_motion(control_t), events, provenance

    spec = importlib.util.spec_from_file_location("night_run_motion", MOTION_PATH)
    if spec is None or spec.loader is None:
        return fallback_motion(control_t), events, provenance
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    if not hasattr(module, "at"):
        return fallback_motion(control_t), events, provenance

    aliases = {
        "first_close_start": (("first_close_start", "first_squeeze_start", "close_1_start", "near_pass_1"), False),
        "first_close_end": (("first_close_end", "first_squeeze_end", "close_1_end", "near_pass_1"), True),
        "second_close_start": (("second_close_start", "second_squeeze_start", "close_2_start", "near_pass_2"), False),
        "second_close_end": (("second_close_end", "second_squeeze_end", "close_2_end", "near_pass_2"), True),
        "second_bend": (("second_bend", "bend_2", "enter_second_bend"), False),
        "steer": (("steer", "turn_in", "steering"), False),
        "hard_brake": (("hard_brake", "brake", "red_brake"), False),
        "slide_start": (("slide_start", "drift_start", "yaw_start"), False),
        "slide_end": (("slide_end", "drift_end", "yaw_end"), True),
        "first_impact": (("first_impact", "impact_1", "black_hits_red", "red_black_impact"), False),
        "second_impact": (("second_impact", "impact_2", "black_hits_silver", "black_silver_impact"), False),
        "escape": (("escape", "red_escape", "recovery"), False),
    }
    raw_events = getattr(module, "events", {})
    items: list[tuple[str, Any]] = []
    if isinstance(raw_events, dict):
        items = [(str(k), v) for k, v in raw_events.items()]
    elif isinstance(raw_events, (list, tuple)):
        for item in raw_events:
            if isinstance(item, dict):
                label = item.get("id", item.get("name", item.get("event", item.get("type", ""))))
                items.append((str(label), item))
    normalised = {re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_"): value for name, value in items}
    for destination, (names, use_end) in aliases.items():
        for name in names:
            if name in normalised:
                found = event_time(normalised[name], end=use_end)
                if found is not None and 0.0 <= found <= DURATION:
                    events[destination] = found
                    break

    rows: list[dict[str, Any]] = [module.at(float(x)) for x in control_t]
    fallback = fallback_motion(control_t)
    sampled: dict[str, dict[str, np.ndarray]] = {}
    for car in ("red", "black", "silver"):
        sampled[car] = {}
        for key in ("speed", "s", "d", "brake"):
            values: list[float] = []
            for index, row in enumerate(rows):
                state = row.get(car, {}) if isinstance(row, dict) else {}
                value = state.get(key) if isinstance(state, dict) else None
                if not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                    value = fallback[car][key][index]
                values.append(float(value))
            sampled[car][key] = np.asarray(values, dtype=np.float32)
    provenance = {
        "mode": "motion.py sampled at 200 Hz",
        "path": str(MOTION_PATH.resolve()),
        "sha256": sha256(MOTION_PATH),
        "raw_event_container": type(raw_events).__name__,
    }
    return sampled, events, provenance


def expand_motion(control: dict[str, np.ndarray], audio_t: np.ndarray) -> dict[str, np.ndarray]:
    control_t = np.arange(len(control["speed"]), dtype=np.float64) / CONTROL_RATE
    return {
        key: np.interp(audio_t, control_t, values).astype(np.float32)
        for key, values in control.items()
    }


def engine_sound(
    rng: np.random.Generator,
    speed: np.ndarray,
    brake: np.ndarray,
    architecture: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return engine mono, RPM, and inferred gear from longitudinal speed."""
    specs = {
        "red": (0.335, 3.62, (3.05, 2.15, 1.57, 1.23, 1.00, 0.84), (8, 14, 20, 28, 38), 4.0),
        "black": (0.36, 3.43, (3.20, 2.18, 1.62, 1.26, 1.00, 0.82), (8, 14, 20, 28, 38), 4.0),
        "silver": (0.33, 3.18, (3.55, 2.24, 1.52, 1.16, 0.91, 0.74), (6, 10, 16, 24, 34), 3.0),
    }
    radius, final_drive, ratios, thresholds, fire_per_rev = specs[architecture]
    gear = np.digitize(speed, thresholds).astype(np.int16)
    ratio = np.take(np.asarray(ratios, dtype=np.float32), gear)
    raw_rpm = np.maximum(850.0, speed / (2.0 * math.pi * radius) * 60.0 * final_drive * ratio)
    # A damped crank response avoids digital pitch steps at automatic shifts.
    rpm = np.empty_like(raw_rpm, dtype=np.float32)
    rpm[0] = raw_rpm[0]
    coefficient = 1.0 - math.exp(-1.0 / (RATE * 0.075))
    for start in range(1, len(rpm), 24000):
        end = min(len(rpm), start + 24000)
        for i in range(start, end):
            rpm[i] = rpm[i - 1] + coefficient * (raw_rpm[i] - rpm[i - 1])
    crank = phase_from_frequency(rpm / 60.0)
    firing_phase = fire_per_rev * crank
    harmonic_gains = (1.0, 0.48, 0.28, 0.17, 0.11, 0.07, 0.045)
    tone = np.zeros_like(speed, dtype=np.float32)
    offsets = (0.0, 0.23, -0.19, 0.34, -0.27, 0.11, -0.41)
    for harmonic, (gain, offset) in enumerate(zip(harmonic_gains, offsets), start=1):
        tone += gain * np.sin(harmonic * firing_phase + offset)
    tone /= sum(harmonic_gains)
    if architecture != "silver":
        tone += 0.075 * np.sin(crank + 0.55) + 0.038 * np.sin(2.0 * crank - 0.2)
    acceleration = np.gradient(speed) * RATE
    load = np.clip(0.44 + acceleration / 13.0 - 0.42 * brake, 0.18, 1.0)
    intake = band_noise(rng, len(speed), 100.0, 1800.0)
    exhaust = band_noise(rng, len(speed), 38.0, 720.0)
    gate = 0.36 + 0.64 * np.square(np.clip(tone + 0.22, -1.0, 1.0))
    mono = 0.13 * (0.45 + 0.55 * load) * tone
    mono += 0.018 * load * intake * gate
    mono += 0.025 * (0.5 + 0.5 * load) * exhaust * gate
    mono += 0.005 * np.sin(2.0 * firing_phase + 0.7) * np.clip(rpm / 6000.0, 0.0, 1.0)
    # Brief driveline unload on each upshift.
    gear_delta = np.diff(gear, prepend=gear[0])
    changes = np.flatnonzero(gear_delta > 0)
    shift_gain = np.ones_like(speed, dtype=np.float32)
    for change in changes:
        end = min(len(speed), change + round(0.105 * RATE))
        phase = np.linspace(0.0, math.pi, end - change, dtype=np.float32)
        shift_gain[change:end] *= 1.0 - 0.48 * np.sin(phase)
    # Automatic downshifts carry a restrained rev-match rather than a game-like
    # exhaust bang.  The actual RPM trajectory still comes from road speed.
    for change in np.flatnonzero(gear_delta < 0):
        end = min(len(speed), change + round(0.14 * RATE))
        phase = np.linspace(0.0, math.pi, end - change, dtype=np.float32)
        shift_gain[change:end] *= 1.0 + 0.13 * np.sin(phase)
    return (mono * shift_gain).astype(np.float32), rpm, gear


def add_close_pass(
    bus: np.ndarray,
    rng: np.random.Generator,
    start: float,
    end: float,
    pan_start: float,
    pan_end: float,
    strength: float,
) -> None:
    duration = max(0.4, end - start + 0.9)
    n = round(duration * RATE)
    local_t = np.arange(n, dtype=np.float32) / RATE
    centre = duration * 0.5
    envelope = np.exp(-0.5 * np.square((local_t - centre) / (duration * 0.23))).astype(np.float32)
    body = band_noise(rng, n, 48.0, 1300.0)
    air = band_noise(rng, n, 320.0, 8500.0)
    pressure = low_noise(rng, n, 105.0)
    mono = envelope * (0.035 * body + 0.017 * air + 0.024 * pressure)
    add_event_pan(bus, mono, round((start - 0.45) * RATE), pan_start, pan_end, strength)


def add_slide(
    bus: np.ndarray,
    rng: np.random.Generator,
    start: float,
    end: float,
    pan_start: float,
    pan_end: float,
    strength: float,
) -> None:
    n = max(1, round((end - start) * RATE))
    local_t = np.arange(n, dtype=np.float32) / RATE
    attack = smoothstep(0.0, 0.16, local_t)
    release = 1.0 - smoothstep(max(0.0, end - start - 0.32), end - start, local_t)
    chatter = 0.78 + 0.22 * np.sin(2.0 * math.pi * (8.2 * local_t + 0.9 * np.sin(2.1 * local_t)))
    scrub = band_noise(rng, n, 240.0, 5200.0)
    contact = band_noise(rng, n, 65.0, 540.0)
    resonance = np.sin(2.0 * math.pi * (540.0 * local_t + 42.0 * local_t * local_t))
    mono = attack * release * chatter * (0.043 * scrub + 0.031 * contact + 0.008 * resonance)
    add_event_pan(bus, mono.astype(np.float32), round(start * RATE), pan_start, pan_end, strength)


def impact_signal(
    rng: np.random.Generator,
    duration: float,
    severity: float,
    mode_scale: float,
) -> np.ndarray:
    n = round(duration * RATE)
    t = np.arange(n, dtype=np.float32) / RATE
    signal = np.zeros(n, dtype=np.float32)
    # A broadband body hit plus many inharmonic panel modes prevents a single
    # cartoonish clang from dominating the impact.
    slam = band_noise(rng, n, 32.0, 2200.0)
    signal += 0.21 * severity * slam * np.exp(-t * 25.0)
    signal += 0.13 * severity * low_noise(rng, n, 105.0) * np.exp(-t * 10.5)
    modes = (74, 111, 157, 229, 337, 461, 683, 947, 1370, 1960)
    for index, frequency in enumerate(modes):
        decay = 4.6 + index * 1.12
        amplitude = 0.065 * severity / math.pow(index + 1.0, 0.34)
        phase = rng.uniform(-math.pi, math.pi)
        signal += amplitude * np.sin(2.0 * math.pi * frequency * mode_scale * t + phase) * np.exp(-decay * t)
    return np.tanh(signal * 1.08).astype(np.float32)


def add_debris(
    bus: np.ndarray,
    rng: np.random.Generator,
    when: float,
    pan: float,
    severity: float,
) -> None:
    # Metal pieces bounce with irregular spacing and pitch.
    for delay in (0.17, 0.31, 0.49, 0.78, 1.14, 1.56):
        duration = 0.16 + rng.uniform(0.02, 0.18)
        n = round(duration * RATE)
        t = np.arange(n, dtype=np.float32) / RATE
        f0 = rng.uniform(620.0, 2100.0)
        ring = np.sin(2.0 * math.pi * f0 * t + rng.uniform(-math.pi, math.pi))
        ring += 0.42 * np.sin(2.0 * math.pi * f0 * 1.73 * t)
        hit = band_noise(rng, n, 800.0, 9500.0) * np.exp(-t * 55.0)
        mono = severity * (0.021 * ring * np.exp(-t * rng.uniform(12.0, 27.0)) + 0.014 * hit)
        add_event_pan(bus, mono.astype(np.float32), round((when + delay) * RATE), pan + rng.uniform(-0.18, 0.18))
    # Tempered glass is a dense shower of tiny, non-tonal attacks.
    for _ in range(34):
        delay = rng.uniform(0.06, 1.35)
        duration = rng.uniform(0.012, 0.055)
        n = round(duration * RATE)
        t = np.arange(n, dtype=np.float32) / RATE
        tick = band_noise(rng, n, 2300.0, 14_000.0) * np.exp(-t * rng.uniform(70.0, 190.0))
        add_event_pan(
            bus,
            (0.0045 * severity * tick).astype(np.float32),
            round((when + delay) * RATE),
            pan + rng.uniform(-0.35, 0.35),
        )


def build_effects(
    rng: np.random.Generator,
    t: np.ndarray,
    motion: dict[str, dict[str, np.ndarray]],
    events: dict[str, float],
) -> tuple[np.ndarray, dict[str, Any]]:
    bus = np.zeros((FRAMES, 2), dtype=np.float32)
    engine_bus = np.zeros_like(bus)
    diagnostics: dict[str, Any] = {"vehicles": {}}

    # Wet night ambience remains quieter than the vehicles.  Low urban room,
    # rain hiss, and sparse tyre spray establish scale without masking impacts.
    rain = band_noise(rng, FRAMES, 900.0, 13_500.0)
    city = band_noise(rng, FRAMES, 34.0, 420.0)
    gust = low_noise(rng, FRAMES, 1.7)
    ambience = rain * (0.0055 + 0.0018 * gust) + 0.0075 * city
    add_pan(bus, ambience.astype(np.float32), -0.05)

    scene_gain = {
        "red": np.full(FRAMES, 0.83, dtype=np.float32),
        "black": 0.20 + 0.67 * gaussian(t, 11.25, 1.45) + 0.62 * gaussian(t, 34.4, 1.8) + 0.70 * gaussian(t, 52.4, 1.0),
        "silver": 0.18 + 0.47 * gaussian(t, 54.2, 1.4),
    }
    pan = {
        "red": np.clip(0.05 + 0.10 * np.sin(0.13 * t), -0.25, 0.25),
        "black": np.clip(-0.72 + 0.95 * gaussian(t, 11.2, 1.0) + 1.15 * gaussian(t, 34.4, 1.3) + 0.45 * gaussian(t, 52.4, 0.8), -0.85, 0.75),
        "silver": np.clip(0.68 - 0.45 * gaussian(t, 54.2, 1.1), -0.5, 0.85),
    }

    for car in ("red", "black", "silver"):
        state = expand_motion(motion[car], t)
        engine, rpm, gear = engine_sound(rng, state["speed"], state["brake"], car)
        add_pan(engine_bus, engine, pan[car], scene_gain[car])

        wet = band_noise(rng, FRAMES, 170.0, 7200.0)
        patch = band_noise(rng, FRAMES, 52.0, 410.0)
        speed_law = np.power(np.clip(state["speed"] / 30.0, 0.05, 1.8), 1.24)
        spray = (0.0115 * wet + 0.0125 * patch) * speed_law * scene_gain[car]
        spray *= 1.0 + 0.58 * state["brake"]
        add_pan(bus, spray.astype(np.float32), pan[car])

        diagnostics["vehicles"][car] = {
            "speed_min_metres_per_second": round(float(np.min(state["speed"])), 3),
            "speed_max_metres_per_second": round(float(np.max(state["speed"])), 3),
            "rpm_min": round(float(np.min(rpm)), 1),
            "rpm_max": round(float(np.max(rpm)), 1),
            "gears_heard": sorted(int(x) + 1 for x in np.unique(gear)),
            "upshifts": int(np.count_nonzero(np.diff(gear) > 0)),
            "downshifts": int(np.count_nonzero(np.diff(gear) < 0)),
        }

    bus += engine_bus

    # Tunnel reflections are derived only from the procedural vehicle bus.
    tunnel_gate = window(t, 30.0, 48.2, 0.8)
    tunnel_source = np.mean(engine_bus, axis=1) * tunnel_gate
    tunnel_source = sosfilt(
        butter(2, (75.0, 4200.0), btype="bandpass", fs=RATE, output="sos"),
        tunnel_source,
    ).astype(np.float32)
    for delay_seconds, gain, reflection_pan in (
        (0.047, 0.18, -0.52),
        (0.089, 0.14, 0.55),
        (0.143, 0.095, -0.2),
        (0.227, 0.064, 0.32),
        (0.361, 0.039, -0.44),
    ):
        delay = round(delay_seconds * RATE)
        reflected = np.zeros(FRAMES, dtype=np.float32)
        reflected[delay:] = tunnel_source[:-delay]
        add_pan(bus, reflected, reflection_pan, gain)

    add_close_pass(
        bus, rng, events["first_close_start"], events["first_close_end"], -0.88, 0.32, 1.15
    )
    add_close_pass(
        bus, rng, events["second_close_start"], events["second_close_end"], -0.55, 0.78, 1.25
    )

    # Turn-in spray, hard braking, and the long lateral scrub are distinct.
    turn_spray = band_noise(rng, round(1.5 * RATE), 180.0, 6800.0)
    turn_env = np.sin(np.linspace(0.0, math.pi, len(turn_spray), dtype=np.float32)) ** 2
    add_event_pan(bus, 0.025 * turn_spray * turn_env, round(events["steer"] * RATE), 0.15, -0.30)
    brake_n = round(1.35 * RATE)
    brake_t = np.arange(brake_n, dtype=np.float32) / RATE
    brake_hiss = band_noise(rng, brake_n, 420.0, 7500.0)
    brake_body = band_noise(rng, brake_n, 75.0, 660.0)
    brake_env = smoothstep(0.0, 0.055, brake_t) * np.exp(-brake_t * 1.7)
    add_event_pan(
        bus,
        (0.043 * brake_hiss + 0.034 * brake_body) * brake_env,
        round(events["hard_brake"] * RATE),
        0.08,
        -0.22,
    )
    add_slide(
        bus,
        rng,
        events["slide_start"],
        max(events["slide_start"] + 0.2, events["first_impact"] + 0.38),
        -0.08,
        -0.64,
        1.12,
    )

    first = impact_signal(rng, 2.0, 1.0, 1.0)
    add_event_pan(bus, first, round(events["first_impact"] * RATE), -0.42, 0.10)
    add_debris(bus, rng, events["first_impact"], -0.25, 0.85)
    second = impact_signal(rng, 2.6, 1.18, 0.86)
    add_event_pan(bus, second, round(events["second_impact"] * RATE), 0.34, 0.76)
    add_debris(bus, rng, events["second_impact"], 0.56, 1.0)

    # Guardrail grind after the second collision.
    grind_n = round(1.55 * RATE)
    grind_t = np.arange(grind_n, dtype=np.float32) / RATE
    grind = band_noise(rng, grind_n, 210.0, 10_500.0)
    grind += 0.42 * band_noise(rng, grind_n, 55.0, 900.0)
    grind_env = smoothstep(0.0, 0.045, grind_t) * (1.0 - smoothstep(1.05, 1.55, grind_t))
    add_event_pan(bus, 0.043 * grind * grind_env, round((events["second_impact"] + 0.08) * RATE), 0.42, 0.91)

    # Red car pulls away while the wreck settles behind it.
    escape_whoosh = band_noise(rng, round(4.0 * RATE), 60.0, 2600.0)
    escape_t = np.arange(len(escape_whoosh), dtype=np.float32) / RATE
    escape_env = smoothstep(0.0, 0.5, escape_t) * (1.0 - smoothstep(3.0, 4.0, escape_t))
    add_event_pan(bus, 0.026 * escape_whoosh * escape_env, round(events["escape"] * RATE), -0.1, 0.72)

    # Safety shaping, not final loudness normalization.
    bus -= np.mean(bus, axis=0, keepdims=True)
    bus = (np.tanh(bus * 1.06) / math.tanh(1.06)).astype(np.float32)
    diagnostics["events_seconds"] = {key: round(value, 4) for key, value in events.items()}
    return bus, diagnostics


def midi_frequency(note: float) -> float:
    return 440.0 * math.pow(2.0, (note - 69.0) / 12.0)


def add_bowed_note(
    bus: np.ndarray,
    start: float,
    end: float,
    note: float,
    amplitude: float,
    pan: float,
    rng: np.random.Generator,
) -> None:
    n = max(1, round((end - start) * RATE))
    t = np.arange(n, dtype=np.float32) / RATE
    frequency = midi_frequency(note)
    vibrato = 1.0 + 0.0018 * np.sin(2.0 * math.pi * 5.1 * t + rng.uniform(0, math.pi))
    phase = phase_from_frequency((frequency * vibrato).astype(np.float32))
    tone = np.zeros(n, dtype=np.float32)
    for harmonic, gain in ((1, 1.0), (2, 0.34), (3, 0.18), (4, 0.09), (5, 0.045)):
        tone += gain * np.sin(harmonic * phase + harmonic * 0.07)
    bow = band_noise(rng, n, 650.0, 5400.0)
    attack = smoothstep(0.0, min(0.38, (end - start) * 0.25), t)
    release_start = max(0.0, end - start - min(0.55, (end - start) * 0.25))
    env = attack * (1.0 - smoothstep(release_start, end - start, t))
    mono = amplitude * env * (tone / 1.655 + 0.045 * bow)
    add_event_pan(bus, mono.astype(np.float32), round(start * RATE), pan)


def build_score(rng: np.random.Generator, t: np.ndarray, events: dict[str, float]) -> np.ndarray:
    bus = np.zeros((FRAMES, 2), dtype=np.float32)

    # Original five-note cell.  D–F–C–E-flat–A-flat is deliberately asymmetrical
    # and is developed rhythmically rather than quoting any existing theme.
    motif = (38, 41, 36, 39, 32)
    sections = (
        (0.0, 10.0, (38, 34), 0.020),
        (10.0, 30.0, (38, 41), 0.027),
        (30.0, 48.0, (36, 39), 0.031),
        (48.0, 56.0, (32, 38), 0.036),
        (56.0, 60.0, (38, 45), 0.020),
    )
    for start, end, notes, level in sections:
        for offset, note in enumerate(notes):
            add_bowed_note(bus, start, end + 0.2, note, level, -0.34 + 0.68 * offset, rng)

    # Low ostinato accelerates by section and leaves space at the two impacts.
    pulse_times: list[float] = []
    current = 6.0
    while current < 56.0:
        interval = 1.0 if current < 10 else 0.75 if current < 30 else 0.60 if current < 48 else 0.44
        pulse_times.append(current)
        current += interval
    for index, start in enumerate(pulse_times):
        n = round(0.48 * RATE)
        local_t = np.arange(n, dtype=np.float32) / RATE
        note = motif[index % len(motif)] - 12
        f = midi_frequency(note)
        phase = 2.0 * math.pi * (f * local_t - 4.0 * local_t * local_t)
        pulse = np.sin(phase) + 0.28 * np.sin(2.01 * phase + 0.3)
        pulse *= np.exp(-local_t * 7.2)
        collision_duck = 1.0
        if abs(start - events["first_impact"]) < 0.55 or abs(start - events["second_impact"]) < 0.55:
            collision_duck = 0.25
        add_event_pan(bus, (0.038 * collision_duck * pulse).astype(np.float32), round(start * RATE), -0.08)

    # Restrained cinematic percussion, synthesized from noise and membrane modes.
    hit_times = [8.0, 9.5, 12.7, 16.0, 20.0, 24.0, 28.0, 31.5, 34.5, 38.0,
                 41.0, 44.0, 46.5, 48.0, 49.6, 52.25, 54.15, 56.0]
    for index, start in enumerate(hit_times):
        n = round(0.72 * RATE)
        local_t = np.arange(n, dtype=np.float32) / RATE
        f0 = 53.0 if index % 3 else 43.0
        membrane = np.sin(2.0 * math.pi * (f0 * local_t - 13.0 * local_t * local_t))
        skin = band_noise(rng, n, 70.0, 1800.0)
        hit = 0.045 * membrane * np.exp(-local_t * 6.5)
        hit += 0.012 * skin * np.exp(-local_t * 24.0)
        add_event_pan(bus, hit.astype(np.float32), round(start * RATE), -0.22 if index % 2 else 0.2)

    # Noise tension is wide and dark, with a short silence before each crash.
    riser = band_noise(rng, FRAMES, 90.0, 3400.0)
    riser_shape = 0.012 * smoothstep(40.0, 52.0, t) * (1.0 - smoothstep(54.3, 56.0, t))
    preimpact_duck = 1.0 - 0.78 * gaussian(t, events["first_impact"] - 0.08, 0.11)
    preimpact_duck *= 1.0 - 0.72 * gaussian(t, events["second_impact"] - 0.08, 0.10)
    add_pan(bus, riser * riser_shape * preimpact_duck, np.sin(t * 0.29) * 0.48)

    # Film mix breathes around vehicle detail and collision transients.
    duck = 1.0 - 0.25 * window(t, 9.7, 12.8, 0.35)
    duck *= 1.0 - 0.20 * window(t, 32.4, 36.6, 0.4)
    duck *= 1.0 - 0.54 * gaussian(t, events["first_impact"], 0.22)
    duck *= 1.0 - 0.60 * gaussian(t, events["second_impact"], 0.25)
    bus *= duck[:, None]
    bus -= np.mean(bus, axis=0, keepdims=True)
    return bus.astype(np.float32)


def fade_and_normalize(
    samples: np.ndarray, target_peak_dbfs: float, drive: float
) -> np.ndarray:
    result = samples.astype(np.float32, copy=True)
    fade_n = round(0.035 * RATE)
    fade = np.sin(np.linspace(0.0, math.pi / 2.0, fade_n, dtype=np.float32)) ** 2
    result[:fade_n] *= fade[:, None]
    result[-fade_n:] *= fade[::-1, None]
    result -= np.mean(result, axis=0, keepdims=True)
    peak = float(np.max(np.abs(result)))
    result /= max(peak, 1e-9)
    # A broad soft limiter raises the continuous vehicle bed while keeping the
    # two impacts clearly transient.  It is gentler than peak-normalizing the
    # crashes and leaving the rest of the minute inaudibly low.
    result = np.tanh(result * drive) / math.tanh(drive)
    result -= np.mean(result, axis=0, keepdims=True)
    target_peak = 10.0 ** (target_peak_dbfs / 20.0)
    result *= target_peak / max(float(np.max(np.abs(result))), 1e-9)
    return result


def write_pcm24(path: Path, samples: np.ndarray) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED + (1 if path.name == "film.wav" else 2))
    dither = (rng.random(samples.shape, dtype=np.float32) - rng.random(samples.shape, dtype=np.float32)) / 16_777_216.0
    integer = np.rint(np.clip(samples + dither, -1.0, 1.0) * 8_388_607.0).astype(np.int32)
    unsigned = integer.astype(np.int64) & 0xFFFFFF
    packed = np.empty(integer.shape + (3,), dtype=np.uint8)
    packed[..., 0] = unsigned & 0xFF
    packed[..., 1] = (unsigned >> 8) & 0xFF
    packed[..., 2] = (unsigned >> 16) & 0xFF
    with wave.open(str(path), "wb") as output:
        output.setnchannels(2)
        output.setsampwidth(3)
        output.setframerate(RATE)
        output.writeframes(packed.tobytes())
    return {
        "path": str(path.resolve()),
        "sha256": sha256(path),
        "bytes": path.stat().st_size,
        "sample_format": "signed 24-bit little-endian PCM",
        "sample_rate": RATE,
        "channels": 2,
        "frames": len(samples),
        "duration_seconds": len(samples) / RATE,
        "sample_peak_dbfs": round(20.0 * math.log10(max(float(np.max(np.abs(samples))), 1e-12)), 3),
        "rms_dbfs": [
            round(20.0 * math.log10(max(float(np.sqrt(np.mean(np.square(samples[:, channel]), dtype=np.float64))), 1e-12)), 3)
            for channel in range(2)
        ],
        "dc": [float(np.mean(samples[:, channel], dtype=np.float64)) for channel in range(2)],
        "clipped_samples": int(np.count_nonzero(np.abs(integer.astype(np.int64)) >= 8_388_607)),
    }


def loudness(path: Path) -> dict[str, Any]:
    command = [
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
        "-filter_complex", "ebur128=peak=true", "-f", "null", "-",
    ]
    completed = subprocess.run(command, capture_output=True, text=True, check=True)
    summary = completed.stderr.rsplit("Summary:", 1)[-1]
    integrated = re.search(r"I:\s+(-?[0-9.]+) LUFS", summary)
    lra = re.search(r"LRA:\s+([0-9.]+) LU", summary)
    true_peak = re.search(r"Peak:\s+(-?[0-9.]+) dBFS", summary)
    return {
        "integrated_lufs": float(integrated.group(1)) if integrated else None,
        "loudness_range_lu": float(lra.group(1)) if lra else None,
        "true_peak_dbtp": float(true_peak.group(1)) if true_peak else None,
    }


def main() -> None:
    started = time.monotonic()
    rng = np.random.default_rng(SEED)
    t = np.arange(FRAMES, dtype=np.float32) / RATE
    motion, events, motion_receipt = load_motion()
    raw_effects, diagnostics = build_effects(rng, t, motion, events)
    score = build_score(rng, t, events)

    # Effects retain extra collision headroom.  Film adds the original score at
    # a conservative level so engine/load changes remain audible.
    effects = fade_and_normalize(raw_effects, -2.1, 2.45)
    film = fade_and_normalize(raw_effects * 0.90 + score * 1.22, -1.9, 2.20)

    effects_path = OUTPUTS / "effects.wav"
    film_path = OUTPUTS / "film.wav"
    effects_media = write_pcm24(effects_path, effects)
    film_media = write_pcm24(film_path, film)
    effects_media.update(loudness(effects_path))
    film_media.update(loudness(film_path))

    for path in (effects_path, film_path):
        with wave.open(str(path), "rb") as check:
            assert check.getframerate() == RATE
            assert check.getnchannels() == 2
            assert check.getsampwidth() == 3
            assert check.getnframes() == FRAMES

    receipt = {
        "source": "deterministic procedural synthesis only; no external audio asset",
        "license": "original synthesis for this experiment; no sampled or copied music",
        "seed": SEED,
        "motion": motion_receipt,
        "outputs": {"film": film_media, "effects": effects_media},
        "sound_design": diagnostics,
        "score": {
            "original_motif_midi": [38, 41, 36, 39, 32],
            "description": "original asymmetric five-note cell, bowed layers, low ostinato, synthesized membrane percussion and tension noise",
            "dialogue": False,
            "external_samples": 0,
        },
        "quality_checks": {
            "exact_duration_seconds": DURATION,
            "expected_sample_rate": RATE,
            "expected_channels": 2,
            "no_sample_clipping": effects_media["clipped_samples"] == 0 and film_media["clipped_samples"] == 0,
            "ffmpeg_ebur128_measured": True,
        },
        "render_seconds": round(time.monotonic() - started, 3),
        "limitations": [
            "All engines, tyres, impacts, glass and score are procedural approximations rather than measured production recordings.",
            "Spatialization is a stereo edit model, not object-based acoustics tied to the final shot cameras.",
            "Integrated loudness is measured on the standalone WAV files and must be rechecked after final picture editing or codec conversion.",
        ],
    }
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
