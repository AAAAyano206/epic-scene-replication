#!/usr/bin/env python3
"""Render deterministic, original vehicle audio for the tracking shot.

The four-second stereo mix follows the same ``dynamics.Sim`` trajectory as the
picture.  It contains only procedural synthesis: a loaded cross-plane V8,
front and rear tyre contact noise, air displacement, and four axle responses
to the two road-profile features.  No recorded or generated sound asset is
used.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
import wave
from pathlib import Path

import numpy as np
from dynamics import Sim
from scipy.signal import butter, sosfilt

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "outputs" / "tracking.wav"
RECEIPT = HERE / "logs" / "sound.json"
RATE = 48_000
DURATION = 4.0
FRAMES = round(RATE * DURATION)
SEED = 26121541
WHEELBASE = 2.65
RADIUS = 0.358


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def band_noise(
    rng: np.random.Generator,
    length: int,
    low: float,
    high: float,
    order: int = 3,
) -> np.ndarray:
    """Return unit-RMS noise with a stable zero-state band-pass."""
    source = rng.normal(size=length + 2048)
    sos = butter(order, (low, high), btype="bandpass", fs=RATE, output="sos")
    filtered = sosfilt(sos, source)[2048:]
    return filtered / max(float(np.sqrt(np.mean(filtered * filtered))), 1e-12)


def low_noise(
    rng: np.random.Generator, length: int, high: float, order: int = 3
) -> np.ndarray:
    source = rng.normal(size=length + 2048)
    sos = butter(order, high, btype="lowpass", fs=RATE, output="sos")
    filtered = sosfilt(sos, source)[2048:]
    return filtered / max(float(np.sqrt(np.mean(filtered * filtered))), 1e-12)


def equal_power(signal: np.ndarray, pan: float | np.ndarray) -> np.ndarray:
    position = np.clip(np.asarray(pan), -1.0, 1.0)
    angle = (position + 1.0) * math.pi / 4.0
    return np.column_stack((signal * np.cos(angle), signal * np.sin(angle)))


def road_crossing(sim: Sim, centre: float, axle_offset: float) -> float:
    """Invert the monotonic longitudinal trajectory for one axle crossing."""
    low, high = 0.0, sim.duration
    if not (
        sim.at(low)["x"] + axle_offset <= centre <= sim.at(high)["x"] + axle_offset
    ):
        raise ValueError("road feature lies outside the four-second trajectory")
    for _ in range(60):
        middle = 0.5 * (low + high)
        if sim.at(middle)["x"] + axle_offset < centre:
            low = middle
        else:
            high = middle
    return 0.5 * (low + high)


def sample_dynamics(sim: Sim, time_axis: np.ndarray) -> dict[str, np.ndarray]:
    """Sample at 2.4 kHz, then linearly interpolate to the audio timeline."""
    control_time = np.arange(round(DURATION * 2400) + 1) / 2400.0
    rows = [sim.at(float(when)) for when in control_time]
    return {
        key: np.interp(time_axis, control_time, [row[key] for row in rows])
        for key in rows[0]
    }


def phase_from_frequency(frequency: np.ndarray) -> np.ndarray:
    return 2.0 * math.pi * np.cumsum(frequency) / RATE


def synthesize(sim: Sim) -> tuple[np.ndarray, dict[str, object]]:
    rng = np.random.default_rng(SEED)
    t = np.arange(FRAMES, dtype=np.float64) / RATE
    motion = sample_dynamics(sim, t)
    speed = motion["speed"]

    # A single low gear keeps engine speed physically tied to wheel speed.
    # Ratio 11.45 includes gearbox and final drive.  Four combustion events
    # per crank revolution are audible in an even-firing four-stroke V8.
    wheel_rps = speed / (2.0 * math.pi * RADIUS)
    rpm = wheel_rps * 60.0 * 11.45
    crank_phase = phase_from_frequency(rpm / 60.0)
    fire_phase = 4.0 * crank_phase
    firing = np.zeros(FRAMES, dtype=np.float64)
    harmonic_gain = (1.0, 0.52, 0.31, 0.19, 0.12, 0.078, 0.051, 0.034)
    phase_offset = (0.0, 0.22, -0.16, 0.31, -0.27, 0.12, -0.39, 0.17)
    for harmonic, (gain, offset) in enumerate(
        zip(harmonic_gain, phase_offset), start=1
    ):
        firing += gain * np.sin(harmonic * fire_phase + offset)
    firing /= sum(harmonic_gain)
    # The two crank-frequency terms carry the uneven manifold character; the
    # very small amplitude avoids turning the motor into a synthetic bass note.
    firing += 0.085 * np.sin(crank_phase + 0.6)
    firing += 0.052 * np.sin(2.0 * crank_phase - 0.2)

    acceleration = np.gradient(speed) * RATE
    load = np.clip(0.38 + 0.42 * acceleration / 1.8, 0.34, 0.82)
    intake = band_noise(rng, FRAMES, 95.0, 1750.0)
    exhaust = band_noise(rng, FRAMES, 38.0, 620.0)
    pulse_gate = 0.38 + 0.62 * np.square(np.clip(firing + 0.25, -1.0, 1.0))
    engine_mono = 0.178 * load * firing
    engine_mono += 0.030 * load * intake * pulse_gate
    engine_mono += 0.032 * (0.55 + 0.45 * load) * exhaust * pulse_gate
    # Valvetrain and induction remain quiet at this roadside camera distance.
    engine_mono += 0.0065 * np.sin(2.0 * fire_phase + 0.8) * (rpm / rpm[-1])
    engine = equal_power(engine_mono, 0.12)
    # Nine samples of asymmetric reflection widen the motor without phasey
    # chorus or artificial stereo reverb.
    engine[9:, 0] += engine[:-9, 1] * 0.065
    engine[13:, 1] += engine[:-13, 0] * 0.045

    # Two independent contact patches.  Front is nearer the camera, while the
    # rear is quieter and farther right.  Load modulation follows the vertical
    # model and the broad speed law follows ordinary asphalt radiation.
    static_load = sim.at(0.0)["front_load"]
    front_gain = (
        0.027
        * np.power(speed / speed[0], 1.18)
        * np.power(np.maximum(motion["front_load"], 500.0) / static_load, 0.28)
    )
    rear_gain = (
        0.020
        * np.power(speed / speed[0], 1.15)
        * np.power(np.maximum(motion["rear_load"], 500.0) / static_load, 0.28)
    )
    front_tyre = band_noise(rng, FRAMES, 190.0, 7100.0)
    rear_tyre = band_noise(rng, FRAMES, 170.0, 5900.0)
    # Low contact-patch texture keeps the tyres planted when high-frequency
    # detail is masked by the motor.
    front_tyre += 0.29 * band_noise(rng, FRAMES, 55.0, 390.0)
    rear_tyre += 0.25 * band_noise(rng, FRAMES, 50.0, 340.0)
    tyre = equal_power(front_tyre * front_gain, -0.46)
    tyre += equal_power(rear_tyre * rear_gain, 0.34)

    # Air flow is intentionally broad and low in the mix.  It grows with the
    # square of speed and moves only slightly across the close tracking rig.
    air = band_noise(rng, FRAMES, 420.0, 11_500.0)
    air_gain = 0.0055 * np.square(speed / speed[-1])
    ambience = equal_power(air * air_gain, -0.08)

    impacts = np.zeros((FRAMES, 2), dtype=np.float64)
    events: list[dict[str, object]] = []
    features = ((10.6, "shallow ridge"), (21.7, "broad depression"))
    for feature_index, (centre, feature) in enumerate(features):
        for axle, offset, pan, level in (
            ("front", WHEELBASE / 2.0, -0.53, 0.030),
            ("rear", -WHEELBASE / 2.0, 0.35, 0.021),
        ):
            when = road_crossing(sim, centre, offset)
            local = t - when
            active = local >= 0.0
            # A short rubber contact followed by a damped body response.  The
            # second feature is a depression, so its attack is softer.
            attack_scale = 0.78 if feature_index else 1.0
            envelope = np.where(active, np.exp(-np.maximum(local, 0.0) * 31.0), 0.0)
            rubber = low_noise(rng, FRAMES, 760.0)
            body = np.sin(2.0 * math.pi * 69.0 * np.maximum(local, 0.0))
            transient = attack_scale * level * envelope * (0.54 * rubber + 0.46 * body)
            impacts += equal_power(transient, pan)
            state = sim.at(when)
            events.append(
                {
                    "feature": feature,
                    "world_x_metres": centre,
                    "axle": axle,
                    "time_seconds": round(when, 6),
                    "speed_metres_per_second": round(state["speed"], 6),
                    "tyre_load_newtons": round(state[f"{axle}_load"], 3),
                }
            )

    mix = engine + tyre + ambience + impacts
    # Remove numerical DC, round event peaks gently, and preserve headroom for
    # the final picture mix.  Endpoint ramps prevent a click if played alone.
    mix -= np.mean(mix, axis=0, keepdims=True)
    mix = np.tanh(1.18 * mix) / math.tanh(1.18)
    fade_frames = round(0.018 * RATE)
    fade = np.sin(np.linspace(0.0, math.pi / 2.0, fade_frames)) ** 2
    mix[:fade_frames] *= fade[:, None]
    mix[-fade_frames:] *= fade[::-1, None]
    target_peak = 10.0 ** (-3.0 / 20.0)
    mix *= target_peak / max(float(np.max(np.abs(mix))), 1e-12)

    rms = np.sqrt(np.mean(np.square(mix), axis=0))
    diagnostics: dict[str, object] = {
        "engine": {
            "architecture": "even-firing four-stroke V8, procedural",
            "gearbox_and_final_drive_ratio": 11.45,
            "rpm_start": round(float(rpm[0]), 3),
            "rpm_end": round(float(rpm[-1]), 3),
            "firing_frequency_start_hz": round(float(4.0 * rpm[0] / 60.0), 3),
            "firing_frequency_end_hz": round(float(4.0 * rpm[-1] / 60.0), 3),
        },
        "road_events": events,
        "peak_dbfs": round(
            20.0 * math.log10(max(float(np.max(np.abs(mix))), 1e-12)), 3
        ),
        "rms_dbfs_left": round(20.0 * math.log10(max(float(rms[0]), 1e-12)), 3),
        "rms_dbfs_right": round(20.0 * math.log10(max(float(rms[1]), 1e-12)), 3),
        "dc_left": float(np.mean(mix[:, 0])),
        "dc_right": float(np.mean(mix[:, 1])),
    }
    return mix, diagnostics


def write_pcm16(path: Path, samples: np.ndarray) -> dict[str, object]:
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED + 1)
    dither = (rng.random(samples.shape) - rng.random(samples.shape)) / 65_536.0
    pcm = np.round(np.clip(samples + dither, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as output:
        output.setnchannels(2)
        output.setsampwidth(2)
        output.setframerate(RATE)
        output.writeframes(pcm.tobytes())
    return {
        "sample_format": "signed 16-bit little-endian PCM",
        "sample_rate": RATE,
        "channels": 2,
        "frames": len(pcm),
        "duration_seconds": len(pcm) / RATE,
        "clipped_samples": int(np.count_nonzero(np.abs(pcm.astype(np.int32)) >= 32767)),
    }


def main() -> None:
    started = time.monotonic()
    sim = Sim(wheelbase=WHEELBASE, radius=RADIUS)
    mix, diagnostics = synthesize(sim)
    media = write_pcm16(OUTPUT, mix)
    with wave.open(str(OUTPUT), "rb") as check:
        assert check.getframerate() == RATE
        assert check.getnchannels() == 2
        assert check.getsampwidth() == 2
        assert check.getnframes() == FRAMES
    receipt = {
        "source": "deterministic procedural synthesis; no external audio asset",
        "seed": SEED,
        "dynamics": {
            "path": str((HERE / "dynamics.py").resolve()),
            "sha256": sha256(HERE / "dynamics.py"),
            "wheelbase_metres": WHEELBASE,
            "rolling_radius_metres": RADIUS,
            "speed_start_metres_per_second": sim.at(0.0)["speed"],
            "speed_end_metres_per_second": sim.at(DURATION)["speed"],
        },
        "output": str(OUTPUT.resolve()),
        "sha256": sha256(OUTPUT),
        "bytes": OUTPUT.stat().st_size,
        **media,
        **diagnostics,
        "render_seconds": round(time.monotonic() - started, 4),
        "limitations": [
            "Engine and tyre audio are physically parameterized procedural synthesis, not a measured vehicle recording.",
            "The half-car model resolves axle loads but has no left/right tyre load split or enclosed-space impulse response.",
            "Sample peak is reported; final picture assembly must measure its own integrated loudness and true peak.",
        ],
    }
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
