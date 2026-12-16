"""Small NumPy-only renderer adapter for the V15 cabin package."""

from __future__ import annotations

from pathlib import Path

import numpy as np


FPS = 120


def _driver_motion(path: Path) -> np.ndarray:
    """Derive restrained occupant response from the current vehicle motion.

    This remains NumPy-only so replacing the temporary V15 motion file does
    not leave the cabin attached to stale authoring-time transforms.
    """
    with np.load(path, allow_pickle=False) as source:
        velocity = source["lin_vel"][:, 0].astype(np.float64)
        rotation = source["rot"][:, 0].astype(np.float64)
        angular = source["ang_vel"][:, 0].astype(np.float64)
    dt = 1 / FPS
    acceleration = np.gradient(velocity, dt, axis=0)
    local = np.einsum("nij,nj->ni", rotation.transpose(0, 2, 1), acceleration)
    local_angular = np.einsum("nij,nj->ni", rotation.transpose(0, 2, 1), angular)
    target = np.clip(-local * np.asarray((.0010, .00125, .00055)), -.024, .024)
    offset = np.zeros(3)
    speed = np.zeros(3)
    translations = np.empty_like(target)
    omega = 13.0
    damping = 2 * .78 * omega
    for frame in range(len(target)):
        speed += (omega * omega * (target[frame] - offset) - damping * speed) * dt
        offset += speed * dt
        translations[frame] = np.clip(offset, -.025, .025)
    angle = np.column_stack((-.018 * local[:, 1], .015 * local[:, 0], -.0020 * local_angular[:, 2]))
    angle = np.clip(angle, -np.deg2rad(2.7), np.deg2rad(2.7))
    for _ in range(4):
        angle[1:-1] = .25 * angle[:-2] + .5 * angle[1:-1] + .25 * angle[2:]
    sx, cx = np.sin(angle[:, 0]), np.cos(angle[:, 0])
    sy, cy = np.sin(angle[:, 1]), np.cos(angle[:, 1])
    sz, cz = np.sin(angle[:, 2]), np.cos(angle[:, 2])
    transforms = np.zeros((len(angle), 4, 4), dtype=np.float32)
    transforms[:, 0, 0] = cy * cz
    transforms[:, 0, 1] = cz * sx * sy - cx * sz
    transforms[:, 0, 2] = sx * sz + cx * cz * sy
    transforms[:, 1, 0] = cy * sz
    transforms[:, 1, 1] = cx * cz + sx * sy * sz
    transforms[:, 1, 2] = cx * sy * sz - cz * sx
    transforms[:, 2, 0] = -sy
    transforms[:, 2, 1] = cy * sx
    transforms[:, 2, 2] = cx * cy
    transforms[:, 3, 3] = 1
    pivot = np.asarray((-.47, -.20, .78))
    transforms[:, :3, 3] = pivot + translations - transforms[:, :3, :3] @ pivot
    return transforms


def build(root: Path) -> list[tuple[np.ndarray, np.ndarray | None]]:
    """Return fixed interior and restrained driver in vehicle-local coordinates.

    Rows are expanded triangles with ``xyz normal rgb tag``.  The driver
    transform is relative to the black vehicle and has one matrix per 120 Hz
    sample.  The fixed interior inherits the vehicle transform directly.
    """
    root = Path(root)
    path = root / "cabin" / "cabin.npz"
    with np.load(path, allow_pickle=False) as source:
        fixed = source["fixed"].astype(np.float32, copy=False)
        driver = source["driver"].astype(np.float32, copy=False)
        cached = source["driver_transforms"].astype(np.float32, copy=False)
    motion = root / "physics" / "motion.npz"
    transforms = _driver_motion(motion) if motion.exists() else cached
    assert fixed.shape[1] == driver.shape[1] == 10
    assert len(fixed) % 3 == len(driver) % 3 == 0
    assert transforms.shape == (2150, 4, 4)
    return [(fixed, None), (driver, transforms)]
