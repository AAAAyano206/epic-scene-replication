#!/usr/bin/env python3
"""Build the 64-second Switchyard chase soundtrack from physical caches."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess as sp
import time

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RATE = 48_000
DURATION = 64.0
PHYSICS_RATE = 120.0
CRASH_FIRST_120HZ = 6_098
CRASH_END_120HZ = 6_655
CRASH_PLAYBACK_FPS = 24
DEFAULT_PHYSICS = HERE.parent / "physics/state.npz"
DEFAULT_EVENTS = HERE.parent / "physics/events.json"
DEFAULT_OUTPUT = HERE / "outputs"
DEFAULT_RUNTIME = ROOT / ".runtime/switchyard/audio"
DEFAULT_IMPACTS = HERE.parent / "impact/events.json"
LIBRARY_PATH = ROOT / "research/2026-12-17-crosshaul/sound/build.py"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_library():
    spec = importlib.util.spec_from_file_location("crosshaul_sound", LIBRARY_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load sound library: {LIBRARY_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sample_curve(values: np.ndarray, times: np.ndarray) -> list[float]:
    source_times = np.arange(len(values), dtype=np.float64) / PHYSICS_RATE
    return np.interp(times, source_times, values).round(6).tolist()


def runs(mask: np.ndarray, *, minimum: float, merge: float = 0.25) -> list[tuple[float, float]]:
    indices = np.flatnonzero(mask)
    if indices.size == 0:
        return []
    result: list[tuple[float, float]] = []
    start = previous = int(indices[0])
    merge_frames = round(merge * PHYSICS_RATE)
    for index in indices[1:]:
        current = int(index)
        if current - previous > merge_frames:
            if (previous - start + 1) / PHYSICS_RATE >= minimum:
                result.append((start / PHYSICS_RATE, (previous + 1) / PHYSICS_RATE))
            start = current
        previous = current
    if (previous - start + 1) / PHYSICS_RATE >= minimum:
        result.append((start / PHYSICS_RATE, (previous + 1) / PHYSICS_RATE))
    return result


def spaced_peaks(values: np.ndarray, count: int, gap_seconds: float, threshold: float) -> list[int]:
    gap = round(gap_seconds * PHYSICS_RATE)
    candidates = np.flatnonzero(
        (values >= np.roll(values, 1))
        & (values > np.roll(values, -1))
        & (values >= threshold)
    )
    selected: list[int] = []
    for index in sorted(candidates.tolist(), key=lambda item: float(values[item]), reverse=True):
        if all(abs(index - previous) >= gap for previous in selected):
            selected.append(index)
            if len(selected) == count:
                break
    return sorted(selected)


def participant_index(value: object) -> int | None:
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, str):
        lowered = value.lower()
        names = {"gold": 0, "yellow": 0, "blue": 1, "vault": 2, "safe": 2}
        if lowered in names:
            return names[lowered]
        digits = "".join(character for character in lowered if character.isdigit())
        if digits and any(token in lowered for token in ("police", "cop", "car")):
            return 3 + int(digits)
    return None


def collision_receipt(raw: object, state: np.ndarray) -> list[dict]:
    source = raw if isinstance(raw, list) else raw.get("events", []) if isinstance(raw, dict) else []
    result = []
    for item in source:
        if not isinstance(item, dict):
            continue
        time_value = item.get("t", item.get("time", item.get("seconds")))
        if time_value is None:
            continue
        time_value = float(time_value)
        if not 0.15 <= time_value < DURATION - 0.05:
            continue
        pair = item.get("bodies", item.get("pair", []))
        if not isinstance(pair, (list, tuple)):
            pair = []
        first = participant_index(item.get("a", pair[0] if len(pair) > 0 else None))
        second = participant_index(item.get("b", pair[1] if len(pair) > 1 else None))
        impulse_value = item.get("impulse", item.get("impulse_ns", item.get("magnitude", 0.0)))
        if isinstance(impulse_value, (list, tuple)):
            impulse = float(np.linalg.norm(np.asarray(impulse_value, dtype=np.float64)))
        else:
            impulse = float(impulse_value or 0.0)
        point = item.get("point", item.get("position", item.get("world_point", [0.0, 0.0, 0.0])))
        result.append({"t": time_value, "a": first, "b": second, "impulse": impulse, "point": point})
    if not result:
        damage = state[:, :, 8]
        increases = np.maximum(0.0, np.diff(damage, axis=0, prepend=damage[:1]))
        strength = increases.max(axis=1)
        for index in spaced_peaks(strength, 8, 0.8, max(0.015, float(np.percentile(strength, 99.2)))):
            body = int(np.argmax(increases[index]))
            result.append({"t": index / PHYSICS_RATE, "a": body, "b": None, "impulse": float(strength[index] * 80_000), "point": state[index, body, :3].tolist()})
    result.sort(key=lambda item: (item["t"], -item["impulse"]))
    deduplicated = []
    for item in result:
        same_pair = None
        item_pair = {item.get("a"), item.get("b")}
        for index in range(len(deduplicated) - 1, -1, -1):
            previous = deduplicated[index]
            if item["t"] - previous["t"] >= 0.16:
                break
            if {previous.get("a"), previous.get("b")} == item_pair:
                same_pair = index
                break
        if same_pair is None:
            deduplicated.append(item)
        elif item["impulse"] > deduplicated[same_pair]["impulse"]:
            deduplicated[same_pair] = item
    deduplicated.sort(key=lambda item: (item["t"], -item["impulse"]))
    return deduplicated


def load_impact_events(path: Path) -> list[dict]:
    """Normalize optional breakaway-prop events from the impact pass."""
    if not path.is_file():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        source = raw.get("events", raw.get("impacts", raw.get("items", [])))
    else:
        source = raw
    if not isinstance(source, list):
        raise ValueError(f"impact event list missing: {path}")
    normalized = []
    for index, item in enumerate(source):
        if not isinstance(item, dict):
            continue
        when = item.get("t", item.get("time", item.get("seconds")))
        if when is None and "frame" in item:
            when = float(item["frame"]) / float(item.get("frame_rate", PHYSICS_RATE))
        if when is None:
            continue
        when = float(when)
        if not 0.0 <= when < DURATION:
            raise ValueError(f"impact outside soundtrack: {index} at {when}")
        raw_kind = str(item.get(
            "kind", item.get("type", item.get("name", item.get("material", "roadside")))
        )).lower()
        raw_material = str(item.get("material", raw_kind)).lower()
        # Ignore configured median props that never received a measured release.
        if raw_kind == "median" and not (item.get("point") and item.get("count", 0) > 0):
            continue
        if "market" in raw_kind:
            kind = "market"
        elif raw_kind == "verge":
            kind = "shelter"
        elif raw_kind == "gate":
            kind = "gate"
        elif any(token in raw_kind for token in (
            "barrier", "barricade", "bollard", "cone", "roadblock", "divider",
            "works", "bypass", "median",
        )):
            kind = "barrier"
        elif any(token in raw_kind for token in ("roll", "roof_ground", "side_ground", "flip")):
            kind = "rollover"
        elif any(token in raw_kind for token in ("window", "glass", "windshield")) or raw_material == "glass":
            kind = "window"
        elif any(token in raw_kind for token in ("door", "panel", "bodywork", "sheet")):
            kind = "door"
        else:
            kind = "barrier" if raw_material == "concrete" else "roadside"
        point = item.get("point", item.get("position", [0.0, 0.0, 0.0]))
        point_x = float(point[0]) if isinstance(point, (list, tuple)) and point else 0.0
        impulse = item.get("impulse", item.get("magnitude", item.get("severity")))
        if impulse is None:
            impulse = max(1.0, float(item.get("count", item.get("pieces", 1))) * 1_100.0)
        if isinstance(impulse, (list, tuple)):
            impulse = float(np.linalg.norm(np.asarray(impulse, dtype=np.float64)))
        normalized.append({
            "id": str(item.get("id", f"impact-{index:03d}")),
            "t": when,
            "end": min(DURATION, float(item.get("end", when + item.get("duration", 1.0)))),
            "kind": kind,
            "impulse": float(impulse or 0.0),
            "pan": float(np.clip(item.get("pan", point_x / 13.0), -0.9, 0.9)),
            "count": max(1, int(item.get("count", item.get("pieces", 1)))),
            "material": raw_material,
            "point": point if isinstance(point, (list, tuple)) else [0.0, 0.0, 0.0],
            "source": item,
        })
    normalized.sort(key=lambda item: (item["t"], item["id"]))
    grouped: list[dict] = []
    for item in normalized:
        if (
            grouped
            and item["material"] == grouped[-1]["material"]
            and item["t"] - grouped[-1]["last_trigger"] <= 0.35
        ):
            target = grouped[-1]
            old_count = target["count"]
            new_count = old_count + item["count"]
            target["pan"] = float(np.clip(
                (target["pan"] * old_count + item["pan"] * item["count"]) / new_count,
                -0.9, 0.9,
            ))
            target["count"] = new_count
            target["impulse"] += item["impulse"]
            target["end"] = max(target["end"], item["end"])
            target["last_trigger"] = item["t"]
            target["source_count"] += 1
            target["source"] = {"first": target["source"]["first"], "last": item["source"]}
        else:
            grouped.append({
                **item,
                "id": f"{item['material']}-{len(grouped):02d}",
                "last_trigger": item["t"],
                "source_count": 1,
                "source": {"first": item["source"], "last": item["source"]},
            })
    return grouped


def analyze_physics(physics_path: Path, events_path: Path) -> tuple[dict, dict]:
    data = np.load(physics_path)
    state = np.asarray(data["state"], dtype=np.float64)
    tension = np.asarray(data["tension"], dtype=np.float64)
    if state.shape[0] != 7_681 or state.ndim != 3 or state.shape[2] < 11:
        raise ValueError(f"state must be [7681,n,>=11], got {state.shape}")
    if state.shape[1] < 4:
        raise ValueError("state must include two tow vehicles, the vault, and police")
    if tension.shape != (7_681, 2):
        raise ValueError(f"tension must be [7681,2], got {tension.shape}")
    if not np.all(np.isfinite(state)) or not np.all(np.isfinite(tension)):
        raise ValueError("physics arrays contain non-finite values")

    raw_events = json.loads(events_path.read_text(encoding="utf-8")) if events_path.is_file() else []
    collisions = collision_receipt(raw_events, state)
    if not collisions:
        raise ValueError("physics contains no collision event or damage increase")
    speed = np.maximum(0.0, state[:, :, 10])
    if np.percentile(speed[:, :2], 90) < 3.0:
        raise ValueError("tow vehicles do not reach chase speed")
    times = np.unique(np.concatenate((
        np.linspace(0.0, DURATION, 129),
        np.asarray([item["t"] for item in collisions], dtype=np.float64),
    )))
    times = np.sort(times[(times >= 0.0) & (times <= DURATION)])
    vault_yaw_rate = np.gradient(np.unwrap(state[:, 2, 3])) * PHYSICS_RATE
    hero_yaw_rate = np.maximum(
        np.abs(np.gradient(np.unwrap(state[:, 0, 3])) * PHYSICS_RATE),
        np.abs(np.gradient(np.unwrap(state[:, 1, 3])) * PHYSICS_RATE),
    )
    # The heavy tow vehicles steer progressively rather than snapping.  A
    # 0.025 rad/s threshold captures the sustained loaded turns while rejecting
    # normal lane keeping.
    drift_ranges = runs(hero_yaw_rate > 0.025, minimum=0.35, merge=0.40)
    swing_ranges = runs(np.abs(vault_yaw_rate) > 0.095, minimum=0.35, merge=0.45)
    tension_signal = np.maximum(tension[:, 0], tension[:, 1])
    tension_threshold = max(float(np.percentile(tension_signal, 82)), 1.0)
    tension_peaks = spaced_peaks(tension_signal, 9, 2.1, tension_threshold)
    if not tension_peaks and float(np.max(tension_signal)) > 1.0:
        tension_peaks = [int(np.argmax(tension_signal))]

    hero_center = state[:, :2, :2].mean(axis=1)
    pass_candidates = []
    for body in range(3, state.shape[1]):
        distance = np.linalg.norm(state[:, body, :2] - hero_center, axis=1)
        for index in spaced_peaks(-distance, 2, 5.0, -18.0):
            if distance[index] <= 18.0:
                pass_candidates.append((index, body, float(distance[index])))
    pass_candidates.sort(key=lambda row: row[0])
    rollover_ranges = []
    for body in range(3, state.shape[1]):
        attitude = np.maximum(np.abs(state[:, body, 4]), np.abs(state[:, body, 5]))
        for start, end in runs(attitude > 0.30, minimum=0.18, merge=0.50):
            first = round(start * PHYSICS_RATE)
            last = min(len(state), round(end * PHYSICS_RATE))
            rollover_ranges.append({
                "body": body,
                "start": round(start, 4),
                "end": round(end, 4),
                "max_attitude_rad": round(float(np.max(attitude[first:last])), 6),
            })

    junction_candidates = []
    for start, end in drift_ranges:
        first = max(0, round(start * PHYSICS_RATE))
        last = min(len(hero_yaw_rate), round(end * PHYSICS_RATE))
        if last <= first:
            continue
        strength = float(np.trapezoid(hero_yaw_rate[first:last], dx=1.0 / PHYSICS_RATE))
        peak_frame = first + int(np.argmax(hero_yaw_rate[first:last]))
        peak_time = peak_frame / PHYSICS_RATE
        # Steering can remain non-zero for an entire city block. The audible
        # loaded corner belongs around the peak slip, with a short approach and
        # a longer exit, rather than a ten-second continuous tyre squeal.
        cue_start = max(start, peak_time - 1.35)
        cue_end = min(end, peak_time + 2.35)
        if cue_end - cue_start < 1.2:
            cue_start = max(start, peak_time - 0.55)
            cue_end = min(end, cue_start + 1.2)
        junction_candidates.append((strength, cue_start, cue_end))
    # The new route has three authored right-angle junctions. Select the three
    # strongest sustained steering episodes, then restore chronological order.
    junction_ranges = sorted(
        [[round(start, 4), round(end, 4), round(strength, 6)]
         for strength, start, end in sorted(junction_candidates, reverse=True)[:3]],
        key=lambda item: item[0],
    )
    analysis = {
        "physics_rate_hz": PHYSICS_RATE,
        "frame_count": int(state.shape[0]),
        "duration_seconds": round((state.shape[0] - 1) / PHYSICS_RATE, 9),
        "body_count": int(state.shape[1]),
        "speed_p90_mps": [round(float(np.percentile(speed[:, body], 90)), 3) for body in range(state.shape[1])],
        "tension_peak_n": [round(float(tension_signal[index]), 3) for index in tension_peaks],
        "tension_peak_seconds": [round(index / PHYSICS_RATE, 4) for index in tension_peaks],
        "drift_ranges": [[round(a, 4), round(b, 4)] for a, b in drift_ranges],
        "junction_ranges": junction_ranges,
        "vault_swing_ranges": [[round(a, 4), round(b, 4)] for a, b in swing_ranges],
        "collision_events": collisions,
        "passbys": [{"t": round(index / PHYSICS_RATE, 4), "body": body, "distance_m": round(distance, 3)} for index, body, distance in pass_candidates],
        "rollover_ranges": rollover_ranges,
    }
    arrays = {"state": state, "tension": tension, "speed": speed, "times": times}
    return analysis, arrays


def renderer_class(library):
    """Return the project renderer with less synthetic engines and pass-bys."""

    class SwitchyardRenderer(library.Renderer):
        def junction_turn(self, event: dict) -> None:
            """Render two loaded SUVs braking, rotating, and clawing out of a corner."""
            start, end = float(event["start"]), float(event["end"])
            length = round((end - start) * RATE)
            time_axis = np.arange(length, dtype=np.float64) / RATE
            duration = max(end - start, 0.1)
            progress = np.clip(time_axis / duration, 0.0, 1.0)
            strength = float(event.get("strength", 0.8))
            # The broad, noisy tyre band carries weight. Tonal squeal is kept
            # secondary so the turn does not sound like a clean racetrack drift.
            scrub = library.spectral_noise(self.rng, length, 190, 5_900, -0.29)
            sidewall = library.spectral_noise(self.rng, length, 48, 760, -0.76)
            pitch = (720.0 + 160.0 * strength) * (
                1.0 - 0.23 * library.smoothstep(progress)
            )
            squeal = library.oscillator(pitch) * 0.075
            squeal += library.oscillator(pitch * 1.91, 0.63) * 0.025
            load = np.sin(np.pi * progress) ** 0.58
            chatter = 0.46 + 0.54 * np.square(
                np.sin(2.0 * math.pi * (4.7 - 1.5 * progress) * time_axis + 0.3)
            )
            mono = (
                scrub * (0.14 + 0.05 * strength)
                + sidewall * 0.11
                + squeal * chatter
            ) * load * library.envelope(length, 0.08, 0.30)
            pans = np.linspace(float(event["pan"][0]), float(event["pan"][-1]), length)
            self.add("effects", start, library.pan_stereo(mono, pans), event["gain_db"])

            # A pair of suspension/underbody compressions marks turn-in and exit.
            for index, offset in enumerate((0.08, min(duration * 0.70, duration - 0.10))):
                sample_length = round(0.74 * RATE)
                local = np.arange(sample_length, dtype=np.float64) / RATE
                body = library.oscillator(
                    np.full(sample_length, 54.0 + index * 13.0, dtype=np.float64)
                )
                body *= np.exp(-local * (5.2 + index)) * (0.18 + strength * 0.10)
                grit = library.spectral_noise(self.rng, sample_length, 65, 1_400, -0.64)
                body += grit * np.exp(-local * 11.0) * 0.055
                pan = np.clip(float(event["pan"][index]), -1.0, 1.0)
                self.add("effects", start + offset, library.pan_stereo(body, pan), event["gain_db"] - 3.0)
            self.stats["junction_turn_count"] = self.stats.get("junction_turn_count", 0) + 1

        def engine(self, event: dict) -> None:
            start, end = float(event["start"]), float(event["end"])
            key_times = [float(value) for value in event["key_times"]]
            source_base = [float(value) for value in event["base_hz"]]
            source_presence = [float(value) for value in event["presence"]]
            source_pan = [float(value) for value in event["pan"]]
            character = event.get("character", "yellow")
            character_shift = 1.0 if character == "yellow" else 0.946
            harmonic_phases = np.asarray((0.17, 0.61, 1.10, 1.72, 2.31, 2.82), dtype=np.float64)
            position = start
            while position < end:
                block_end = min(end, position + 4.0)
                length = round((block_end - position) * RATE)
                absolute = np.arange(length, dtype=np.float64) / RATE + position
                base = library.curve(length, position, block_end, key_times, source_base) * character_shift
                presence = library.curve(length, position, block_end, key_times, source_presence)
                pan = library.curve(length, position, block_end, key_times, source_pan)
                # Gear changes alter engine speed while road speed remains continuous.
                # Downshifts jump quickly and then settle; upshifts briefly unload
                # the engine before torque returns.
                shift_drive = np.zeros(length, dtype=np.float64)
                load_transient = np.zeros(length, dtype=np.float64)
                for shift in event.get("shift_times", []):
                    when = float(shift["time"])
                    local = absolute - when
                    amount = float(shift.get("amount", 0.18))
                    if shift["kind"] == "down":
                        active = local >= 0.0
                        attack = library.smoothstep(np.clip(local / 0.11, 0.0, 1.0))
                        decay = np.exp(-np.maximum(local - 0.14, 0.0) / 1.10)
                        shift_drive += active * amount * attack * decay
                        load_transient += active * np.exp(-np.maximum(local, 0.0) / 0.55) * 0.28
                    else:
                        active = local >= 0.0
                        drop = -amount * np.exp(-np.maximum(local, 0.0) / 0.52)
                        clutch = 1.0 - np.exp(-np.maximum(local, 0.0) / 0.045)
                        shift_drive += active * drop * clutch
                        load_transient -= active * np.exp(-np.maximum(local, 0.0) / 0.22) * 0.16
                rev = np.clip(base * (1.0 + shift_drive), 42.0, 148.0)
                derivative = np.gradient(rev) * RATE
                load = np.clip(0.34 + np.maximum(derivative, 0.0) / 180.0 + load_transient, 0.16, 1.0)
                motor = np.zeros(length, dtype=np.float64)
                weights = (1.00, 0.57, 0.32, 0.19, 0.105, 0.055)
                for index, (partial, weight) in enumerate(zip((1, 2, 3, 4, 5, 6), weights)):
                    radians = harmonic_phases[index] + 2.0 * math.pi * np.cumsum(rev * partial) / RATE
                    motor += np.sin(radians) * weight
                    harmonic_phases[index] = float(radians[-1] % (2.0 * math.pi))
                exhaust = library.spectral_noise(self.rng, length, 34, 760, -0.72)
                intake = library.spectral_noise(self.rng, length, 95, 1_850, -0.48)
                road = library.spectral_noise(self.rng, length, 240, 3_600, -0.20)
                speed_factor = np.clip((rev - 45.0) / 95.0, 0.0, 1.0)
                mono = (
                    motor * (0.078 + 0.052 * load)
                    + exhaust * (0.045 + 0.055 * load)
                    + intake * (0.018 + 0.050 * load * speed_factor)
                    + road * (0.012 + 0.018 * speed_factor)
                ) * (0.18 + 0.82 * presence)
                mono = library.lowpass(mono, 3_800.0 if character == "yellow" else 3_250.0)
                mono *= library.envelope(
                    length,
                    0.004 if position > start else 0.20,
                    0.004 if block_end < end else 0.55,
                )
                self.add("vehicles", position, library.pan_stereo(mono, pan), event["gain_db"])
                position = block_end

        def mass_swing(self, event: dict) -> None:
            start, end = float(event["start"]), float(event["end"])
            length = round((end - start) * RATE)
            progress = np.linspace(0.0, 1.0, length, endpoint=False)
            texture = int(event.get("texture", 0)) % 3
            proximity = np.power(np.sin(np.pi * np.clip(progress, 0.0, 1.0)), 0.68)
            pressure = library.spectral_noise(self.rng, length, 24, 330, -0.86)
            body_frequency = (46.0, 58.0, 69.0)[texture]
            body = library.oscillator(
                body_frequency * (1.12 - 0.26 * library.smoothstep(progress))
            ) * 0.22
            scrape_high = (920.0, 1_350.0, 1_850.0)[texture]
            scrape = library.spectral_noise(self.rng, length, 75 + texture * 45, scrape_high, -0.55)
            gate_rate = (2.1, 3.7, 1.45)[texture]
            gate = 0.28 + 0.72 * np.square(
                np.clip(np.sin(2.0 * math.pi * gate_rate * np.arange(length) / RATE + texture), 0.0, 1.0)
            )
            resonance = np.sin(
                2.0 * math.pi * ((118.0, 173.0, 242.0)[texture]) * np.arange(length) / RATE
            ) * 0.055
            mono = (pressure * 0.15 + body + scrape * gate * (0.052 + texture * 0.008) + resonance)
            mono = library.lowpass(mono, scrape_high * 1.20)
            mono *= proximity * library.envelope(length, 0.10, 0.28)
            pans = [float(value) for value in event["pan"]]
            pan = np.linspace(pans[0], pans[-1], length)
            self.add("tow", start, library.pan_stereo(mono, pan), event["gain_db"])

        def vehicle_passby(self, event: dict) -> None:
            start, end = float(event["start"]), float(event["end"])
            closest = float(event["closest"])
            length = round((end - start) * RATE)
            absolute = np.arange(length, dtype=np.float64) / RATE + start
            half_width = max(0.12, closest - start, end - closest)
            position = np.clip((absolute - closest) / half_width, -1.0, 1.0)
            proximity = np.exp(-6.4 * position * position)
            character = int(event.get("character", 0)) % 3
            count = max(1, int(event.get("count", 1)))
            frequency = (92.0, 116.0, 137.0)[character] * (
                1.18 - 0.30 * library.smoothstep((position + 1.0) * 0.5)
            )
            engine = library.oscillator(frequency) * 0.20
            engine += library.oscillator(frequency * 2.03, 0.4 + character) * 0.07
            engine += library.oscillator(frequency * 3.01, 1.1) * 0.025
            air = library.spectral_noise(self.rng, length, 180, (2_600, 3_500, 2_950)[character], -0.28)
            wet = library.spectral_noise(self.rng, length, 250, 1_650, -0.48)
            mono = (engine + air * (0.085 + 0.015 * count) + wet * 0.052) * proximity
            mono = library.lowpass(mono, (2_700.0, 3_600.0, 3_050.0)[character])
            mono *= library.envelope(length, 0.03, 0.08)
            pans = [float(value) for value in event["pan"]]
            pan = np.linspace(pans[0], pans[-1], length)
            self.add("effects", start, library.pan_stereo(mono, pan), event["gain_db"])

        def siren(self, event: dict) -> None:
            start, end = float(event["start"]), float(event["end"])
            length = round((end - start) * RATE)
            time_axis = np.arange(length, dtype=np.float64) / RATE
            tone = int(event.get("tone", 0))
            sweep = 0.5 + 0.5 * np.sin(2.0 * math.pi * time_axis / (1.72 + tone * 0.11) + tone)
            low = 410.0 + tone * 36.0
            high = 575.0 + tone * 42.0
            frequency = low + (high - low) * library.smoothstep(sweep)
            horn = library.oscillator(frequency) * 0.19
            horn += library.oscillator(frequency * 1.995, 0.7) * 0.060
            horn += library.oscillator(frequency * 2.99, 0.2) * 0.013
            presence = library.curve(
                length, start, end,
                [float(value) for value in event["presence_times"]],
                [float(value) for value in event["presence"]],
            )
            pan = library.curve(
                length, start, end,
                [float(value) for value in event["pan_times"]],
                [float(value) for value in event["pan"]],
            )
            activity = np.zeros(length, dtype=np.float64)
            for window_start, window_end in event.get("activity_windows", [[start, end]]):
                first = max(0, round((float(window_start) - start) * RATE))
                last = min(length, round((float(window_end) - start) * RATE))
                if last <= first:
                    continue
                activity[first:last] = library.envelope(last - first, 0.15, 0.23)
                self.stats["siren_active_seconds"] += float(window_end) - float(window_start)
            mono = library.lowpass(horn * presence * activity, 1_850.0)
            self.add("effects", start, library.pan_stereo(mono, pan), event["gain_db"])

        def barrier_break(self, event: dict) -> None:
            start = float(event["start"])
            pan = float(event.get("pan", 0.0))
            strength = float(event.get("strength", 0.8))
            count = max(2, int(event.get("count", 4)))
            material = str(event.get("material", "divider")).lower()
            plastic = any(token in material for token in ("water", "plastic", "orange", "works", "bypass", "median"))
            length = round(2.6 * RATE)
            time_axis = np.arange(length, dtype=np.float64) / RATE
            body_start = 104.0 if plastic else 72.0
            body_end = 57.0 if plastic else 44.0
            body = library.oscillator(
                body_start - (body_start - body_end) * library.smoothstep(time_axis / 0.42)
            )
            body *= np.exp(-time_axis * (5.1 if plastic else 4.2)) * (0.25 + strength * 0.28)
            fracture = library.spectral_noise(
                self.rng, length, 120 if plastic else 85, 2_250 if plastic else 2_900, -0.40
            )
            fracture *= np.exp(-time_axis * (8.5 if plastic else 7.2)) * (0.06 + strength * 0.06)
            slam = library.pitch_sample(self.samples["slam_heavy"], 0.88 if plastic else 0.72)
            mono = body + fracture
            mono[:len(slam)] += slam * (0.40 if plastic else 0.58)
            self.add("effects", start, library.pan_stereo(mono, pan), event["gain_db"])
            for index in range(min(count, 14)):
                delay = 0.09 + index * 0.075 + float(self.rng.uniform(0.0, 0.07))
                if plastic:
                    sample_length = round(0.48 * RATE)
                    sample_time = np.arange(sample_length, dtype=np.float64) / RATE
                    sample = library.oscillator(
                        np.full(sample_length, 145.0 + (index % 5) * 28.0, dtype=np.float64)
                    )
                    sample *= np.exp(-sample_time * (9.0 + index * 0.3)) * 0.18
                    sample += library.spectral_noise(self.rng, sample_length, 160, 1_850, -0.35) * np.exp(-sample_time * 15.0) * 0.035
                else:
                    sample = library.pitch_sample(self.samples["metal_short"], 0.78 + (index % 5) * 0.17)
                    sample *= library.envelope(len(sample), 0.001, 0.06) * (0.32 / (1.0 + index * 0.08))
                item_pan = np.clip(pan + self.rng.uniform(-0.55, 0.55), -1.0, 1.0)
                self.add("effects", start + delay, library.pan_stereo(sample, item_pan), event["gain_db"] - 3.0)

        def rollover_ground(self, event: dict) -> None:
            start = float(event["start"])
            end = float(event.get("end", min(DURATION, start + 4.0)))
            pan = float(event.get("pan", 0.0))
            duration = max(0.5, min(7.0, end - start))
            strength = float(event.get("strength", 0.9))
            impact_times = [0.0]
            cursor = 0.42
            while cursor < duration:
                impact_times.append(cursor)
                cursor += min(1.05, 0.42 + 0.12 * len(impact_times))
            for index, delay in enumerate(impact_times):
                length = round(max(0.65, 1.45 - index * 0.09) * RATE)
                time_axis = np.arange(length, dtype=np.float64) / RATE
                frequency = 61.0 + index * 13.0
                thump = library.oscillator(frequency) * np.exp(-time_axis * (4.0 + index * 0.5))
                shell = library.spectral_noise(self.rng, length, 45, 1_650, -0.63)
                shell *= np.exp(-time_axis * (5.0 + index * 0.4))
                sample = library.pitch_sample(
                    self.samples["slam_heavy" if index in (0, len(impact_times) - 1) else "metal_cold"],
                    0.64 + index * 0.10,
                )
                mono = thump * (0.36 + strength * 0.24) + shell * 0.12
                mono[:len(sample)] += sample * max(0.22, 0.62 - index * 0.06)
                item_pan = np.clip(pan + (-0.16 + index * 0.09), -1.0, 1.0)
                self.add("effects", start + delay, library.pan_stereo(mono, item_pan), event["gain_db"] - index * 0.45)
            scrape_length = round(duration * RATE)
            scrape_time = np.arange(scrape_length, dtype=np.float64) / RATE
            scrape = library.spectral_noise(self.rng, scrape_length, 55, 1_900, -0.55)
            gate = 0.25 + 0.75 * np.square(
                np.clip(np.sin(2.0 * math.pi * (3.2 - 1.8 * scrape_time / duration) * scrape_time), 0.0, 1.0)
            )
            scrape *= gate * np.exp(-scrape_time * 0.45) * 0.12
            scrape_pan = np.linspace(pan, np.clip(pan - 0.46, -1.0, 1.0), scrape_length)
            self.add("effects", start + 0.08, library.pan_stereo(scrape, scrape_pan), event["gain_db"] - 2.0)

        def window_break(self, event: dict) -> None:
            start = float(event["start"])
            pan = float(event.get("pan", 0.0))
            count = max(1, int(event.get("count", 4)))
            initial = library.pitch_sample(self.samples["glass_short"], 0.88)
            initial *= library.envelope(len(initial), 0.001, 0.10) * 0.62
            self.add("effects", start, library.pan_stereo(initial, pan), event["gain_db"])
            for index in range(min(20, count * 2 + 4)):
                delay = float(self.rng.uniform(0.035, 1.15))
                source = self.samples["glass_short" if index % 4 == 0 else "glass_tail"]
                shard = library.pitch_sample(source, self.rng.uniform(1.05, 1.92))
                shard *= library.envelope(len(shard), 0.001, 0.06) * self.rng.uniform(0.10, 0.28)
                shard_pan = np.clip(pan + self.rng.uniform(-0.48, 0.48), -1.0, 1.0)
                self.add("effects", start + delay, library.pan_stereo(shard, shard_pan), event["gain_db"] - 5.0)

        def roadside_break(self, event: dict) -> None:
            start = float(event["start"])
            pan = float(event.get("pan", 0.0))
            strength = float(event.get("strength", 0.65))
            length = round(3.1 * RATE)
            time_axis = np.arange(length, dtype=np.float64) / RATE
            pole = library.oscillator(142.0 - 68.0 * library.smoothstep(time_axis / 0.72))
            pole *= np.exp(-time_axis * 2.8) * 0.24
            crack = library.spectral_noise(self.rng, length, 95, 3_200, -0.43)
            crack *= np.exp(-time_axis * 7.4) * (0.07 + strength * 0.07)
            booth = "gate" in event["id"]
            cold = library.pitch_sample(self.samples["glass_short" if booth else "metal_cold"], 1.32 if booth else 0.68)
            if booth:
                pole *= .33
                crack *= 1.44
            mono = pole + crack
            mono[:len(cold)] += cold * 0.46
            self.add("effects", start, library.pan_stereo(mono, pan), event["gain_db"])
            for index, delay in enumerate((0.18, 0.41, 0.78, 1.27, 1.88)):
                sample = library.pitch_sample(self.samples["metal_short"], 0.90 + index * 0.14)
                sample *= library.envelope(len(sample), 0.001, 0.08) * (0.29 - index * 0.035)
                self.add(
                    "effects", start + delay,
                    library.pan_stereo(sample, np.clip(pan + (-0.34 + index * 0.16), -1.0, 1.0)),
                    event["gain_db"] - 4.0,
                )

        def market_break(self, event: dict) -> None:
            start = float(event["start"])
            pan = float(event.get("pan", 0.0))
            count = max(6, int(event.get("count", 24)))
            length = round(2.8 * RATE)
            time_axis = np.arange(length, dtype=np.float64) / RATE
            wood = library.spectral_noise(self.rng, length, 90, 1_650, -0.61)
            wood *= np.exp(-time_axis * 6.4) * 0.12
            plank = library.oscillator(
                118.0 - 58.0 * library.smoothstep(time_axis / 0.62)
            ) * np.exp(-time_axis * 3.8) * 0.32
            slam = library.pitch_sample(self.samples["slam_heavy"], 0.82)
            mono = wood + plank
            mono[:len(slam)] += slam * 0.34
            self.add("effects", start, library.pan_stereo(mono, pan), event["gain_db"])
            # Produce and pallet pieces are many, but their contacts merge into
            # a sparse cascade rather than dozens of identical loud hits.
            for index in range(min(18, max(8, count // 5))):
                delay = float(self.rng.uniform(0.08, 2.25))
                sample_length = round(self.rng.uniform(0.16, 0.38) * RATE)
                sample_time = np.arange(sample_length, dtype=np.float64) / RATE
                frequency = self.rng.uniform(74.0, 210.0)
                soft = library.oscillator(np.full(sample_length, frequency))
                soft *= np.exp(-sample_time * self.rng.uniform(9.0, 18.0)) * self.rng.uniform(0.06, 0.14)
                skin = library.spectral_noise(self.rng, sample_length, 120, 1_100, -0.56)
                soft += skin * np.exp(-sample_time * 22.0) * 0.022
                item_pan = np.clip(pan + self.rng.uniform(-0.60, 0.60), -1.0, 1.0)
                self.add("effects", start + delay, library.pan_stereo(soft, item_pan), event["gain_db"] - 5.0)

        def door_tear(self, event: dict) -> None:
            start = float(event["start"])
            pan = float(event.get("pan", 0.0))
            length = round(2.5 * RATE)
            time_axis = np.arange(length, dtype=np.float64) / RATE
            sheet = np.sin(
                2.0 * math.pi * (132.0 - 72.0 * library.smoothstep(time_axis / 0.85)) * time_axis
            ) * np.exp(-time_axis * 3.0) * 0.31
            rip = library.spectral_noise(self.rng, length, 75, 2_100, -0.57)
            rip *= np.exp(-time_axis * 4.5) * 0.13
            metal = library.pitch_sample(self.samples["metal_cold"], 0.59)
            mono = sheet + rip
            mono[:len(metal)] += metal * 0.58
            self.add("effects", start, library.pan_stereo(mono, pan), event["gain_db"])

        def crash(self, event: dict) -> None:
            start = float(event["start"])
            mass = float(event.get("mass", 1.0))
            pan = float(event.get("pan", 0.0))
            style = event.get("style", "crush")
            if style == "grind":
                length = round(2.9 * RATE)
                time_axis = np.arange(length, dtype=np.float64) / RATE
                body = library.oscillator(
                    63.0 - 24.0 * library.smoothstep(time_axis / 0.52)
                ) * np.exp(-time_axis * 3.4) * 0.34
                fold = library.spectral_noise(self.rng, length, 42, 1_180, -0.68)
                pulses = np.zeros(length, dtype=np.float64)
                for delay, level in ((0.0, 1.0), (0.17, 0.72), (0.39, 0.48), (0.70, 0.30)):
                    local = np.maximum(time_axis - delay, 0.0)
                    pulses += (time_axis >= delay) * level * np.exp(-local * 12.0)
                drag_gate = 0.25 + 0.75 * np.square(
                    np.clip(np.sin(2.0 * math.pi * 3.6 * time_axis + 0.8), 0.0, 1.0)
                )
                drag = library.spectral_noise(self.rng, length, 75, 1_550, -0.52)
                mono = body + fold * pulses * 0.16 + drag * drag_gate * np.exp(-time_axis * 1.85) * 0.095
                metal = library.pitch_sample(self.samples["metal_cold"], 0.77)
                mono[:len(metal)] += metal * 0.30
                mono = library.lowpass(mono, 1_650.0)
                self.add("effects", start, library.pan_stereo(mono, pan), event["gain_db"] - 1.0)
            elif style == "chain":
                length = round(2.7 * RATE)
                time_axis = np.arange(length, dtype=np.float64) / RATE
                body = library.oscillator(76.0 - 21.0 * library.smoothstep(time_axis / 0.30))
                body *= np.exp(-time_axis * 5.8) * 0.25
                fracture = library.spectral_noise(self.rng, length, 280, 7_800, -0.05)
                fracture *= np.exp(-time_axis * 10.5) * 0.075
                metal = library.pitch_sample(self.samples["metal_short"], 1.24)
                mono = body + fracture
                mono[:len(metal)] += metal * 0.34
                self.add("effects", start, library.pan_stereo(mono, pan), event["gain_db"] - 2.0)
                for index, delay in enumerate((0.025, 0.17, 0.41, 0.78)):
                    source = self.samples["glass_short" if index < 2 else "glass_tail"]
                    glass = library.pitch_sample(source, (1.38, 1.08, 1.62, 1.24)[index])
                    glass *= library.envelope(len(glass), 0.001, 0.07) * (0.44 - index * 0.055)
                    glass_pan = np.clip(pan + (-0.32 + index * 0.22), -1.0, 1.0)
                    self.add("effects", start + delay, library.pan_stereo(glass, glass_pan), event["gain_db"] - 4.0)
            else:
                length = round((4.0 if style == "crush" else 4.8) * RATE)
                time_axis = np.arange(length, dtype=np.float64) / RATE
                if style == "vault":
                    sub_frequency = 43.0 - 22.0 * library.smoothstep(time_axis / 0.62)
                    sub_level, decay = 0.74, 2.0
                    sheet_frequency = 67.0
                    sample_pitch = 0.50
                else:
                    sub_frequency = 48.0 - 17.0 * library.smoothstep(time_axis / 0.48)
                    sub_level, decay = 0.62, 2.35
                    sheet_frequency = 91.0
                    sample_pitch = 0.58
                sub = library.oscillator(sub_frequency) * np.exp(-time_axis * decay) * sub_level
                shell = np.sin(
                    2.0 * math.pi
                    * (sheet_frequency - 19.0 * library.smoothstep(time_axis / 0.62))
                    * time_axis
                ) * np.exp(-time_axis * 3.25) * 0.27
                tear = library.spectral_noise(self.rng, length, 38, 1_050, -0.73)
                tear *= np.exp(-time_axis * 3.6) * 0.17
                slam = library.pitch_sample(self.samples["slam_heavy"], sample_pitch)
                cold = library.pitch_sample(self.samples["metal_cold"], 0.61 if style == "crush" else 0.54)
                mono = sub + shell + tear
                mono[:len(slam)] += slam * (0.92 if style == "crush" else 1.0)
                cold_first = round(0.055 * RATE)
                cold_count = min(len(cold), len(mono) - cold_first)
                mono[cold_first:cold_first + cold_count] += cold[:cold_count] * 0.36
                self.add("effects", start, library.pan_stereo(mono, pan), event["gain_db"])
                # The first body impact tears and then drags.  It deliberately
                # avoids the bright glass layer used for the chain reaction.
                scrape_length = round(1.75 * RATE)
                scrape_time = np.arange(scrape_length, dtype=np.float64) / RATE
                scrape = library.spectral_noise(self.rng, scrape_length, 68, 1_420, -0.59)
                scrape_gate = 0.22 + 0.78 * np.square(
                    np.clip(np.sin(2 * math.pi * 3.15 * scrape_time + 0.4), 0.0, 1.0)
                )
                scrape *= scrape_gate * np.exp(-scrape_time * 1.65) * 0.12
                self.add(
                    "effects", start + 0.18,
                    library.pan_stereo(scrape, np.linspace(pan, np.clip(pan - 0.36, -1.0, 1.0), scrape_length)),
                    event["gain_db"] - 2.5,
                )
                if style == "vault" and event.get("glass"):
                    glass = library.pitch_sample(self.samples["glass_short"], 0.92)
                    glass *= library.envelope(len(glass), 0.001, 0.10) * 0.26
                    self.add("effects", start + 0.21, library.pan_stereo(glass, pan + 0.16), event["gain_db"] - 7.0)
            self.stats["crash_count"] += 1

    return SwitchyardRenderer


def local_pan(state: np.ndarray, frame: int, point: object, fallback_body: int | None = None) -> float:
    """Project a world point into the tow pair's instantaneous lateral frame."""
    frame = int(np.clip(frame, 0, len(state) - 1))
    heroes = state[frame, :2, :2]
    centre = heroes.mean(axis=0)
    lateral = heroes[1] - heroes[0]
    norm = float(np.linalg.norm(lateral))
    if norm < 0.25:
        yaw = float(np.mean(state[frame, :2, 3]))
        lateral = np.array((math.cos(yaw), -math.sin(yaw)), dtype=np.float64)
    else:
        lateral = lateral / norm
    if isinstance(point, (list, tuple, np.ndarray)) and len(point) >= 2:
        position = np.asarray(point[:2], dtype=np.float64)
        if not np.all(np.isfinite(position)) or np.linalg.norm(position) < 1.0e-5:
            position = None
    else:
        position = None
    if position is None and fallback_body is not None and 0 <= fallback_body < state.shape[1]:
        position = state[frame, fallback_body, :2]
    if position is None:
        return 0.0
    return float(np.clip(np.dot(position - centre, lateral) / 11.0, -0.86, 0.86))


