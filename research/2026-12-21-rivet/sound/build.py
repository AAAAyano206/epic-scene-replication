#!/usr/bin/env python3
"""Build the 300-second Rivet chase soundtrack from a deterministic event ledger."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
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
DURATION = 300.0
COLLISION_START = 268.041666667
RUNTIME = ROOT / ".runtime/rivet/sound"
LIBRARY = ROOT / "research/2026-12-17-crosshaul/sound/build.py"
RECOIL = ROOT / "research/2026-12-21-recoil/solve/report.json"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_library():
    spec = importlib.util.spec_from_file_location("rivet_audio_library", LIBRARY)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load audio library: {LIBRARY}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def renderer_class(library):
    """Keep long post-release metal contacts irregular and weighty."""

    class RivetRenderer(library.Renderer):
        def released_vault_scrape(self, row: dict) -> None:
            start, end = float(row["start"]), float(row["end"])
            length = round((end - start) * RATE)
            seconds = np.arange(length, dtype=np.float64) / RATE
            speed = np.square(np.clip(1.0 - seconds / max(end - start, 0.001), 0.0, 1.0))
            pressure = library.spectral_noise(self.rng, length, 38, 840, -0.72)
            grit = library.spectral_noise(self.rng, length, 180, 4_800, -0.30)
            gate = 0.28 + 0.38 * np.square(np.sin(2.0 * np.pi * (2.4 + 0.11 * seconds) * seconds + 0.4))
            body = library.oscillator(52.0 + 13.0 * speed) * 0.11
            mono = (pressure * 0.13 + grit * 0.035 * gate + body) * speed
            mono *= library.envelope(length, 0.04, 0.55)
            pans = [float(value) for value in row["pan"]]
            pan = np.linspace(pans[0], pans[-1], length)
            self.add("tow", start, library.pan_stereo(mono, pan), row["gain_db"])
            # Unequal gaps avoid a loop-like rail joint rhythm as the vault slows.
            gaps = (0.19, 0.33, 0.51, 0.27, 0.72, 0.43, 0.88, 0.36)
            when = start + 0.13
            index = 0
            while when < end - 0.12:
                source = self.samples["metal_short" if index % 3 else "metal_cold"]
                sample = library.pitch_sample(source, 0.77 + 0.09 * (index % 5))
                progress = (when - start) / (end - start)
                sample *= library.envelope(len(sample), 0.001, 0.09) * (0.23 * (1.0 - progress) + 0.045)
                local_pan = float(np.interp(when, [start, end], pans))
                self.add("tow", when, library.pan_stereo(sample, local_pan), row["gain_db"] - 1.5)
                when += gaps[index % len(gaps)] * (1.0 + 0.85 * progress)
                index += 1

    return RivetRenderer


def event(identifier: str, kind: str, start: float, end: float | None = None, **values) -> dict:
    row = {"id": identifier, "kind": kind, "start": round(start, 9), **values}
    if end is not None:
        row["end"] = round(end, 9)
    return row


def engine_event(character: str, phase: float) -> dict:
    key_times = np.arange(0.0, DURATION + 0.001, 6.0)
    # A slow dramatic envelope sits underneath the smaller throttle changes.
    section_energy = np.interp(
        key_times,
        [0, 24, 60, 105, 150, 200, 236, COLLISION_START, 274, 300],
        [0.42, 0.67, 0.78, 0.86, 0.70, 0.88, 0.98, 0.94, 0.82, 0.35],
    )
    throttle = (
        np.sin(key_times * 0.113 + phase) * 0.11
        + np.sin(key_times * 0.037 + phase * 1.7) * 0.06
    )
    base = 64.0 + 60.0 * np.clip(section_energy + throttle, 0.25, 1.0)
    presence = np.clip(section_energy + 0.08 * np.sin(key_times * 0.17 + phase), 0.18, 1.0)
    pan = np.clip(
        (-0.26 if character == "yellow" else 0.26)
        + 0.16 * np.sin(key_times * 0.061 + phase),
        -0.56,
        0.56,
    )
    return event(
        f"{character}-pickup",
        "engine",
        0.0,
        299.5,
        character=character,
        gain_db=-9.0 if character == "yellow" else -9.6,
        key_times=key_times.round(6).tolist(),
        base_hz=base.round(6).tolist(),
        presence=presence.round(6).tolist(),
        pan=pan.round(6).tolist(),
    )


def siren_windows(first: float, last: float, offset: float, span: float) -> list[list[float]]:
    starts = np.arange(first + offset, last, 5.9)
    return [[round(float(value), 4), round(float(min(value + span, last)), 4)] for value in starts]


def build_timeline(report: dict) -> dict:
    physical = report["events"]
    event_time = lambda name: COLLISION_START + physical[name] / 120.0
    release = event_time("release")
    hook_ground = event_time("left_hook_ground")
    rows = [
        event("city-bed", "city_ambience", 0.0, 300.0, gain_db=-5.5),
        engine_event("yellow", 0.21),
        engine_event("blue", 1.17),
        event(
            "vault-ground-system", "tow_system", 0.0, release, gain_db=-5.8,
            key_times=[0, 12, 24, 60, 105, 150, 200, 236, COLLISION_START, 274, release],
            speed=[0.14, 0.46, 0.72, 0.84, 0.94, 0.78, 0.92, 1.0, 0.96, 0.90, 0.72],
            pan=[0.0, -0.10, 0.09, -0.14, 0.18, -0.20, 0.12, -0.17, 0.15, 0.0, -0.08],
        ),
        event("road-spray-a", "wet_spray", 0.2, 72.0, gain_db=-18.5, pan=[-0.35, 0.33]),
        event("road-spray-b", "wet_spray", 91.0, 149.2, gain_db=-19.0, pan=[0.28, -0.32]),
        event("road-spray-c", "wet_spray", 200.0, 267.9, gain_db=-17.8, pan=[-0.24, 0.35]),
        event("industrial-underpass", "underpass", 150.0, 200.0, gain_db=-8.5, pan=[-0.54, 0.58]),
        event(
            "police-primary", "siren", 59.0, 274.8, gain_db=-20.0, tone=0,
            pan_times=[59, 105, 150, 200, 236, 268, 274.8],
            pan=[0.72, 0.30, -0.66, 0.42, -0.22, 0.55, -0.75],
            presence_times=[59, 105, 150, 200, 236, 268, 274.8],
            presence=[0.08, 0.27, 0.16, 0.38, 0.58, 0.76, 0.10],
            activity_windows=siren_windows(59.0, 274.8, 0.0, 1.65),
        ),
        event(
            "police-secondary", "siren", 86.0, 272.5, gain_db=-24.0, tone=1,
            pan_times=[86, 150, 200, 236, 268, 272.5],
            pan=[-0.62, 0.55, -0.28, 0.47, -0.51, 0.34],
            presence_times=[86, 150, 200, 236, 268, 272.5],
            presence=[0.05, 0.15, 0.26, 0.34, 0.45, 0.06],
            activity_windows=siren_windows(86.0, 272.5, 2.7, 1.35),
        ),
    ]

    # Story-scale steering, mass swing and pass-by moments. All intervals are
    # long enough to sound like loaded vehicles instead of isolated stingers.
    for index, (start, end, left) in enumerate([
        (18.2, 21.0, True), (42.6, 45.0, False), (68.5, 72.3, True),
        (106.4, 112.6, False), (122.0, 126.8, True), (139.4, 145.0, False),
        (205.5, 209.5, True), (238.1, 244.3, False), (253.4, 259.2, True),
    ]):
        rows.append(event(
            f"drift-{index:02d}", "tire_drift", start, end, gain_db=-9.0,
            pan=[-0.62 if left else 0.62, 0.54 if left else -0.54],
        ))
        rows.append(event(
            f"swing-{index:02d}", "mass_swing", start + 0.45, end + 0.75,
            gain_db=-6.0, pan=[-0.82 if left else 0.82, 0.84 if left else -0.84],
        ))

    for index, closest in enumerate([31.4, 56.8, 82.2, 100.5, 133.0, 162.4, 187.7, 214.2, 231.6, 248.0]):
        left = index % 2 == 0
        rows.append(event(
            f"traffic-pass-{index:02d}", "vehicle_passby", closest - 0.85, closest + 0.85,
            closest=closest, gain_db=-8.5, count=1 + index % 2, character=index % 3,
            pan=[-0.95 if left else 0.95, 0.95 if left else -0.95],
        ))

    for index, when in enumerate([9.8, 23.3, 48.2, 74.0, 109.4, 143.3, 178.7, 221.5, 242.8, 260.2]):
        rows.append(event(
            f"cable-load-{index:02d}", "cable_strain", when,
            gain_db=-7.0 if index < 7 else -5.5,
            pan=-0.42 if index % 2 == 0 else 0.42,
            size=0.48 + 0.05 * index,
        ))

    for index, (start, end, left) in enumerate([
        (16.7, 19.5, True), (111.0, 115.1, False), (142.2, 146.2, True),
        (226.0, 229.6, False), (255.0, 260.4, True),
    ]):
        rows.append(event(
            f"vault-scrape-{index:02d}", "vault_scrape", start, end,
            gain_db=-10.5, pan=[-0.56 if left else 0.56, 0.45 if left else -0.45],
        ))

    # Collision events are aligned to the 120 Hz Braid world, with the first
    # picture at COLLISION_START and the contact 72 physical frames later.
    contact = event_time("vault_police_contact")
    side = event_time("police_side")
    roof = event_time("roof_contact")
    inverted = event_time("police_inverted")
    stopped = event_time("police_stopped")
    rows.extend([
        event("vault-police-impact", "crash", contact, gain_db=-1.7, pan=-0.30, mass=1.0, glass=True, style="vault"),
        event("body-fold-first", "body_fold", contact + 0.072, gain_db=-5.0, pan=-0.22, size=1.0),
        event("impact-debris", "debris_field", contact + 0.08, side + 0.62, gain_db=-10.0, pan=[-0.65, 0.20]),
        event("impact-sparks", "spark_shower", contact + 0.11, side + 0.55, gain_db=-11.0, pan=-0.18),
        event("side-ground-hit", "crash", side, gain_db=-3.0, pan=0.15, mass=0.74, glass=True, style="side"),
        event("roof-ground-hit", "crash", roof, gain_db=-1.2, pan=0.36, mass=0.92, glass=True, style="roof"),
        event("roof-body-fold", "body_fold", roof + 0.035, gain_db=-4.0, pan=0.32, size=0.92),
        event("rollover-contact", "rollover", inverted, gain_db=-2.5, pan=0.40, size=1.0),
        event("secondary-glass", "glass_land", roof + 0.08, inverted + 1.0, gain_db=-6.0, pan=[0.12, 0.84]),
        event("slide-debris", "debris_field", inverted, stopped + 0.45, gain_db=-11.0, pan=[0.50, -0.16]),
        event("roof-slide-sparks", "spark_shower", inverted + 0.20, stopped, gain_db=-12.5, pan=0.36),
        event("post-impact-cable", "cable_strain", contact + 0.26, gain_db=-4.8, pan=-0.30, size=1.0),
        event("left-cable-release", "cable_strain", release, gain_db=-9.0, pan=-0.48, size=0.58),
        event("right-cable-release", "cable_strain", release, gain_db=-9.0, pan=0.48, size=0.58),
        event("released-vault-slide", "released_vault_scrape", hook_ground, 282.5, gain_db=-8.5, pan=[-0.18, 0.08]),
        event("released-vault-mass", "mass_swing", hook_ground, 282.5, gain_db=-10.0, pan=[-0.12, 0.05]),
    ])

    rows.sort(key=lambda row: (row["start"], row["id"]))
    sections = [
        [0.0, 24.0, [72, 80], [0.24, 0.38], 0],
        [24.0, 60.0, [80, 91], [0.38, 0.53], 2],
        [60.0, 105.0, [91, 103], [0.48, 0.64], 0],
        [105.0, 150.0, [103, 111], [0.62, 0.72], 3],
        [150.0, 200.0, [108, 116], [0.55, 0.74], -2],
        [200.0, 236.0, [116, 123], [0.70, 0.82], 2],
        [236.0, COLLISION_START, [123, 132], [0.79, 0.95], 5],
        [COLLISION_START, 274.0, [130, 108], [1.0, 0.68], 0],
        [274.0, 300.0, [108, 74], [0.62, 0.18], -5],
    ]
    score = {
        "root_midi": 41,
        "motif_intervals": [0, 3, 7, 5, 10, 7, 3, -2],
        "sections": [
            {"start": start, "end": end, "bpm": bpm, "energy": energy, "transpose": transpose}
            for start, end, bpm, energy, transpose in sections
        ],
        "accent_times": [24, 60, 105, 150, 200, 236, contact, side, roof, inverted, stopped, 274],
    }
    return {
        "schema": "rivet-sound-timeline-v1",
        "title": "双索 · 铆钉",
        "duration_seconds": DURATION,
        "sample_rate": RATE,
        "channels": 2,
        "frame_rate": 24,
        "total_frames": 7200,
        "seed": 573821,
        "collision_start": COLLISION_START,
        "physical_events": {key: event_time(key) for key in (
            "vault_police_contact", "police_lift", "police_side", "roof_contact",
            "police_inverted", "police_stopped", "release", "left_hook_ground", "right_hook_ground",
        )},
        "events": rows,
        "score": score,
        "mix": {
            "target_lufs": -17.0,
            "target_true_peak_dbtp": -1.5,
            "target_lra_lu": 9.0,
            "duck_windows": [
                {"start": contact - 0.22, "end": stopped + 0.55, "fade_in": 0.18,
                 "fade_out": 0.48, "gain_db": -4.5, "stems": ["score", "ambience"]},
            ],
            "cabin_windows": [],
        },
    }


def validate_timeline(timeline: dict) -> None:
    if timeline["schema"] != "rivet-sound-timeline-v1":
        raise ValueError("unsupported timeline")
    ids: set[str] = set()
    for row in timeline["events"]:
        if row["id"] in ids:
            raise ValueError(f"duplicate event id: {row['id']}")
        ids.add(row["id"])
        start = float(row["start"])
        end = float(row.get("end", start + 0.001))
        if not 0.0 <= start < DURATION or not start < end <= DURATION:
            raise ValueError(f"event outside mix: {row['id']}")
    expected = COLLISION_START + 72 / 120
    if abs(timeline["physical_events"]["vault_police_contact"] - expected) > 1e-9:
        raise ValueError("collision offset no longer matches Braid")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=RUNTIME)
    args = parser.parse_args()
    started = time.monotonic()
    library = load_library()
    report = json.loads(RECOIL.read_text(encoding="utf-8"))
    timeline = build_timeline(report)
    validate_timeline(timeline)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    samples, sample_receipt = library.load_samples()
    renderer = renderer_class(library)(DURATION, timeline["seed"], samples)
    for row in timeline["events"]:
        renderer.render_event(row)
    renderer.render_score(timeline["score"], gain_db=-13.2)
    renderer.apply_duck_windows(timeline["mix"]["duck_windows"])

    premix = np.zeros((renderer.length, 2), dtype=np.float32)
    stem_receipt = {}
    for name, audio in renderer.stems.items():
        premix += audio
        rms = float(np.sqrt(np.mean(np.square(audio.astype(np.float64)))))
        stem_receipt[name] = {"peak": float(np.max(np.abs(audio))), "rms": rms}
    peak = float(np.max(np.abs(premix)))
    if peak > 0.96:
        premix *= np.float32(0.96 / peak)
    premaster = args.output_dir / "premaster.wav"
    library.write_pcm32(premaster, premix)
    destination = args.output_dir / "mix.wav"
    mix = timeline["mix"]
    normalization = library.normalize(
        premaster, destination, mix["target_lufs"], mix["target_true_peak_dbtp"], mix["target_lra_lu"]
    )
    timeline_path = HERE / "timeline.json"
    timeline_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    receipt = {
        "schema": "rivet-sound-build-v1",
        "dialogue_free": True,
        "duration_seconds": DURATION,
        "sample_rate": RATE,
        "channels": 2,
        "total_samples_per_channel": round(DURATION * RATE),
        "seed": timeline["seed"],
        "timeline_sha256": sha256(timeline_path),
        "recoil_sha256": sha256(RECOIL),
        "library_sha256": sha256(LIBRARY),
        "sources": sample_receipt,
        "stems": stem_receipt,
        "normalization": normalization,
        "render_stats": renderer.stats,
        "output": {"path": str(destination.relative_to(ROOT)), "bytes": destination.stat().st_size, "sha256": sha256(destination)},
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (HERE / "build.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
