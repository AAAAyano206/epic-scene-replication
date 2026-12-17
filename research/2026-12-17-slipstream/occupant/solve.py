#!/usr/bin/env python3
"""Build a restrained, articulated occupant response on the locked 120 Hz clock.

The output is a visual multibody approximation.  It preserves the authored seat,
three-point belt, steering contact and vehicle trajectory.  It is not an injury
model and does not calculate anatomical loads.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np


FPS = 120
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MOTION = ROOT / "physics" / "motion.npz"
OUTPUT = HERE / "motion.npz"

NAMES = ("pelvis", "torso", "head", "left-arm", "right-arm")
PIVOTS = np.asarray(
    (
        (-0.470, -0.155, 0.745),
        (-0.470, -0.125, 1.035),
        (-0.470, -0.110, 1.350),
        (-0.625, -0.105, 1.235),
        (-0.315, -0.105, 1.235),
    ),
    dtype=np.float64,
)


def digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def smooth(values: np.ndarray, weights: tuple[float, ...]) -> np.ndarray:
    kernel = np.asarray(weights, dtype=np.float64)
    kernel /= kernel.sum()
    return np.column_stack(
        [np.convolve(values[:, axis], kernel, mode="same") for axis in range(values.shape[1])]
    )


def response(
    target: np.ndarray,
    natural_hz: float,
    damping_ratio: float,
    limit: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Integrate a stable spring-damper and return displacement and velocity."""
    dt = 1.0 / FPS
    omega = 2.0 * np.pi * natural_hz
    value = np.zeros(target.shape[1], dtype=np.float64)
    velocity = np.zeros_like(value)
    result = np.zeros_like(target)
    speeds = np.zeros_like(target)
    for frame in range(len(target)):
        acceleration = omega * omega * (target[frame] - value) - 2.0 * damping_ratio * omega * velocity
        velocity += acceleration * dt
        value += velocity * dt
        value = np.clip(value, -limit, limit)
        velocity[(value <= -limit) & (velocity < 0.0)] = 0.0
        velocity[(value >= limit) & (velocity > 0.0)] = 0.0
        result[frame] = value
        speeds[frame] = velocity
    return result, speeds


def rotation_matrix(angle: np.ndarray) -> np.ndarray:
    """XYZ Euler angles to standard column-vector matrices."""
    sx, sy, sz = np.sin(angle)
    cx, cy, cz = np.cos(angle)
    return np.asarray(
        (
            (cy * cz, cz * sx * sy - cx * sz, sx * sz + cx * cz * sy),
            (cy * sz, cx * cz + sx * sy * sz, cx * sy * sz - cz * sx),
            (-sy, cy * sx, cx * cy),
        )
    )


def transform(angle: np.ndarray, translation: np.ndarray, pivot: np.ndarray) -> np.ndarray:
    result = np.eye(4, dtype=np.float64)
    result[:3, :3] = rotation_matrix(angle)
    result[:3, 3] = pivot + translation - result[:3, :3] @ pivot
    return result