def build_timeline(analysis: dict, arrays: dict) -> dict:
    state, tension, speed, times = arrays["state"], arrays["tension"], arrays["speed"], arrays["times"]
    events: list[dict] = [
        {"id": "continuous-city", "kind": "city_ambience", "start": 0.0, "end": DURATION, "gain_db": -14.5},
    ]
    turn_starts = [float(item[0]) for item in analysis["vault_swing_ranges"]]
    for body, name, character, gain in ((0, "gold", "yellow", -6.7), (1, "blue", "blue", -7.1)):
        speed_curve = np.asarray(sample_curve(speed[:, body], times))
        base = np.clip(48.0 + speed_curve * (2.25 if body == 0 else 2.08), 52.0, 129.0)
        presence = np.clip(0.24 + speed_curve / 34.0, 0.24, 1.0)
        separation = np.linalg.norm(state[:, 1, :2] - state[:, 0, :2], axis=1)
        signed_separation = separation * (-1.0 if body == 0 else 1.0)
        pan = np.clip(np.asarray(sample_curve(signed_separation / 7.2, times)), -0.62, 0.62)
        shifts = [
            {"time": value + body * 0.11, "kind": "down", "amount": 0.15 + (index % 3) * 0.025}
            for index, value in enumerate(turn_starts)
            if 2.0 < value < 62.0
        ]
        shifts.extend([
            {"time": 8.15 + body * 0.09, "kind": "up", "amount": 0.12},
            {"time": 13.10 + body * 0.12, "kind": "up", "amount": 0.10},
            {"time": 47.20 + body * 0.10, "kind": "up", "amount": 0.13},
        ])
        events.append({
            "id": f"{name}-engine", "kind": "engine", "start": 0.0, "end": DURATION,
            "gain_db": gain, "character": character, "key_times": times.tolist(),
            "base_hz": base.round(5).tolist(), "presence": presence.round(5).tolist(),
            "pan": pan.round(5).tolist(), "shift_times": sorted(shifts, key=lambda item: item["time"]),
        })
    vault_speed = speed[:, 2]
    relative_vault_x = state[:, 2, 0] - state[:, :2, 0].mean(axis=1)
    events.append({
        "id": "physical-vault-and-cables", "kind": "tow_system", "start": 0.0, "end": DURATION,
        "gain_db": -12.1, "key_times": times.tolist(),
        "speed": np.clip(np.asarray(sample_curve(vault_speed / 30.0, times)), 0.18, 1.15).round(5).tolist(),
        "pan": np.clip(np.asarray(sample_curve(relative_vault_x / 7.0, times)), -0.80, 0.80).round(5).tolist(),
    })
    events.append({"id": "wet-road-speed", "kind": "wet_spray", "start": 0.20, "end": 63.1, "gain_db": -15.0, "pan": [-0.35, 0.34]})

    for number, when in enumerate(analysis["tension_peak_seconds"]):
        if when < 0.1 or when > 63.0:
            continue
        index = min(len(tension) - 1, round(when * PHYSICS_RATE))
        ratio = float(np.max(tension[index]) / max(np.percentile(tension, 98), 1.0))
        events.append({
            "id": f"cable-load-{number:02d}", "kind": "cable_strain", "start": when,
            "gain_db": -5.0 + min(ratio, 1.3) * 2.0, "pan": float(np.clip(relative_vault_x[index] / 8.0, -0.75, 0.75)),
            "size": float(np.clip(0.45 + ratio * 0.45, 0.45, 1.0)),
        })

    junction_windows = [(float(item[0]), float(item[1])) for item in analysis["junction_ranges"]]
    for number, (start, end, integrated_yaw) in enumerate(analysis["junction_ranges"]):
        events.append({
            "id": f"physical-junction-{number:02d}", "kind": "junction_turn",
            "start": max(0.0, float(start) - 0.12), "end": min(float(end) + 0.32, DURATION),
            "gain_db": -5.6, "pan": [-0.68, 0.62],
            "strength": float(np.clip(float(integrated_yaw) / 1.5, 0.45, 1.0)),
        })
    remaining_drifts = [
        pair for pair in analysis["drift_ranges"]
        if not any(min(float(pair[1]), end) - max(float(pair[0]), start) > 0.20
                   for start, end in junction_windows)
    ]
    for number, (start, end) in enumerate(remaining_drifts[:4]):
        events.append({
            "id": f"physical-drift-{number:02d}", "kind": "tire_drift", "start": start,
            "end": min(end + 0.18, DURATION), "gain_db": -8.0, "pan": [-0.62, 0.56],
        })
    collision_times_for_swings = [float(item["t"]) for item in analysis["collision_events"]]
    selected_swings = [
        (number, pair)
        for number, pair in enumerate(analysis["vault_swing_ranges"])
        if number in (0, 1, 4, 5, 6)
        or any(pair[0] - 0.2 <= when <= pair[1] + 0.9 for when in collision_times_for_swings)
    ]
    for number, (start, end) in selected_swings:
        if end - start < 0.40:
            continue
        events.append({
            "id": f"physical-vault-swing-{number:02d}", "kind": "mass_swing", "start": start,
            "end": min(end + 0.18, DURATION), "gain_db": -4.5, "pan": [-0.82, 0.84],
            "texture": number % 3,
        })

    police_speed = speed[:, 3:].max(axis=1)
    moving = np.flatnonzero(police_speed > 4.0)
    siren_start = max(0.5, moving[0] / PHYSICS_RATE) if moving.size else 5.0
    siren_end = min(61.5, moving[-1] / PHYSICS_RATE) if moving.size else 59.0
    activity = []
    cursor = siren_start
    while cursor + 0.8 < siren_end:
        activity.append([round(cursor, 3), round(min(cursor + 1.15, siren_end), 3)])
        cursor += 3.9
    events.append({
        "id": "physical-police-sirens", "kind": "siren", "start": siren_start, "end": siren_end,
        "gain_db": -20.5, "tone": 1, "pan_times": [siren_start, (siren_start + siren_end) / 2, siren_end],
        "pan": [-0.68, 0.38, -0.50], "presence_times": [siren_start, (siren_start + siren_end) / 2, siren_end],
        "presence": [0.08, 0.42, 0.04], "activity_windows": activity,
    })
    distant_activity = [
        [round(max(siren_start, first + 1.85), 3), round(min(siren_end, last + 2.15), 3)]
        for first, last in activity
        if max(siren_start, first + 1.85) < min(siren_end, last + 2.15)
    ]
    events.append({
        "id": "physical-police-sirens-distant", "kind": "siren", "start": siren_start, "end": siren_end,
        "gain_db": -26.0, "tone": 0, "pan_times": [siren_start, (siren_start + siren_end) / 2, siren_end],
        "pan": [0.58, -0.30, 0.46], "presence_times": [siren_start, (siren_start + siren_end) / 2, siren_end],
        "presence": [0.10, 0.30, 0.06], "activity_windows": distant_activity,
    })
    passby_groups: list[list[dict]] = []
    for item in analysis["passbys"]:
        if passby_groups and float(item["t"]) - float(passby_groups[-1][-1]["t"]) <= 0.62:
            passby_groups[-1].append(item)
        else:
            passby_groups.append([item])
    for number, group in enumerate(passby_groups[:6]):
        when = float(np.mean([float(item["t"]) for item in group]))
        start, end = max(0.0, when - 0.75), min(DURATION, when + 0.75)
        events.append({
            "id": f"physical-passby-{number:02d}", "kind": "vehicle_passby", "start": start,
            "end": end, "closest": when, "gain_db": -6.0, "count": len(group), "character": number % 3,
            "pan": [-0.92, 0.92] if number % 2 == 0 else [0.92, -0.92],
        })

    collision_events = analysis["collision_events"]
    tow_contacts = []
    external_contacts = []
    for item in collision_events:
        participants = {item.get("a"), item.get("b")}
        if 2 in participants and participants.issubset({0, 1, 2, None}):
            tow_contacts.append(item)
        else:
            external_contacts.append(item)
    tow_groups: list[list[dict]] = []
    for item in tow_contacts:
        if tow_groups and float(item["t"]) - float(tow_groups[-1][-1]["t"]) <= 2.0:
            tow_groups[-1].append(item)
        else:
            tow_groups.append([item])
    # A sustained truck-to-vault rub can emit many MuJoCo contact records. One
    # strongest cue per turn is enough. External vehicle contacts stay distinct.
    representative_tow = [
        max(group, key=lambda item: float(item.get("impulse", 0.0)))
        for group in tow_groups
    ]
    candidate_collisions = external_contacts + representative_tow
    ranked_collisions = sorted(
        candidate_collisions,
        key=lambda item: (
            2 in {item.get("a"), item.get("b")},
            float(item.get("impulse", 0.0)),
        ),
        reverse=True,
    )[:18]
    audible_collisions = sorted(ranked_collisions, key=lambda item: float(item["t"]))
    analysis["sounded_collision_events"] = audible_collisions
    max_impulse = max([float(item["impulse"]) for item in audible_collisions] + [1.0])
    crash_times = []
    previous_collision = -10.0
    previous_participants: set[int | None] = set()
    for number, item in enumerate(audible_collisions):
        when = float(item["t"])
        mass = float(np.clip(0.45 + 0.55 * math.sqrt(max(0.0, item["impulse"]) / max_impulse), 0.45, 1.0))
        participants = (item.get("a"), item.get("b"))
        frame = min(len(state) - 1, round(when * PHYSICS_RATE))
        fallback = next((int(value) for value in participants if value is not None), 2)
        pan = local_pan(state, frame, item.get("point"), fallback)
        glass = any(value is not None and int(value) >= 3 for value in participants)
        current_participants = set(participants)
        tow_internal = 2 in current_participants and current_participants.issubset({0, 1, 2, None})
        vault_police = 2 in current_participants and any(
            value is not None and int(value) >= 3 for value in current_participants
        )
        if tow_internal:
            crash_style = "grind"
        elif vault_police:
            crash_style = "vault"
        elif when - previous_collision < 0.35 and current_participants == previous_participants:
            crash_style = "grind"
        elif when - previous_collision < 0.75:
            crash_style = "chain"
        elif 2 in participants:
            crash_style = "vault"
        else:
            crash_style = "crush"
        events.append(
            {"id": f"physical-crash-{number:02d}", "kind": "crash", "start": when, "gain_db": -2.8 + mass,
             "pan": pan, "mass": mass, "glass": glass, "style": crash_style}
        )
        if crash_style == "chain":
            events.extend((
                {"id": f"physical-glass-land-{number:02d}", "kind": "glass_land",
                 "start": min(63.6, when + 0.28), "end": min(64.0, when + 1.02),
                 "gain_db": -9.0, "pan": [max(-1.0, pan - 0.25), min(1.0, pan + 0.25)]},
                {"id": f"physical-debris-{number:02d}", "kind": "debris_field",
                 "start": min(63.5, when + 0.12), "end": min(64.0, when + 1.15),
                 "gain_db": -14.0, "pan": [max(-1.0, pan - 0.3), min(1.0, pan + 0.3)]},
            ))
        elif crash_style in ("vault", "crush"):
            events.extend((
                {"id": f"physical-fold-{number:02d}", "kind": "body_fold", "start": min(63.8, when + 0.09),
                 "gain_db": -6.0, "pan": pan, "size": mass},
                {"id": f"physical-debris-{number:02d}", "kind": "debris_field", "start": min(63.5, when + 0.12),
                 "end": min(64.0, when + 1.65), "gain_db": -10.0,
                 "pan": [max(-1.0, pan - 0.3), min(1.0, pan + 0.3)]},
            ))
        crash_times.append(when)
        previous_collision = when
        previous_participants = current_participants

    sections = [
        (0.0, 8.0, (0.38, 0.60), (82, 98), 0),
        (8.0, 20.0, (0.58, 0.82), (102, 126), 2),
        (20.0, 34.0, (0.78, 1.00), (126, 154), 0),
        (34.0, 47.0, (0.72, 0.94), (118, 150), -2),
        (47.0, 58.0, (0.90, 1.00), (142, 164), 5),
        (58.0, 64.0, (0.74, 0.18), (128, 66), 0),
    ]
    duck_windows = []
    for when in crash_times:
        duck_windows.append({
            "start": max(0.0, when - 0.20), "end": when, "gain_db": -12.0,
            "fade_in": 0.15, "fade_out": 0.008, "stems": ["ambience", "vehicles", "tow", "effects", "score", "h3"],
        })
    return {
        "schema": "switchyard-base-sound-timeline-v1", "title": "双索·十字封锁", "duration_seconds": DURATION,
        "frame_rate": 24, "total_frames": 1536, "sample_rate": RATE, "seed": 271217,
        "mix": {"target_lufs": -16.0, "target_true_peak_dbtp": -1.5, "target_lra_lu": 11.0,
                "cabin_windows": [], "duck_windows": duck_windows},
        "score": {
            "root_midi": 38, "motif_intervals": [0, 3, 7, 5, 10, 7, 3, 5],
            "sections": [{"start": a, "end": b, "energy": list(e), "bpm": list(bpm), "transpose": tr}
                         for a, b, e, bpm, tr in sections],
            "accent_times": sorted(set(round(value, 4) for value in analysis["tension_peak_seconds"] + crash_times)),
        },
        "events": sorted(events, key=lambda event: (float(event["start"]), event["id"])),
    }


