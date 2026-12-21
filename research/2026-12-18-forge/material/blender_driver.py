"""Blender adapter for the Forge dense material-shell cache."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import bpy
import numpy as np


PARTS = ("body", "bonnet", "boot", "door_", "glass_", "window_trim", "pillar_",
         "headlamp", "taillamp", "grille", "mirror_", "handle_", "wipers")


def matrix(value) -> np.ndarray:
    return np.asarray([[float(x) for x in row] for row in value], dtype=np.float64)


def transform(points: np.ndarray, value: np.ndarray) -> np.ndarray:
    return points @ value[:3, :3].T + value[:3, 3]


def bind(points: np.ndarray, cage: np.ndarray, count: int = 12):
    d2 = np.sum((points[:, None] - cage[None]) ** 2, axis=2)
    nearest = np.argpartition(d2, count - 1, axis=1)[:, :count]
    chosen = np.take_along_axis(d2, nearest, axis=1)
    scale = np.maximum(chosen.min(axis=1, keepdims=True), 0.0018)
    weight = np.exp(-chosen / scale / 3.2) / np.maximum(chosen, 0.0008)
    weight /= weight.sum(axis=1, keepdims=True)
    return nearest.astype(np.uint16), weight.astype(np.float32)


@dataclass
class Mesh:
    obj: object
    original: np.ndarray
    nodes: np.ndarray
    weights: np.ndarray
    to_object: np.ndarray

    def apply(self, displacement: np.ndarray) -> None:
        delta = np.einsum("vki,vk->vi", displacement[self.nodes], self.weights, optimize=True)
        local = transform(self.original + delta, self.to_object)
        self.obj.data.vertices.foreach_set("co", np.ascontiguousarray(local, dtype=np.float32).ravel())
        self.obj.data.update()


class MaterialShellDriver:
    def __init__(self, cars: dict, state: np.ndarray, names: Iterable[str], path: str | Path):
        data = np.load(path, allow_pickle=False)
        if str(data["schema"]) != "forge-material-shell-v1":
            raise ValueError("Forge material cache schema mismatch")
        self.start, self.stop = int(data["absolute_start"]), int(data["absolute_stop"])
        self.rest = data["rest"].astype(np.float32)
        self.displacement = data["displacement"]
        self.vehicle_names = list(map(str, data["vehicle_names"]))
        self.bindings = [[] for _ in self.vehicle_names]
        fleet_names = list(map(str, names))
        bpy.context.view_layer.update()
        for state_index, car in cars.items():
            name = fleet_names[state_index]
            if name not in self.vehicle_names:
                continue
            slot = self.vehicle_names.index(name)
            inverse = matrix(car.motion.matrix_world.inverted())
            prefix = f"fleet.police.{car.index:02d}."
            for obj in bpy.data.objects:
                source = str(obj.get("source_part", "")).split(".")[0]
                if obj.type != "MESH" or not obj.name.startswith(prefix) or not source.startswith(PARTS):
                    continue
                obj.data = obj.data.copy()
                flat = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
                obj.data.vertices.foreach_get("co", flat)
                object_to_car = inverse @ matrix(obj.matrix_world)
                original = transform(flat.reshape(-1, 3), object_to_car).astype(np.float32)
                nodes, weights = bind(original, self.rest)
                self.bindings[slot].append(Mesh(obj, original, nodes, weights, np.linalg.inv(object_to_car)))
    def apply(self, absolute_index: int) -> None:
        local = int(np.clip(absolute_index - self.start, 0, self.stop - self.start))
        for slot, meshes in enumerate(self.bindings):
            value = self.displacement[local, slot].astype(np.float32)
            # The base StructureSystem rewrites these vertices immediately
            # before us.  Apply on every call even when two neighbouring Forge
            # samples are identical, otherwise a repeated frame would fall
            # back to the coarse cage.
            for mesh in meshes:
                mesh.apply(value)


class CompositeDriver:
    """Keep old glass/panel release, then replace outer-shell deformation."""
    def __init__(self, base, material: MaterialShellDriver):
        self.base, self.material = base, material

    def apply(self, index: int) -> None:
        if self.base is not None:
            self.base.apply(index)
        self.material.apply(index)


def wrap(base, cars, state, names, cache_path):
    return CompositeDriver(base, MaterialShellDriver(cars, state, names, cache_path))


__all__ = ["MaterialShellDriver", "CompositeDriver", "wrap"]
