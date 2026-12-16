#!/usr/bin/env python3
"""Minimal renderer-facing reader for the V13 damage track."""

from __future__ import annotations

from pathlib import Path
import numpy as np


HERE = Path(__file__).resolve().parent


class DamageTrack:
    def __init__(self, path: Path = HERE / "damage-120hz.npz") -> None:
        self._data = np.load(path, allow_pickle=False)
        self.fps = int(self._data["fps"])
        self.frames = int(self._data["frames"])
        self.rest = self._data["cage_rest_local"]
        self.edges = self._data["cage_edges"]
        self.zones = self._data["cage_zone"]
        self.glass_release_frame = self._data["glass_shard_release_frame"]
        self.component_release_frame = self._data["component_release_frame"]

    def frame(self, index: int) -> dict[str, np.ndarray]:
        if not 0 <= index < self.frames:
            raise IndexError(index)
        return {
            "cage_local": self.rest + self._data["cage_displacement_local"][index],
            "cage_displacement_local": self._data["cage_displacement_local"][index],
            "plastic_local": self._data["cage_plastic_local"][index],
            "damage": self._data["cage_damage"][index],
            "glass_crack": self._data["glass_crack"][index],
            "glass_world": self._data["glass_shard_vertices_world"][index],
            "glass_released": self._data["glass_shard_released"][index],
            "components_world": self._data["component_vertices_world"][index],
            "component_state": self._data["component_state"][index],
        }

    def close(self) -> None:
        self._data.close()

    def __enter__(self) -> "DamageTrack":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


if __name__ == "__main__":
    track = DamageTrack()
    final = track.frame(track.frames - 1)
    print(track.frames, track.fps, final["cage_local"].shape, int(final["glass_released"].sum()))
    track.close()
