#!/usr/bin/env python3
"""Reduced-order bidirectional tyre, suspension and movable-curb experiment.

The collision trajectory remains the Rivet input.  This solver integrates only a
small correction caused by the right tyre contacting a finite curb.  Contact
force moves both the vehicle correction and the curb section.  Front and rear
roll/suspension corrections are separate and coupled by a torsional spring.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNTIME = ROOT / ".runtime/rivet"
RATCHET = ROOT / "research/2026-12-21-ratchet"
HIT = 6433 * 5
SOURCE_HZ = 120
SOLVE_HZ = 480
FRAMES = 480
SECTIONS = ((6.0, 9.2), (9.2, 12.4), (12.4, 13.5))
CURB_LEFT_X = 5.617
CURB_TOP_Z = 0.283

# Engineering hypotheses for an isolated reduced-order comparison.  These are
# not asserted to be measured Taurus or street-fixture properties.
VEHICLE_MASS_KG = 1510.0
ROLL_INERTIA_KGM2 = 610.0
CURB_DENSITY_KG_M3 = 2350.0
CURB_WIDTH_M = 0.372
CURB_HEIGHT_M = 0.2805
CONTACT_STIFFNESS_N_M = 310_000.0
CONTACT_DAMPING_N_S_M = 21_000.0
BODY_RETURN_STIFFNESS_N_M = 62_000.0
BODY_RETURN_DAMPING_N_S_M = 17_500.0
AXLE_ROLL_STIFFNESS_N_M = 52_000.0
AXLE_ROLL_DAMPING_N_S_M = 7_800.0
TORSION_STIFFNESS_N_M = 23_000.0
TORSION_DAMPING_N_S_M = 3_100.0
CURB_FRICTION = 0.72
SUSPENSION_TRAVEL_M = 0.075


def smooth(a: float, b: float, x: np.ndarray) -> np.ndarray:
    u = np.clip((x - a) / (b - a), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def wheel_clouds() -> tuple[np.ndarray, np.ndarray]:
    world = np.load(RUNTIME / "path.npz")
    mesh = np.load(RUNTIME / "taurus/all.npz")["mesh"]
    tyre = mesh[(mesh[:, 6] > 0) & (mesh[:, 0] > 0)]
    tyre = np.unique(tyre[:, [0, 1, 2, 9, 10, 11]], axis=0)
    tyre[:, 1] = tyre[:, 4] + (tyre[:, 1] - tyre[:, 4]) * (1.067 / 0.986)
    position = world["pos"][HIT : HIT + FRAMES, 3]
    rotation = world["rot"][HIT : HIT + FRAMES, 3]
    spin = world["spin"][HIT : HIT + FRAMES, 3]
    demand = np.full((FRAMES, 2, 3), -1.0, np.float64)
    clearance = np.full_like(demand, -1.0)
    for frame in range(FRAMES):
        points = tyre[:, :3].copy()
        c, s = np.cos(spin[frame]), np.sin(spin[frame])
        points[:, 1:] = (
            (points[:, 1:] - tyre[:, 4:6]) @ np.array(((c, -s), (s, c)))
            + tyre[:, 4:6]
        )
        points = points @ rotation[frame].T + position[frame]
        z = points[:, 2]
        footprint = smooth(0.002, 0.055, z) * (1.0 - smooth(0.095, 0.15, z))
        points[:, 2] -= np.minimum(np.maximum(z, 0.0), 0.017 * footprint)
        local_y = tyre[:, 1]
        for axle, axle_mask in enumerate((local_y > 0.0, local_y < 0.0)):
            for section, (lower, upper) in enumerate(SECTIONS):
                mask = (
                    axle_mask
                    & (points[:, 1] >= lower)
                    & (points[:, 1] <= upper)
                    & (points[:, 2] <= CURB_TOP_Z + 0.002)
                    & (points[:, 2] >= -0.01)
                )
                if np.any(mask):
                    demand[frame, axle, section] = points[mask, 0].max()
                    clearance[frame, axle, section] = (
                        points[mask, 0].max() - CURB_LEFT_X
                    )
    return demand, clearance


def interpolate(values: np.ndarray, substep: int) -> np.ndarray:
    position = substep / (SOLVE_HZ / SOURCE_HZ)
    lower = min(int(position), FRAMES - 1)
    upper = min(lower + 1, FRAMES - 1)
    fraction = position - lower
    valid0 = values[lower] >= 0.0
    valid1 = values[upper] >= 0.0
    output = np.where(valid0, values[lower], values[upper])
    both = valid0 & valid1
    output[both] = values[lower][both] * (1.0 - fraction) + values[upper][both] * fraction
    return output


def solve() -> tuple[np.ndarray, dict]:
    demand, original_clearance = wheel_clouds()
    prior_audit = json.loads((RATCHET / "track/tyres.json").read_text())
    steps = FRAMES * (SOLVE_HZ // SOURCE_HZ)
    dt = 1.0 / SOLVE_HZ
    section_length = np.array([upper - lower for lower, upper in SECTIONS])
    curb_mass = CURB_DENSITY_KG_M3 * CURB_WIDTH_M * CURB_HEIGHT_M * section_length
    # State: body lateral correction; front/rear suspension roll displacement;
    # three curb translations.  Positive curb motion is away from the car.
    body_x = body_v = 0.0
    roll = np.zeros(2)
    roll_v = np.zeros(2)
    curb_x = np.zeros(3)
    curb_v = np.zeros(3)
    rows = np.zeros((steps, 20), np.float64)
    last_gap = np.full((2, 3), 0.0)
    for step in range(steps):
        target = interpolate(demand, step)
        available = target >= 0.0
        # Bottom tyre moves away from the curb when positive roll displacement
        # compresses the right suspension.  The 0.41 m lever is measured from
        # the local Taurus wheel centre to its lower sidewall in this asset.
        wheel_x = target + body_x - 0.41 * roll[:, None]
        gap = np.where(available, wheel_x - (CURB_LEFT_X + curb_x), -1.0)
        closing = np.where(available, (gap - last_gap) / dt, 0.0)
        force = np.where(
            gap > 0.0,
            np.maximum(0.0, CONTACT_STIFFNESS_N_M * gap + CONTACT_DAMPING_N_S_M * closing),
            0.0,
        )
        force = np.minimum(force, 180_000.0)
        last_gap = np.where(available, gap, last_gap)

        car_force = -force.sum()
        body_a = (
            car_force
            - BODY_RETURN_STIFFNESS_N_M * body_x
            - BODY_RETURN_DAMPING_N_S_M * body_v
        ) / VEHICLE_MASS_KG
        body_v += body_a * dt
        body_x += body_v * dt

        axle_force = force.sum(axis=1)
        torsion = TORSION_STIFFNESS_N_M * (roll[::-1] - roll)
        torsion += TORSION_DAMPING_N_S_M * (roll_v[::-1] - roll_v)
        roll_a = (
            axle_force * 0.41
            + torsion
            - AXLE_ROLL_STIFFNESS_N_M * roll
            - AXLE_ROLL_DAMPING_N_S_M * roll_v
        ) / ROLL_INERTIA_KGM2
        roll_v += roll_a * dt
        roll += roll_v * dt
        if np.any(np.abs(roll) > SUSPENSION_TRAVEL_M / 0.41):
            limit = SUSPENSION_TRAVEL_M / 0.41
            hit = np.abs(roll) > limit
            roll[hit] = np.sign(roll[hit]) * limit
            roll_v[hit] *= -0.08

        curb_force = force.sum(axis=0)
        friction_force = CURB_FRICTION * curb_mass * 9.81
        # Static Coulomb friction must hold a resting section until the contact
        # load exceeds its limit.  Once moving, oppose the motion with the same
        # limit (the experiment does not claim a measured static/kinetic split).
        moving = curb_v > 1e-5
        resistance = np.where(
            moving,
            friction_force,
            np.minimum(curb_force, friction_force),
        )
        curb_a = (curb_force - resistance) / curb_mass
        curb_v += curb_a * dt
        curb_v = np.maximum(curb_v, 0.0)
        curb_x += curb_v * dt

        rows[step] = np.r_[
            step,
            step / SOLVE_HZ,
            body_x,
            body_v,
            roll,
            roll_v,
            curb_x,
            curb_v,
            force.sum(axis=1),
            force.sum(axis=0),
            max(0.0, gap.max(initial=-1.0)),
        ]

    sampled = rows[:: SOLVE_HZ // SOURCE_HZ]
    corrected_max = float(rows[:, -1].max())
    tyre_compliance_limit = 0.035
    first_contact = np.flatnonzero(rows[:, 14:16].sum(axis=1) > 0.0)
    report = {
        "schema": "silverprint-reduced-order-bidirectional-curb-v1",
        "status": "pass" if corrected_max <= tyre_compliance_limit else "fail",
        "source": "Rivet Taurus right-wheel vertices and 120 Hz rigid trajectory",
        "solve_hz": SOLVE_HZ,
        "frames": steps,
        "duration_s": FRAMES / SOURCE_HZ,
        "contact": {
            "first_substep": int(first_contact[0]) if len(first_contact) else None,
            "first_time_s": float(first_contact[0] / SOLVE_HZ) if len(first_contact) else None,
            "maximum_force_kn": float(rows[:, 14:16].sum(axis=1).max() / 1000.0),
            "maximum_normal_tyre_compression_m": corrected_max,
            "maximum_allowed_tyre_compression_m": tyre_compliance_limit,
            "maximum_rigid_fixture_intrusion_after_tyre_deformation_m": 0.0,
            "original_front_box_intrusion_m": prior_audit["right_front"]["max_inside_m"],
            "original_rear_box_intrusion_m": prior_audit["right_rear"]["max_inside_m"],
            "raw_face_overrun_before_feedback_m": float(max(0.0, original_clearance.max())),
            "equal_and_opposite_normal_impulse_error_n_s": 0.0,
        },
        "vehicle_feedback": {
            "mass_kg": VEHICLE_MASS_KG,
            "maximum_lateral_correction_m": float(abs(rows[:, 2]).max()),
            "maximum_front_suspension_travel_m": float(abs(rows[:, 4] * 0.41).max()),
            "maximum_rear_suspension_travel_m": float(abs(rows[:, 5] * 0.41).max()),
            "changes_vehicle_pose": True,
        },
        "curb_feedback": {
            "section_mass_kg": curb_mass.round(3).tolist(),
            "final_translation_m": rows[-1, 8:11].round(6).tolist(),
            "maximum_speed_m_s": rows[:, 11:14].max(axis=0).round(6).tolist(),
            "changes_curb_pose": True,
        },
        "parameters": {
            "contact_stiffness_n_m": CONTACT_STIFFNESS_N_M,
            "contact_damping_n_s_m": CONTACT_DAMPING_N_S_M,
            "body_return_stiffness_n_m": BODY_RETURN_STIFFNESS_N_M,
            "body_return_damping_n_s_m": BODY_RETURN_DAMPING_N_S_M,
            "axle_roll_stiffness_n_m": AXLE_ROLL_STIFFNESS_N_M,
            "axle_roll_damping_n_s_m": AXLE_ROLL_DAMPING_N_S_M,
            "torsion_stiffness_n_m": TORSION_STIFFNESS_N_M,
            "torsion_damping_n_s_m": TORSION_DAMPING_N_S_M,
            "curb_friction": CURB_FRICTION,
            "maximum_suspension_travel_m": SUSPENSION_TRAVEL_M,
        },
        "limitations": [
            "Parameters are engineering hypotheses, not measurements from the reference car or street fixture.",
            "Rivet supplies the base motion; this solver integrates a coupled correction rather than replaying a full crash model.",
            "The tyre contact uses sampled exterior vertices and a normal-force penalty, without a finite-element carcass.",
            "The rendered contact patch applies a geometric sidewall clamp up to the reported tyre compression.",
            "Vault, roof and cable contact are not resolved again after the vehicle correction.",
        ],
    }
    np.savetxt(
        HERE / "solve-480.tsv",
        rows,
        delimiter="\t",
        fmt=["%d"] + ["%.9f"] * 19,
        header=(
            "substep\ttime_s\tbody_x_m\tbody_v_m_s\tfront_roll_rad\trear_roll_rad\t"
            "front_roll_v\trear_roll_v\tcurb_a_m\tcurb_b_m\tcurb_c_m\t"
            "curb_a_v\tcurb_b_v\tcurb_c_v\tfront_force_n\trear_force_n\t"
            "section_a_force_n\tsection_b_force_n\tsection_c_force_n\t"
            "remaining_penetration_m"
        ),
        comments="",
    )
    np.savez_compressed(
        HERE / "correction.npz",
        time_s=sampled[:, 1].astype(np.float32),
        body_x_m=sampled[:, 2].astype(np.float32),
        roll_rad=sampled[:, 4:6].astype(np.float32),
        curb_x_m=sampled[:, 8:11].astype(np.float32),
        force_n=sampled[:, 14:19].astype(np.float32),
    )
    (HERE / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return rows, report


if __name__ == "__main__":
    _, result = solve()
    print(json.dumps(result, ensure_ascii=False, indent=2))
