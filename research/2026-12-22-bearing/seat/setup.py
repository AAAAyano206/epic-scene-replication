"""Apply the Bearing Seat pose to the shared Rivet world."""

from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
HIT = 6433 * 5


def apply(world: dict[str, np.ndarray], motion_path: Path | None = None) -> dict[str, np.ndarray]:
    motion = np.load(motion_path or HERE / "motion.npz", allow_pickle=False)
    world["pos"][HIT:HIT + 480, 3] = motion["position_m"]
    world["rot"][HIT:HIT + 480, 3] = motion["rotation"]
    return world
