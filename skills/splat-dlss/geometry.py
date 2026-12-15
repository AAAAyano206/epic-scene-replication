"""Expose the two finished splat films as temporal DLSS input geometry.

The returned splats use the in-memory ``vehicle-splats`` layout documented in
``field.py``.  ``previous_xyz`` has exactly one row for every current splat so
the caller can project current-to-previous screen-space motion.  Main vehicle
and hero-object rows keep their source index across frames.  Static scene rows
point to their current position.  Procedural reflections and particles do not
have a persistent row identity and therefore also use their current position.

This module deliberately does not jitter either camera.  The DLSS integration
owns render jitter and must project motion using the unjittered cameras returned
here.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
VEHICLE_SKILL = ROOT / "skills/vehicle-splats"
if str(VEHICLE_SKILL) not in sys.path:
    sys.path.insert(0, str(VEHICLE_SKILL))

import arcade  # noqa: E402
import crossing  # noqa: E402


TOTAL_FRAMES = 360
BREAKWATER_FRAMES = 168
ARCADE_FRAMES = 192

# These are editorial camera cuts.  DLSS history must not cross them even when
# the same scene geometry happens to remain visible on both sides.
BREAKWATER_CUTS = frozenset((0, 48, 72, 101, 146))
ARCADE_CUTS = frozenset((0, 39, 76, 105, 148))

ARCADE_LABELS = (
    (0, 39, "pursuit"),
    (39, 76, "pickup-contact"),
    (76, 105, "lift"),
    (105, 148, "roll"),
    (148, 192, "landing"),
)


@dataclass
class _Parts:
    label: str
    camera: np.ndarray
    width: int
    height: int
    groups: dict[str, np.ndarray]


_cached_key: tuple[str, int] | None = None
_cached_parts: _Parts | None = None


def _arcade_label(frame: int) -> str:
    return next(label for start, stop, label in ARCADE_LABELS if start <= frame < stop)


def _breakwater_parts(frame: int) -> _Parts:
    label, camera, groups, _ = crossing.pose(frame)
    return _Parts(
        label=f"breakwater/{label}",
        camera=np.ascontiguousarray(camera, dtype=np.float32),
        width=crossing.WIDTH,
        height=crossing.HH,
        groups=groups,
    )


def _arcade_parts(frame: int) -> _Parts:
    # This is arcade.frame without rasterization.  Keep its ordering because
    # the finished film and exported PLY snapshots use the same convention.
    time = float(arcade.TIMES[frame])
    eye, camera = arcade.lens(frame)
    cars = {name: arcade.actor(name, eye, time) for name in arcade.DATA}
    groups = {"street": arcade.ground(cars, camera)}
    groups.update({name: value[0] for name, value in cars.items()})
    for event, plume in enumerate(arcade.plume(time)):
        groups[f"event-{event}"] = plume
    return _Parts(
        label=f"arcade/{_arcade_label(frame)}",
        camera=np.ascontiguousarray(camera, dtype=np.float32),
        width=arcade.W,
        height=arcade.H,
        groups=groups,
    )


def _parts(kind: str, frame: int) -> _Parts:
    global _cached_key, _cached_parts
    key = (kind, frame)
    if _cached_key == key and _cached_parts is not None:
        return _cached_parts
    value = _breakwater_parts(frame) if kind == "breakwater" else _arcade_parts(frame)
    _cached_key, _cached_parts = key, value
    return value


def _previous_positions(current: _Parts, previous: _Parts, reset: bool) -> np.ndarray:
    rows: list[np.ndarray] = []
    for name, splats in current.groups.items():
        xyz = splats[:, :3]
        old = previous.groups.get(name)
        persistent = (
            not reset
            and old is not None
            and len(old) == len(splats)
            and name != "street"
            and not name.endswith("-bounce")
            and name != "fragments"
            and not name.startswith("event-")
        )
        # Static scenery is intentionally self-mapped.  The arcade ground is
        # cropped to the current view, so pairing it by row with the previous
        # frame would create large false velocities at the crop boundary.
        rows.append(old[:, :3] if persistent else xyz)
    return np.ascontiguousarray(np.vstack(rows), dtype=np.float32)


def scene(
    frame: int,
) -> tuple[str, np.ndarray, int, int, np.ndarray, np.ndarray, np.ndarray, bool]:
    """Return current geometry and one-frame history for a finished-film frame.

    Frames 0..167 are the seven-second breakwater sequence.  Frames 168..359
    are the eight-second arcade sequence.  A true ``reset`` means the caller
    must discard temporal history before evaluating the frame.
    """

    if isinstance(frame, bool) or not isinstance(frame, (int, np.integer)):
        raise TypeError("frame must be an integer")
    frame = int(frame)
    if not 0 <= frame < TOTAL_FRAMES:
        raise ValueError(f"frame must be in [0, {TOTAL_FRAMES - 1}]")

    if frame < BREAKWATER_FRAMES:
        kind = "breakwater"
        local = frame
        reset = local in BREAKWATER_CUTS
    else:
        kind = "arcade"
        local = frame - BREAKWATER_FRAMES
        reset = local in ARCADE_CUTS

    if reset:
        current = _parts(kind, local)
        previous = current
        previous_camera = current.camera
    else:
        # Resolve history first.  The one-entry cache then leaves the current
        # frame ready to become history for the next sequential call.
        previous = _parts(kind, local - 1)
        current = _parts(kind, local)
        previous_camera = previous.camera

    splats = np.ascontiguousarray(
        np.vstack(list(current.groups.values())), dtype=np.float32
    )
    previous_xyz = _previous_positions(current, previous, reset)
    if splats.shape[1] != 14 or previous_xyz.shape != (len(splats), 3):
        raise RuntimeError("temporal geometry layout is inconsistent")
    if not (np.isfinite(splats).all() and np.isfinite(previous_xyz).all()):
        raise RuntimeError("temporal geometry contains non-finite values")

    return (
        current.label,
        current.camera.copy(),
        current.width,
        current.height,
        splats,
        previous_xyz,
        np.ascontiguousarray(previous_camera, dtype=np.float32).copy(),
        reset,
    )


def _inspect(frames: list[int]) -> None:
    for frame in frames:
        label, camera, width, height, splats, old, old_camera, reset = scene(frame)
        moving = np.linalg.norm(splats[:, :3] - old, axis=1) > 1.0e-6
        print(
            frame,
            label,
            f"{width}x{height}",
            len(splats),
            int(moving.sum()),
            reset,
            float(camera[12]),
            float(old_camera[12]),
        )


if __name__ == "__main__":
    values = list(map(int, sys.argv[1:]))
    _inspect(values or [0, 35, 72, 167, 168, 190, 230, 282, 359])
