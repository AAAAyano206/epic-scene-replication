#!/usr/bin/env python3
"""Delay the upper-body response until the rendered roof reaches the road.

The rigid trajectory, tyres, underbody, cables, camera, vault dent and locked
left exterior sheet are copied unchanged.  Only upper safety-cell samples and
their reduced-order channels are re-timed from the stale frame-177 event to
the measured five-millimetre approach at frame 211.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SCRATCH = ROOT / ".runtime/axle-structure"
OLD_EVENT = 177
CONTACT = 211
CATCH_UP = 235
GRID_X = -1.15 + .1 * np.arange(24)
GRID_Y = -2.55 + .1 * np.arange(52)
GRID_Z = -.75 + .1 * np.arange(18)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_frame(frame: int) -> float:
    """Contact-locked time warp, continuous at CONTACT and CATCH_UP."""
    if frame < CONTACT:
        return float(OLD_EVENT - 1)
    if frame >= CATCH_UP:
        return float(frame)
    return OLD_EVENT + (frame - CONTACT) * (CATCH_UP - OLD_EVENT) / (CATCH_UP - CONTACT)


def sample(values: np.ndarray, frame: int) -> np.ndarray:
    x = source_frame(frame)
    lo = int(np.floor(x))
    hi = min(lo + 1, len(values) - 1)
    return values[lo] * (hi - x) + values[hi] * (x - lo)


def main() -> None:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    cache_path = ROOT / ".runtime/ratchet/lock/buckle-locked.npz"
    structure_path = ROOT / ".runtime/rivet/structure.npz"
    cache = np.asarray(np.load(cache_path, allow_pickle=False)["offset"], np.float32)
    packed = np.load(structure_path, allow_pickle=False)
    state = np.asarray(packed["state"], np.float32)
    if cache.shape != (690, 18, 52, 24, 3) or state.shape[1:] != (2, 4):
        raise ValueError((cache.shape, state.shape))

    z, y, x = np.meshgrid(GRID_Z, GRID_Y, GRID_X, indexing="ij")
    upper = (z >= .25) & (y >= -1.95) & (y <= 1.2)
    delayed_cache = cache.copy()
    delayed_state = state.copy()
    for frame in range(OLD_EVENT, min(len(cache), CATCH_UP)):
        delayed_cache[frame, upper] = sample(cache[:, upper], frame)
    # State channels only drive the roof rails, pillars and sill response.  The
    # shader's locked-left-sheet gate keeps the already formed side dent fixed.
    for frame in range(OLD_EVENT, CATCH_UP):
        delayed_state[frame] = sample(state, frame)

    # No upper member moves before measured contact.  The old sample 176 is the
    # final zero-response state in both sources.
    assert np.max(np.abs(delayed_cache[OLD_EVENT:CONTACT, upper] - cache[OLD_EVENT - 1, upper])) == 0
    assert np.max(np.abs(delayed_state[OLD_EVENT:CONTACT])) == 0
    assert np.array_equal(delayed_cache[:, ~upper], cache[:, ~upper])
    assert np.array_equal(delayed_cache[CATCH_UP:], cache[CATCH_UP:])
    assert np.array_equal(delayed_state[CATCH_UP:], state[CATCH_UP:])

    cache_out = SCRATCH / "buckle-contact-locked.npz"
    structure_out = SCRATCH / "structure-contact-locked.npz"
    np.savez_compressed(cache_out, offset=delayed_cache.astype(np.float16))
    np.savez_compressed(
        structure_out,
        channels=packed["channels"],
        state=delayed_state,
        model_sha256=packed["model_sha256"],
        world_sha256=packed["world_sha256"],
        schema=np.asarray("axle-contact-locked-v1"),
    )
    report = {
        "schema": "axle-contact-locked-upper-structure-v1",
        "old_event_frame": OLD_EVENT,
        "measured_contact_gate_frame": CONTACT,
        "catch_up_frame": CATCH_UP,
        "contact_gate_seconds": CONTACT / 120,
        "upper_region_local_m": {"z_min": .25, "y": [-1.95, 1.2]},
        "non_upper_lattice_bit_identical": True,
        "after_catch_up_bit_identical": True,
        "rigid_pose_changed": False,
        "wheel_pose_changed": False,
        "camera_changed": False,
        "rope_changed": False,
        "source_cache_sha256": sha256(cache_path),
        "output_cache_sha256": sha256(cache_out),
        "source_structure_sha256": sha256(structure_path),
        "output_structure_sha256": sha256(structure_out),
    }
    (HERE / "contact-lock.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
