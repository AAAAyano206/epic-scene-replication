"""Apply the audited four-second feedback pose to a Rivet world dictionary."""

from __future__ import annotations

from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
HIT = 6433 * 5
FRAMES = 480


def apply(world: dict[str, np.ndarray], motion_path: Path | None = None) -> dict[str, np.ndarray]:
    """Replace only the police pose for the shared four-second shot."""
    source = motion_path or HERE / "motion.npz"
    motion = np.load(source, allow_pickle=False)
    if motion["position_m"].shape != (FRAMES, 3) or motion["rotation"].shape != (FRAMES, 3, 3):
        raise ValueError((motion["position_m"].shape, motion["rotation"].shape))
    world["pos"][HIT : HIT + FRAMES, 3] = motion["position_m"]
    world["rot"][HIT : HIT + FRAMES, 3] = motion["rotation"]
    return world
