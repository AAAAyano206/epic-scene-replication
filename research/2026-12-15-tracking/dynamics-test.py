"""Executable checks for the four-second half-car dynamics."""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("tracking_dynamics", HERE / "dynamics.py")
assert SPEC and SPEC.loader
dynamics = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dynamics)


def main() -> None:
    sim = dynamics.Sim(wheelbase=2.65, radius=0.358)
    samples = [sim.at(frame / 120.0) for frame in range(4 * 120 + 1)]
    start, finish = samples[0], samples[-1]

    assert math.isclose(start["speed"], 5.3, abs_tol=1e-12)
    assert math.isclose(finish["speed"], 10.0, abs_tol=1e-12)
    assert math.isclose(start["heave"], 0.0, abs_tol=1e-12)
    assert math.isclose(start["pitch"], 0.0, abs_tol=1e-12)
    assert 0.0135 < sim.static_tyre_compression < 0.0145
    assert all(sample["front_load"] > 0.0 for sample in samples)
    assert all(sample["rear_load"] > 0.0 for sample in samples)
    assert all(b["x"] > a["x"] for a, b in zip(samples, samples[1:]))
    assert all(
        b["front_angle"] > a["front_angle"] for a, b in zip(samples, samples[1:])
    )

    # Rolling identity and front/rear phase remain exact at all output times.
    rolling_errors = [
        abs(sample["x"] - sim.radius * sample["front_angle"]) for sample in samples
    ]
    assert max(rolling_errors) < 1e-12
    assert (
        max(abs(sample["front_angle"] - sample["rear_angle"]) for sample in samples)
        < 1e-12
    )

    heave_mm = [1000.0 * sample["heave"] for sample in samples]
    pitch_deg = [math.degrees(sample["pitch"]) for sample in samples]
    front_deflection_mm = [
        1000.0
        * (
            sample["heave"]
            + sim._settled_body_z
            + sim._half_base * sample["pitch"]
            - sample["front_z"]
        )
        for sample in samples
    ]
    rear_deflection_mm = [
        1000.0
        * (
            sample["heave"]
            + sim._settled_body_z
            - sim._half_base * sample["pitch"]
            - sample["rear_z"]
        )
        for sample in samples
    ]

    # Guard the render against a toy-like jump while retaining visible response.
    assert max(heave_mm) - min(heave_mm) > 4.0
    assert max(abs(value) for value in heave_mm) < 25.0
    assert 0.05 < max(pitch_deg) < 2.0
    assert max(front_deflection_mm) - min(front_deflection_mm) > 5.0
    assert max(rear_deflection_mm) - min(rear_deflection_mm) > 5.0
    assert max(front_deflection_mm) - min(front_deflection_mm) < 50.0
    assert max(rear_deflection_mm) - min(rear_deflection_mm) < 50.0

    # Halving the integration step must not materially move a 120 fps render.
    class FineSim(dynamics.Sim):
        integration_hz = 3840

    fine = FineSim(wheelbase=2.65, radius=0.358)
    fine_samples = [fine.at(frame / 120.0) for frame in range(4 * 120 + 1)]
    convergence_mm = max(
        abs(coarse["front_z"] - refined["front_z"]) * 1000.0
        for coarse, refined in zip(samples, fine_samples)
    )
    convergence_mm = max(
        convergence_mm,
        max(
            abs(coarse["rear_z"] - refined["rear_z"]) * 1000.0
            for coarse, refined in zip(samples, fine_samples)
        ),
    )
    assert convergence_mm < 0.001

    # The two designed road events must appear at the axle contact paths.
    road_front = [sim.road(sample["x"] + sim._half_base) for sample in samples]
    road_rear = [sim.road(sample["x"] - sim._half_base) for sample in samples]
    assert max(road_front) > 0.017 and min(road_front) < -0.011
    assert max(road_rear) > 0.017 and min(road_rear) < -0.011

    print(f"120 fps samples: {len(samples)}")
    print(f"travel: {finish['x']:.3f} m")
    print(f"speed: {start['speed']:.3f} -> {finish['speed']:.3f} m/s")
    print(f"static tyre compression: {sim.static_tyre_compression * 1000:.3f} mm")
    print(f"heave range: {min(heave_mm):.3f} .. {max(heave_mm):.3f} mm")
    print(f"pitch range: {min(pitch_deg):.3f} .. {max(pitch_deg):.3f} deg")
    print(
        "front suspension separation: "
        f"{min(front_deflection_mm):.3f} .. {max(front_deflection_mm):.3f} mm"
    )
    print(
        "rear suspension separation: "
        f"{min(rear_deflection_mm):.3f} .. {max(rear_deflection_mm):.3f} mm"
    )
    print(
        "normal load range: "
        f"front {min(s['front_load'] for s in samples):.1f} .. "
        f"{max(s['front_load'] for s in samples):.1f} N; "
        f"rear {min(s['rear_load'] for s in samples):.1f} .. "
        f"{max(s['rear_load'] for s in samples):.1f} N"
    )
    print(f"rolling identity max error: {max(rolling_errors):.3e} m")
    print(f"1920/3840 Hz convergence: {convergence_mm:.3e} mm")


if __name__ == "__main__":
    main()
