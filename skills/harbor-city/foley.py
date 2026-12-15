"""Synthesize deterministic stereo foley for the two six-second harbour shots.

No recorded samples, speech, or music are used.  Event timing is checked against
``traffic.py`` before rendering.  The output is 48 kHz, stereo, 16-bit PCM WAV.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import wave
from pathlib import Path

import numpy as np

SAMPLE_RATE = 48_000
DURATION = 6.0
SAMPLES = int(SAMPLE_RATE * DURATION)
ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "research" / "2026-12-14-harbor-motion" / "outputs"
TRAFFIC_PATH = Path(__file__).with_name("traffic.py")


def _traffic():
    spec = importlib.util.spec_from_file_location(
        "harbor_traffic_for_foley", TRAFFIC_PATH
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _timeline() -> dict[str, float]:
    traffic = _traffic()
    red_before = {item["id"]: item for item in traffic.scene(1.149, count=4)}
    red_at = {item["id"]: item for item in traffic.scene(1.150, count=4)}
    silver_before = {item["id"]: item for item in traffic.scene(1.619, count=4)}
    silver_at = {item["id"]: item for item in traffic.scene(1.620, count=4)}
    overtake = {item["id"]: item for item in traffic.scene(2.375, count=4)}
    assert not red_before["red"]["brake"] and red_at["red"]["brake"]
    assert not silver_before["silver"]["brake"] and silver_at["silver"]["brake"]
    assert float(overtake["black"]["y"]) > float(overtake["red"]["y"])
    assert math.isclose(float(traffic.crash(0.0)["impact_time"]), 1.2)
    return {
        "red_brake": 1.15,
        "silver_brake": 1.62,
        "black_overtake": 2.375,
        "impact": 1.2,
    }


def _time() -> np.ndarray:
    return np.arange(SAMPLES, dtype=np.float64) / SAMPLE_RATE


def _raised_gate(
    t: np.ndarray, start: float, end: float, attack=0.08, release=0.12
) -> np.ndarray:
    gate = np.zeros_like(t)
    body = (t >= start) & (t <= end)
    gate[body] = 1.0
    if attack > 0:
        rising = (t >= start) & (t < start + attack)
        gate[rising] = 0.5 - 0.5 * np.cos(np.pi * (t[rising] - start) / attack)
    if release > 0:
        falling = (t > end - release) & (t <= end)
        gate[falling] = 0.5 - 0.5 * np.cos(np.pi * (end - t[falling]) / release)
    return gate


def _gaussian(t: np.ndarray, centre: float, width: float) -> np.ndarray:
    return np.exp(-0.5 * ((t - centre) / width) ** 2)


def _band_noise(
    rng: np.random.Generator, low: float, high: float, slope=0.0
) -> np.ndarray:
    """FFT-colour deterministic noise with smooth Butterworth-like shoulders."""
    white = rng.normal(0.0, 1.0, SAMPLES)
    spectrum = np.fft.rfft(white)
    frequencies = np.fft.rfftfreq(SAMPLES, 1.0 / SAMPLE_RATE)
    safe = np.maximum(frequencies, 1.0)
    high_pass = 1.0 - np.exp(-((frequencies / max(low, 1.0)) ** 4)) if low > 0 else 1.0
    low_pass = 1.0 / np.sqrt(1.0 + (frequencies / high) ** 10)
    colour = (safe / 1_000.0) ** slope
    spectrum *= high_pass * low_pass * colour
    spectrum[0] = 0
    signal = np.fft.irfft(spectrum, n=SAMPLES)
    rms = math.sqrt(float(np.mean(signal * signal)))
    return signal / max(rms, 1e-12)


def _engine(
    t: np.ndarray,
    base_hz: np.ndarray | float,
    texture: np.ndarray,
    throttle: np.ndarray,
) -> np.ndarray:
    frequency = np.asarray(base_hz, dtype=np.float64) * (1.0 + 0.006 * texture)
    if frequency.ndim == 0:
        frequency = np.full_like(t, float(frequency))
    phase = 2.0 * np.pi * np.cumsum(frequency) / SAMPLE_RATE
    harmonic = (
        np.sin(phase)
        + 0.38 * np.sin(2.0 * phase + 0.25)
        + 0.18 * np.sin(3.0 * phase + 0.65)
        + 0.09 * np.sin(5.0 * phase + 0.18)
    )
    return throttle * (0.72 * harmonic + 0.18 * texture)


def _add(
    stereo: np.ndarray,
    signal: np.ndarray,
    gain: np.ndarray | float,
    pan: np.ndarray | float,
) -> None:
    gain = np.asarray(gain, dtype=np.float64)
    pan = np.clip(np.asarray(pan, dtype=np.float64), -1.0, 1.0)
    angle = (pan + 1.0) * (np.pi / 4.0)
    stereo[:, 0] += signal * gain * np.cos(angle)
    stereo[:, 1] += signal * gain * np.sin(angle)


def _ambience(t: np.ndarray, rng: np.random.Generator, level=1.0) -> np.ndarray:
    stereo = np.zeros((SAMPLES, 2), dtype=np.float64)
    left = _band_noise(rng, 35, 3_800, slope=-0.42)
    right = _band_noise(rng, 35, 3_800, slope=-0.42)
    air = 0.014 * (0.76 + 0.18 * np.sin(2 * np.pi * 0.07 * t))
    stereo[:, 0] += level * air * left
    stereo[:, 1] += level * air * right
    rumble = _band_noise(rng, 18, 155, slope=-0.30)
    _add(stereo, rumble, level * 0.012, 0.05)
    # Two diffuse, asynchronous distant tyres keep the city bed from sounding static.
    distant = _band_noise(rng, 180, 2_200, slope=-0.15)
    _add(
        stereo,
        distant,
        level * 0.010 * (0.8 + 0.2 * np.sin(2 * np.pi * 0.21 * t)),
        -0.55,
    )
    distant_r = _band_noise(rng, 150, 1_900, slope=-0.18)
    _add(
        stereo,
        distant_r,
        level * 0.008 * (0.8 + 0.2 * np.sin(2 * np.pi * 0.17 * t + 1.3)),
        0.62,
    )
    return stereo


def direct_foley(seed: int = 137) -> np.ndarray:
    events = _timeline()
    t = _time()
    rng = np.random.default_rng(seed)
    mix = _ambience(t, rng, level=1.0)

    # Persistent wet-road spray follows the tracking camera.  Independent left
    # and right noise prevents a narrow mono wash.
    road_left = _band_noise(rng, 220, 5_800, slope=0.08)
    road_right = _band_noise(rng, 210, 5_400, slope=0.06)
    pace = 0.030 * (0.87 + 0.08 * np.sin(2 * np.pi * 0.38 * t))
    mix[:, 0] += road_left * pace
    mix[:, 1] += road_right * pace * 0.96

    # Red sports car ahead and slightly right.  It eases off at 1.15 s, then
    # recovers after the bus has completed its merge.
    texture_red = _band_noise(rng, 20, 220, slope=-0.30)
    red_throttle = 0.8 - 0.36 * _raised_gate(t, events["red_brake"], 3.05, 0.10, 0.45)
    red_frequency = (
        92.0
        + 8.0 * np.clip(t / 6.0, 0, 1)
        - 17.0 * _raised_gate(t, events["red_brake"], 3.05, 0.12, 0.55)
    )
    _add(mix, _engine(t, red_frequency, texture_red, red_throttle), 0.025, 0.27)

    # Bus begins at the bay on the far right, moves inward, and remains farther
    # from the rear tracking camera than the three hero cars.
    texture_bus = _band_noise(rng, 18, 180, slope=-0.42)
    bus_pan = np.interp(t, (0.0, 0.60, 2.40, 6.0), (0.82, 0.82, 0.38, 0.24))
    bus_gain = np.interp(t, (0.0, 1.4, 3.0, 6.0), (0.015, 0.023, 0.018, 0.010))
    _add(
        mix,
        _engine(
            t, 53.0 + 3.0 * np.sin(2 * np.pi * 0.09 * t), texture_bus, np.ones_like(t)
        ),
        bus_gain,
        bus_pan,
    )
    bus_spray = _band_noise(rng, 140, 3_400, slope=-0.05)
    _add(mix, bus_spray, 0.017 * _raised_gate(t, 0.55, 2.65, 0.12, 0.35), bus_pan)

    # Braking on wet asphalt is a broad scrub, deliberately below a piercing
    # tyre squeal.  Silver responds later and is heard closer to the camera.
    red_scrub = _band_noise(rng, 430, 4_900, slope=0.05)
    red_brake_env = _raised_gate(t, events["red_brake"], 2.42, 0.035, 0.22)
    _add(
        mix,
        red_scrub,
        0.035 * red_brake_env * (1.0 - 0.22 * (t - events["red_brake"])),
        0.30,
    )
    silver_scrub = _band_noise(rng, 380, 5_100, slope=0.06)
    silver_brake_env = _raised_gate(t, events["silver_brake"], 2.96, 0.045, 0.26)
    _add(mix, silver_scrub, 0.043 * silver_brake_env, 0.18)

    # Black SUV passes on the left at 2.375 s.  Rising level and a modest Doppler
    # shift mark the pass without turning it into an exaggerated racing sound.
    texture_black = _band_noise(rng, 22, 260, slope=-0.26)
    proximity = 0.012 + 0.048 * _gaussian(t, events["black_overtake"], 0.72)
    black_frequency = 68.0 + 34.0 / (
        1.0 + np.exp(-(t - events["black_overtake"]) * 3.8)
    )
    black_pan = np.interp(
        t,
        (0.0, 1.4, events["black_overtake"], 3.5, 6.0),
        (-0.72, -0.72, -0.43, -0.22, -0.12),
    )
    _add(
        mix,
        _engine(t, black_frequency, texture_black, 0.9 + 0.1 * _gaussian(t, 2.0, 0.8)),
        proximity,
        black_pan,
    )
    black_spray = _band_noise(rng, 250, 6_100, slope=0.09)
    _add(
        mix,
        black_spray,
        0.025 * _gaussian(t, events["black_overtake"], 0.78),
        black_pan,
    )

    # The camera and traffic gradually open distance in the last second.
    end_distance = 1.0 - 0.38 * np.clip((t - 4.75) / 1.25, 0.0, 1.0) ** 2
    return mix * end_distance[:, None]


def _impact_layer(
    t: np.ndarray, centre: float, rng: np.random.Generator, pan: float
) -> np.ndarray:
    mix = np.zeros((SAMPLES, 2), dtype=np.float64)
    tau = np.maximum(t - centre, 0.0)
    thump_env = np.where(t >= centre, np.exp(-tau * 13.0), 0.0)
    thump_noise = _band_noise(rng, 28, 190, slope=-0.25)
    thump_tone = np.sin(2 * np.pi * (54.0 * tau + 14.0 * tau * tau))
    _add(mix, 0.65 * thump_noise + 0.75 * thump_tone, 0.105 * thump_env, pan)
    crunch = _band_noise(rng, 180, 6_500, slope=-0.02)
    crunch_env = _raised_gate(t, centre, centre + 0.29, 0.004, 0.22)
    _add(mix, crunch, 0.066 * crunch_env, pan + 0.05)
    return mix


def incident_foley(seed: int = 8137) -> np.ndarray:
    events = _timeline()
    t = _time()
    rng = np.random.default_rng(seed)
    mix = _ambience(t, rng, level=0.88)

    pre_texture = _band_noise(rng, 20, 250, slope=-0.30)
    pre_gain = 0.018 + 0.034 * np.clip(t / events["impact"], 0, 1)
    # The approaching engine is physically interrupted by the impact and must
    # not swell back in after the short impact transient.
    pre_gain *= np.where(
        t < events["impact"], 1.0, np.exp(-20.0 * (t - events["impact"]))
    )
    _add(
        mix,
        _engine(t, 74.0 + 24.0 * np.clip(t / 1.2, 0, 1), pre_texture, np.ones_like(t)),
        pre_gain,
        -0.15,
    )

    mix += _impact_layer(t, events["impact"], rng, -0.10)

    # Tyre and body slide from left-centre to the right as the damaged vehicle
    # yaws.  Level falls with the exponential velocity in traffic.crash().
    slide = _band_noise(rng, 170, 5_600, slope=0.04)
    slide_env = _raised_gate(t, 1.22, 4.15, 0.025, 0.72) * np.exp(
        -0.38 * np.maximum(t - 1.22, 0)
    )
    slide_pan = np.interp(t, (1.2, 2.1, 3.2, 4.5), (-0.18, 0.05, 0.30, 0.42))
    _add(mix, slide, 0.060 * slide_env, slide_pan)

    # Landing and successive body contacts follow the simulated ballistic arc
    # and damped roll.  Each contact loses energy and moves across the image.
    for index, (when, level, pan) in enumerate(
        (
            (1.81, 0.075, -0.02),
            (2.28, 0.054, 0.13),
            (2.78, 0.038, 0.24),
            (3.34, 0.024, 0.33),
        )
    ):
        tau = np.maximum(t - when, 0.0)
        envelope = np.where(t >= when, np.exp(-tau * (17.0 + index * 1.8)), 0.0)
        body = _band_noise(rng, 38, 520 + index * 70, slope=-0.20)
        _add(mix, body, level * envelope, pan)

    # Eighteen small pieces in traffic.crash() launch just after impact.  The
    # audio uses fewer grouped ticks to remain believable at this distance.
    debris_noise = _band_noise(rng, 900, 11_000, slope=0.10)
    for index in range(12):
        when = 1.29 + 0.105 * index + 0.035 * (index % 3)
        width = 0.007 + 0.002 * (index % 4)
        envelope = _gaussian(t, when, width)
        pan = -0.35 + 0.062 * index
        _add(mix, debris_noise, (0.013 - 0.00055 * index) * envelope, pan)

    # A final low creak settles, then the quieter city bed remains audible.
    creak_tau = np.maximum(t - 3.55, 0.0)
    creak = np.sin(2 * np.pi * (96.0 * creak_tau - 11.0 * creak_tau * creak_tau))
    creak_env = np.where(
        (t >= 3.55) & (t <= 4.45), np.sin(np.pi * (t - 3.55) / 0.90) ** 2, 0.0
    )
    _add(mix, creak, 0.010 * creak_env, 0.34)
    return mix


def _finish(
    mix: np.ndarray, target_peak_dbfs: float, dither_seed: int
) -> tuple[np.ndarray, dict[str, object]]:
    mix = np.asarray(mix, dtype=np.float64)
    mix -= np.mean(mix, axis=0, keepdims=True)
    # Gentle soft limiting only rounds event peaks.  The result is then scaled,
    # never boosted into clipping, to the documented true-sample proxy peak.
    mix = np.tanh(mix * 1.35) / np.tanh(1.35)
    target_peak = 10.0 ** (target_peak_dbfs / 20.0)
    peak = float(np.max(np.abs(mix)))
    mix *= target_peak / max(peak, 1e-12)
    rng = np.random.default_rng(dither_seed)
    dither = (rng.random(mix.shape) - rng.random(mix.shape)) / 65536.0
    pcm = np.clip(mix + dither, -1.0, 1.0)
    rms = np.sqrt(np.mean(mix * mix, axis=0))
    stats = {
        "sample_rate": SAMPLE_RATE,
        "channels": 2,
        "duration_seconds": DURATION,
        "frames": SAMPLES,
        "format": "PCM 16-bit little-endian WAV",
        "peak_dbfs": round(
            20.0 * math.log10(max(float(np.max(np.abs(mix))), 1e-12)), 3
        ),
        "rms_dbfs_left": round(20.0 * math.log10(max(float(rms[0]), 1e-12)), 3),
        "rms_dbfs_right": round(20.0 * math.log10(max(float(rms[1]), 1e-12)), 3),
        "dc_left": float(np.mean(mix[:, 0])),
        "dc_right": float(np.mean(mix[:, 1])),
        "clipped_samples": int(np.count_nonzero(np.abs(pcm) >= 1.0)),
    }
    return pcm, stats


def _write(path: Path, samples: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = np.round(np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as output:
        output.setnchannels(2)
        output.setsampwidth(2)
        output.setframerate(SAMPLE_RATE)
        output.writeframes(encoded.tobytes())


def render(which: str = "all") -> dict[str, object]:
    products = {}
    if which in {"all", "direct"}:
        samples, stats = _finish(direct_foley(), -3.5, 42)
        path = OUTPUT_DIR / "direct-foley.wav"
        _write(path, samples)
        products["direct"] = {"path": str(path.relative_to(ROOT)), **stats}
    if which in {"all", "incident"}:
        samples, stats = _finish(incident_foley(), -2.5, 43)
        path = OUTPUT_DIR / "incident-foley.wav"
        _write(path, samples)
        products["incident"] = {"path": str(path.relative_to(ROOT)), **stats}
    products["events"] = _timeline()
    products["limitations"] = [
        "Procedural foley is synchronized to scripted events, not measured vehicle RPM or wheel slip.",
        "No convolution reverb or measured city impulse response is used.",
        "Reported peak is a sample peak; broadcast loudness and inter-sample true peak require a final video mix pass.",
    ]
    return products


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--which", choices=("all", "direct", "incident"), default="all")
    options = parser.parse_args()
    print(json.dumps(render(options.which), ensure_ascii=False, indent=2))
