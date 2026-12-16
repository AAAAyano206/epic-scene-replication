#!/usr/bin/env python3
"""Minimal renderer-facing accessors for the 96 Hz damage track."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np


HERE = Path(__file__).resolve().parent


class DamageTrack:
    """Read one frame without copying the dense panel and trim arrays."""

    def __init__(self, directory: Path = HERE) -> None:
        self.payload = json.loads((directory / "shot-087-96hz.json").read_text(encoding="utf-8"))
        self.dense = np.load(directory / "deformation-96hz.npz", mmap_mode="r")

    def close(self) -> None:
        self.dense.close()

    def frame(self, index: int) -> dict[str, Any]:
        if not 0 <= index < len(self.payload["frames"]):
            raise IndexError(index)
        return self.payload["frames"][index]

    def vehicle_pose(self, index: int, vehicle: str) -> tuple[np.ndarray, float]:
        state = self.frame(index)["vehicles"][vehicle]
        position = state["position_m"]
        return np.array((position["x"], position["y"], 0.0), dtype=np.float32), float(state["yaw_rad"])

    def component(self, index: int, vehicle: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        prefix = "black" if vehicle == "black_square_suv" else "yellow"
        return (
            self.dense[prefix + "_panel"][index],
            self.dense[prefix + "_trim"][index],
            self.dense[prefix + "_mount_intact"][index].astype(bool),
        )


if __name__ == "__main__":
    track = DamageTrack()
    try:
        frame = track.frame(96)
        panel, trim, mounts = track.component(96, "black_square_suv")
        print(frame["time_s"], frame["contact"]["active"], panel.shape, trim.shape, mounts.tolist())
    finally:
        track.close()
