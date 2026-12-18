"""Install exact B-camera tracks and hide every dynamic actor for RGBD survey."""
from __future__ import annotations

import os
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix


def _hide_tree(root) -> None:
    root.hide_render = True
    for child in root.children_recursive:
        child.hide_render = True


def install(cam, frames, track, cars, vault, rigs) -> None:
    camera_path = Path(os.environ["STATIC_CAMERA"])
    with np.load(camera_path, allow_pickle=False) as data:
        world = data["world"]
        lens = data["lens"]
    local = np.clip(np.asarray(frames, dtype=int) - 6120, 0, len(world) - 1)
    matrices = world[local]
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.rotation_mode = "QUATERNION"
    rotations = [Matrix(matrix[:3, :3]).to_quaternion() for matrix in matrices]
    for index in range(1, len(rotations)):
        if rotations[index].dot(rotations[index - 1]) < 0:
            rotations[index].negate()
    track(cam, "location", matrices[:, :3, 3], frames)
    track(cam, "rotation_quaternion", rotations, frames)
    track(cam.data, "lens", lens[local], frames, 0)
    cam.data.dof.use_dof = False
    for car in cars.values():
        _hide_tree(car.root)
    _hide_tree(vault)
    _hide_tree(rigs.carrier)
    for cable, ends in rigs.ob:
        cable.hide_render = True
        for end in ends:
            end.hide_render = True
    print("STATIC RGBD", len(frames), "camera keys", flush=True)