def add_switchyard_events(timeline: dict, analysis: dict, arrays: dict, impacts: list[dict]) -> dict:
    """Layer breakaway props and physically observed rollovers over the base chase."""
    events = list(timeline["events"])
    duck_windows = list(timeline["mix"]["duck_windows"])
    impact_max = max([item["impulse"] for item in impacts] + [1.0])
    for number, item in enumerate(impacts):
        when = float(item["t"])
        frame = min(len(arrays["state"]) - 1, round(when * PHYSICS_RATE))
        physical_pan = local_pan(arrays["state"], frame, item.get("point"), 2)
        strength = float(np.clip(
            0.42 + 0.58 * math.sqrt(max(0.0, item["impulse"]) / impact_max),
            0.42, 1.0,
        ))
        common = {
            "id": f"breakaway-{number:03d}-{item['id']}",
            "start": when,
            "pan": physical_pan,
            "strength": strength,
            "count": item["count"],
            "material": item["material"],
            "gain_db": -5.0 + strength * 2.5,
        }
        if item["kind"] == "barrier":
            common["kind"] = "barrier_break"
            if item["material"] == "median": common["gain_db"] -= 6.
        elif item["kind"] == "market":
            common["kind"] = "market_break"
        elif item["kind"] in ("shelter", "gate"):
            common["kind"] = "roadside_break"
        elif item["kind"] == "rollover":
            common.update({"kind": "rollover_ground", "end": min(DURATION, max(when + 0.5, item["end"]))})
        elif item["kind"] == "window":
            common["kind"] = "window_break"
        elif item["kind"] == "door":
            common["kind"] = "door_tear"
        else:
            common["kind"] = "roadside_break"
        events.append(common)
        if item["kind"] in ("shelter", "gate") or "toll" in item["material"]:
            events.append({
                "id": f"breakaway-{number:03d}-{item['id']}-glass",
                "kind": "window_break", "start": min(63.8, when + 0.10),
                "pan": np.clip(physical_pan + 0.12, -1.0, 1.0),
                "strength": strength, "count": max(6, item["count"]),
                "gain_db": -4.5,
            })
        if item["kind"] == "rollover":
            events.extend((
                {
                    "id": f"breakaway-{number:03d}-{item['id']}-window",
                    "kind": "window_break", "start": min(63.8, when + 0.19),
                    "pan": np.clip(physical_pan + 0.15, -1.0, 1.0),
                    "strength": strength, "count": 6, "gain_db": -5.5,
                },
                {
                    "id": f"breakaway-{number:03d}-{item['id']}-door",
                    "kind": "door_tear", "start": min(63.8, when + 0.43),
                    "pan": np.clip(physical_pan - 0.10, -1.0, 1.0),
                    "strength": strength, "count": 1, "gain_db": -5.0,
                },
            ))
        if strength >= 0.70:
            duck_windows.append({
                "start": max(0.0, when - 0.16), "end": when,
                "gain_db": -8.0 - strength * 4.0, "fade_in": 0.11, "fade_out": 0.008,
                "stems": ["ambience", "vehicles", "tow", "effects", "score", "h3"],
            })

    state = arrays["state"]
    explicit_rolls = [item["t"] for item in impacts if item["kind"] == "rollover"]
    for number, rollover in enumerate(analysis["rollover_ranges"]):
        start = float(rollover["start"])
        if any(abs(start - value) < 0.8 for value in explicit_rolls):
            continue
        body = int(rollover["body"])
        frame = min(len(state) - 1, round(start * PHYSICS_RATE))
        pan = float(np.clip(state[frame, body, 0] / 13.0, -0.85, 0.85))
        end = min(DURATION, max(start + 1.0, float(rollover["end"]) + 0.7))
        strength = float(np.clip(rollover["max_attitude_rad"] / math.pi, 0.55, 1.0))
        events.extend((
            {
                "id": f"physical-rollover-{number:02d}", "kind": "rollover_ground",
                "start": start, "end": end, "gain_db": -3.0, "pan": pan, "strength": strength,
            },
            {
                "id": f"physical-roll-window-{number:02d}", "kind": "window_break",
                "start": min(63.8, start + 0.22), "gain_db": -6.0,
                "pan": np.clip(pan + 0.16, -1.0, 1.0), "count": 5, "strength": strength,
            },
            {
                "id": f"physical-roll-door-{number:02d}", "kind": "door_tear",
                "start": min(63.8, start + 0.46), "gain_db": -5.0,
                "pan": np.clip(pan - 0.10, -1.0, 1.0), "strength": strength,
            },
        ))
        duck_windows.append({
            "start": max(0.0, start - 0.18), "end": start,
            "gain_db": -12.0, "fade_in": 0.13, "fade_out": 0.008,
            "stems": ["ambience", "vehicles", "tow", "effects", "score", "h3"],
        })

    # These windows follow the approved 24 fps editorial table. Only the two
    # genuinely high cameras attenuate nearby engines and impacts. Roadside,
    # wheel and fly-by inserts keep the close physical perspective.
    for begin, end, db in [(26.792, 28.708, -5.8), (41.667, 43.500, -10.5),
                           (44.000, 45.750, -5.0)]:
        duck_windows.append({
            "start": begin, "end": end, "gain_db": db,
            "fade_in": .19, "fade_out": .19,
            "stems": ["tow", "vehicles", "ambience", "effects", "h3"],
        })
    timeline["schema"] = "switchyard-sound-timeline-v1"
    timeline["title"] = "双索·十字封锁"
    timeline["events"] = sorted(events, key=lambda event: (float(event["start"]), event["id"]))
    timeline["mix"]["duck_windows"] = sorted(
        duck_windows, key=lambda event: (float(event["start"]), float(event["end"]))
    )
    return timeline