def build() -> dict[str, object]:
    with np.load(MOTION, allow_pickle=False) as source:
        velocity = source["lin_vel"][:, 0].astype(np.float64)
        rotation = source["rot"][:, 0].astype(np.float64)
        angular = source["ang_vel"][:, 0].astype(np.float64)
        contact = source["contact_force"][:, 0].astype(np.float64)
    assert len(velocity) == 2150
    dt = 1.0 / FPS
    acceleration_world = np.gradient(velocity, dt, axis=0)
    acceleration = np.einsum("nij,nj->ni", rotation.transpose(0, 2, 1), acceleration_world)
    angular_local = np.einsum("nij,nj->ni", rotation.transpose(0, 2, 1), angular)
    acceleration = smooth(acceleration, (0.04, 0.09, 0.16, 0.22, 0.16, 0.09, 0.04))
    # Rest configuration already balances vertical gravity in the upright
    # seat. Resolve its change with attitude, not merely translational inertia.
    gravity = -9.80665 * rotation[:, 2, :]
    gravity_delta = gravity - np.array([0., 0., -9.80665])
    inverted = np.clip(gravity[:,2] / 9.80665, 0., 1.)
    raw = acceleration.copy()
    acceleration = raw - gravity_delta
    g = np.clip(acceleration / 9.80665, -8.0, 8.0)
    # Acceleration at the neck includes rotation about the vehicle centre.
    lever = np.array([-.47,-.16,.49])
    spin = np.cross(np.gradient(angular_local,dt,axis=0),lever)
    spin += np.cross(angular_local,np.cross(angular_local,lever))
    spin = smooth(spin,(.04,.09,.16,.22,.16,.09,.04))
    gh = np.clip((acceleration+spin)/9.80665,-8.,8.)
    # A loaded three-point restraint permits limited forward and asymmetric
    # sag under sustained inversion. Smooth its onset and recovery separately.
    slip, _ = response(inverted[:,None], 1.42, .78, np.ones(1))
    load = slip[:,0]

    # The pelvis remains deeply coupled to the seat and lap belt.  Upper-body
    # compliance increases sequentially through chest, shoulders and neck.
    pelvis_translation, _ = response(
        np.clip(-acceleration * np.asarray((0.00025, 0.00032, 0.00018)), -0.008, 0.008),
        8.0,
        0.88,
        np.full(3, 0.008),
    )
    pelvis_angle_target = np.deg2rad(
        np.column_stack((0.28 * g[:, 1], -0.24 * g[:, 0], -0.09 * angular_local[:, 2]))
    )
    pelvis_angle, _ = response(pelvis_angle_target, 7.0, 0.90, np.deg2rad(np.full(3, 2.2)))

    torso_translation_target = np.clip(
        -acceleration * np.asarray((0.00165, 0.00185, 0.00078)), -0.048, 0.048
    )
    torso_translation_target += load[:,None]*np.array([.008,.018,-.002])
    torso_translation, _ = response(
        torso_translation_target, 5.0, 0.72, np.asarray((0.048, 0.050, 0.030))
    )
    torso_angle_target = np.deg2rad(
        np.column_stack((3.20 * g[:, 1], -3.00 * g[:, 0], -0.72 * angular_local[:, 2]))
    )
    torso_angle_target += np.deg2rad(load[:,None]*np.array([-3.25,2.3,-1.6]))
    torso_angle, _ = response(
        torso_angle_target, 5.4, 0.70, np.deg2rad(np.asarray((12.0, 14.0, 6.5)))
    )

    # The diagonal belt crosses the driver's left shoulder.  Give that side
    # higher stiffness and less excursion.  The unbelted-side shoulder lags.
    left_target = np.deg2rad(
        np.column_stack((1.00 * g[:, 1], -1.10 * g[:, 0], 0.32 * g[:, 0]))
    )
    right_target = np.deg2rad(
        np.column_stack((1.60 * g[:, 1], -1.80 * g[:, 0], -0.46 * g[:, 0]))
    )
    left_angle, _ = response(
        left_target, 6.0, 0.79, np.deg2rad(np.asarray((6.0, 7.0, 3.5)))
    )
    right_angle, _ = response(
        right_target, 5.2, 0.70, np.deg2rad(np.asarray((9.0, 10.0, 5.0)))
    )

    head_target = np.deg2rad(
        np.column_stack((4.70 * gh[:, 1], -5.10 * gh[:, 0], -0.88 * angular_local[:, 2]))
    )
    head_target += np.deg2rad(load[:,None]*np.array([-6.6,3.9,-2.5]))
    head_relative, _ = response(
        head_target, 4.2, 0.62, np.deg2rad(np.asarray((16.0, 18.0, 9.0)))
    )
    head_translation, _ = response(
        np.clip(-acceleration * np.asarray((0.00042, 0.00048, 0.00022)), -0.014, 0.014),
        3.2,
        0.68,
        np.asarray((0.014, 0.016, 0.009)),
    )

    matrices = np.zeros((len(NAMES), len(velocity), 4, 4), dtype=np.float64)
    for frame in range(len(velocity)):
        pelvis = transform(pelvis_angle[frame], pelvis_translation[frame], PIVOTS[0])
        chest = transform(
            torso_angle[frame], torso_translation[frame] + 0.35 * pelvis_translation[frame], PIVOTS[1]
        )
        neck = transform(head_relative[frame], head_translation[frame], PIVOTS[2])
        left = transform(left_angle[frame], 0.82 * torso_translation[frame], PIVOTS[3])
        right = transform(right_angle[frame], 0.86 * torso_translation[frame], PIVOTS[4])
        matrices[0, frame] = pelvis
        matrices[1, frame] = chest
        matrices[2, frame] = chest @ neck
        matrices[3, frame] = chest @ left
        matrices[4, frame] = chest @ right

    np.savez_compressed(
        OUTPUT,
        fps=np.asarray(FPS),
        names=np.asarray(NAMES),
        transforms=matrices.astype(np.float32),
        linear_acceleration=raw.astype(np.float32),
        gravity_local=gravity.astype(np.float32),
        shoulder_load=load.astype(np.float32),
        local_acceleration=acceleration.astype(np.float32),
        local_acceleration_g=g.astype(np.float32),
        pivots=PIVOTS.astype(np.float32),
    )
    peak = np.unravel_index(np.argmax(np.linalg.norm(head_relative, axis=1)), head_relative.shape[:1])[0]
    report = {
        "schema": "slipstream16-restrained-visual-multibody-v1",
        "fps": FPS,
        "frames": int(len(velocity)),
        "regions": list(NAMES),
        "input_motion_sha256": digest(MOTION),
        "output_sha256": digest(OUTPUT),
        "peak_smoothed_vehicle_acceleration_g": float(np.linalg.norm(raw, axis=1).max()/9.80665),
        "rest_head_relative_deg": np.rad2deg(head_relative[-1]).tolist(),
        "rest_chest_deg": np.rad2deg(torso_angle[-1]).tolist(),
        "peak_head_relative_rotation_deg": float(np.degrees(np.linalg.norm(head_relative, axis=1)).max()),
        "peak_head_relative_rotation_sample": int(peak),
        "peak_torso_rotation_deg": float(np.degrees(np.linalg.norm(torso_angle, axis=1)).max()),
        "peak_torso_translation_m": float(np.linalg.norm(torso_translation, axis=1).max()),
        "peak_left_shoulder_relative_rotation_deg": float(np.degrees(np.linalg.norm(left_angle, axis=1)).max()),
        "peak_right_shoulder_relative_rotation_deg": float(np.degrees(np.linalg.norm(right_angle, axis=1)).max()),
        "nonzero_contact_samples": int(np.count_nonzero(np.linalg.norm(contact, axis=1))),
        "interpretation": (
            "Articulated visual response driven by the locked vehicle acceleration. "
            "It is not a THOR, human-body, injury, belt-force, airbag or tissue model."
        ),
    }
    (HERE / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    build()