def h3_segments() -> list[dict]:
    selections = (
        ("takes/mass.mp4", 0.0, 0.0, 7.5, -33.0, -0.05),
        ("takes/armada.mp4", 0.0, 8.0, 8.0, -34.0, 0.10),
        ("takes/sweep.mp4", 0.0, 20.0, 8.0, -32.0, -0.08),
        ("takes/merge.mp4", 0.0, 32.0, 8.0, -34.0, 0.08),
        ("takes/skate.mp4", 0.0, 44.0, 8.0, -32.0, 0.02),
        ("takes/curve.mp4", 0.0, 54.0, 6.0, -33.0, -0.04),
        ("takes/escape.mp4", 0.0, 60.0, 4.0, -34.0, 0.0),
    )
    source_root = ROOT / "research/2026-12-17-crosshaul"
    return [
        {"source": str(source_root / source), "source_in": source_in, "timeline_start": start,
         "duration": duration, "gain_db": gain, "pan": pan, "lowpass_hz": 1_050.0}
        for source, source_in, start, duration, gain, pan in selections
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--physics", type=Path, default=DEFAULT_PHYSICS)
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--impact-events", type=Path, default=DEFAULT_IMPACTS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--runtime-dir", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--without-h3", action="store_true")
    args = parser.parse_args()
    started = time.monotonic()
    library = load_library()
    analysis, arrays = analyze_physics(args.physics, args.events)
    impact_events = load_impact_events(args.impact_events)
    timeline = add_switchyard_events(build_timeline(analysis, arrays), analysis, arrays, impact_events)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    args.runtime_dir.mkdir(parents=True, exist_ok=True)
    samples, sample_receipt = library.load_samples()
    renderer = renderer_class(library)(DURATION, int(timeline["seed"]), samples)
    for event in timeline["events"]:
        renderer.render_event(event)
    renderer.render_score(timeline["score"], gain_db=-13.0)
    h3_receipt = []
    if not args.without_h3:
        for segment in h3_segments():
            h3_receipt.append(renderer.h3_segment(segment))
    else:
        # Duck-window definitions include the optional H3 texture stem. Keep a
        # silent placeholder so deterministic no-H3 validation uses one path.
        renderer.stems["h3"] = np.zeros((renderer.length, 2), dtype=np.float32)
    renderer.apply_duck_windows(timeline["mix"]["duck_windows"])

    stem_paths = {}
    for name, audio in renderer.stems.items():
        if not np.any(audio):
            continue
        raw = args.runtime_dir / f"stem-{name}.wav"
        library.write_pcm32(raw, audio)
        destination = args.output_dir / f"stem-{name}.flac"
        library.run([*library.FFMPEG, "-y", "-i", str(raw), "-ar", str(RATE), "-ac", "2",
                     "-c:a", "flac", "-compression_level", "8", str(destination)])
        stem_paths[name] = destination
    premix = sum((audio for audio in renderer.stems.values()), np.zeros((renderer.length, 2), dtype=np.float32))
    peak = float(np.max(np.abs(premix)))
    if peak > 0.96:
        premix *= 0.96 / peak
    premaster = args.runtime_dir / "premaster.wav"
    library.write_pcm32(premaster, premix)
    mix_wav = args.output_dir / "mix.wav"
    normalization = library.normalize(premaster, mix_wav, -16.0, -1.5, 11.0)
    mix_m4a = args.output_dir / "mix.m4a"
    library.run([*library.FFMPEG, "-y", "-i", str(mix_wav), "-ar", str(RATE), "-ac", "2",
                 "-c:a", "aac", "-b:a", "320k", str(mix_m4a)])
    crash_wav = args.output_dir / "crash.wav"
    source_first = round(CRASH_FIRST_120HZ / PHYSICS_RATE * RATE)
    source_end = round(CRASH_END_120HZ / PHYSICS_RATE * RATE)
    crash_seconds = (CRASH_END_120HZ - CRASH_FIRST_120HZ) / CRASH_PLAYBACK_FPS
    # The primary layer follows the native 120 Hz images at 24 fps, including
    # the physical pitch drop. A quieter pitch-preserving high band keeps glass,
    # tearing sheet metal and gravel intelligible at five-times slow motion.
    crash_filter = (
        f"[0:a]atrim=start_sample={source_first}:end_sample={source_end},"
        "asetpts=PTS-STARTPTS,asplit=2[mass][detail];"
        "[mass]asetrate=9600,aresample=48000,"
        "highpass=f=28,lowpass=f=11500,volume=1.0dB[m];"
        "[detail]atempo=0.5,atempo=0.5,atempo=0.8,"
        "highpass=f=720,lowpass=f=14500,volume=-9.5dB[d];"
        f"[m][d]amix=inputs=2:duration=longest:normalize=0,"
        f"apad=whole_dur={crash_seconds:.9f},atrim=duration={crash_seconds:.9f},"
        f"afade=t=in:st=0:d=0.025,afade=t=out:st={crash_seconds - 0.15:.9f}:d=0.15,"
        "alimiter=limit=0.84:level=0:latency=1[out]"
    )
    library.run([*library.FFMPEG, "-y", "-i", str(mix_wav), "-filter_complex", crash_filter,
                 "-map", "[out]", "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s24le",
                 str(crash_wav)])
    outputs = {}
    for path in [*stem_paths.values(), mix_wav, mix_m4a, crash_wav]:
        outputs[path.name] = {"bytes": path.stat().st_size, "sha256": sha256(path)}
    physics_resolved = args.physics.resolve()
    events_resolved = args.events.resolve()
    impacts_resolved = args.impact_events.resolve()
    physics_label = str(physics_resolved.relative_to(ROOT)) if physics_resolved.is_relative_to(ROOT) else str(physics_resolved)
    events_label = str(events_resolved.relative_to(ROOT)) if events_resolved.is_relative_to(ROOT) else str(events_resolved)
    impacts_label = str(impacts_resolved.relative_to(ROOT)) if impacts_resolved.is_relative_to(ROOT) else str(impacts_resolved)
    receipt = {
        "schema": "switchyard-sound-build-v1", "duration_seconds": DURATION, "sample_rate": RATE,
        "channels": 2, "dialogue_free": True, "reference_film_audio_used": False,
        "physics": {"state": physics_label, "sha256": sha256(args.physics),
                    "events": events_label,
                    "events_sha256": sha256(args.events) if args.events.is_file() else None},
        "impact_events": {
            "path": impacts_label,
            "sha256": sha256(args.impact_events) if args.impact_events.is_file() else None,
            "normalized": impact_events,
        },
        "crash_playback": {
            "source_frame_rate": PHYSICS_RATE,
            "source_first_inclusive": CRASH_FIRST_120HZ,
            "source_end_exclusive": CRASH_END_120HZ,
            "playback_frame_rate": CRASH_PLAYBACK_FPS,
            "output_frames": CRASH_END_120HZ - CRASH_FIRST_120HZ,
            "duration_seconds": crash_seconds,
            "pitch_preserving_detail_layer_db": -9.5,
        },
        "analysis": analysis, "timeline": timeline, "render_stats": renderer.stats,
        "cc0_samples_used": sample_receipt, "h3_engine": h3_receipt,
        "normalization": normalization, "outputs": outputs,
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (HERE / "build.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"outputs": outputs, "normalization": normalization, "analysis": analysis}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
