"""Minimal GLB reader for decoded Tevy traffic vehicles.

The output coordinate system matches the chase solver. X points to vehicle
right, Y points forward, and Z points up. Triangles are expanded because the
ModernGL vehicle path consumes non-indexed vertices.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np


COMPONENTS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16,
              5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def _quat(value: list[float]) -> np.ndarray:
    x, y, z, w = value
    return np.array([
        [1 - 2*y*y - 2*z*z, 2*x*y - 2*z*w, 2*x*z + 2*y*w],
        [2*x*y + 2*z*w, 1 - 2*x*x - 2*z*z, 2*y*z - 2*x*w],
        [2*x*z - 2*y*w, 2*y*z + 2*x*w, 1 - 2*x*x - 2*y*y],
    ], np.float64)


def _matrix(node: dict) -> np.ndarray:
    if "matrix" in node:
        return np.asarray(node["matrix"], np.float64).reshape(4, 4).T
    result = np.eye(4)
    result[:3, :3] = _quat(node.get("rotation", [0, 0, 0, 1]))
    result[:3, :3] *= np.asarray(node.get("scale", [1, 1, 1]))[None]
    result[:3, 3] = node.get("translation", [0, 0, 0])
    return result


def _document(path: Path) -> tuple[dict, memoryview]:
    raw = path.read_bytes()
    if raw[:4] != b"glTF":
        raise ValueError(f"not a GLB: {path}")
    json_size = struct.unpack_from("<I", raw, 12)[0]
    document = json.loads(raw[20:20 + json_size])
    bin_at = 20 + ((json_size + 3) & ~3)
    bin_size, bin_type = struct.unpack_from("<II", raw, bin_at)
    if bin_type != 0x004E4942:
        raise ValueError("missing binary GLB chunk")
    return document, memoryview(raw)[bin_at + 8:bin_at + 8 + bin_size]


def _accessor(document: dict, binary: memoryview, index: int) -> np.ndarray:
    spec = document["accessors"][index]
    view = document["bufferViews"][spec["bufferView"]]
    dtype = np.dtype(COMPONENTS[spec["componentType"]]).newbyteorder("<")
    width = WIDTH[spec["type"]]
    offset = int(view.get("byteOffset", 0)) + int(spec.get("byteOffset", 0))
    stride = int(view.get("byteStride", dtype.itemsize * width))
    rows = np.ndarray((spec["count"], width), dtype=dtype, buffer=binary,
                      offset=offset, strides=(stride, dtype.itemsize)).copy()
    if spec.get("normalized") and dtype.kind != "f":
        limit = np.iinfo(dtype)
        denominator = max(abs(limit.min), limit.max)
        rows = np.maximum(rows.astype(np.float32) / denominator, -1.0)
    return rows[:, 0] if width == 1 else rows


def _material(name: str) -> int:
    name = name.lower()
    if "glass" in name or "screen" in name:
        return 3
    if "tire" in name:
        return 4
    if "rim_paint" in name:
        return 5
    if "chrome" in name or "rim_machined" in name or "mirror_glass" in name:
        return 6
    if "lamp_red" in name or "light_rear" in name or "backlight" in name:
        return 9
    if "light_front" in name or "sign_glow" in name:
        return 10
    if "lamp_amber" in name or "reflector" in name:
        return 13
    if "plate" in name or "door_panel" in name:
        return 15
    if "paint" in name or "checker" in name:
        return 2
    if "brake" in name or "caliper" in name:
        return 14
    if any(word in name for word in ("interior", "seat", "leather", "lace")):
        return 8
    return 7


def load(path: Path) -> tuple[np.ndarray, dict]:
    document, binary = _document(path)
    parents: dict[int, int] = {}
    for parent, node in enumerate(document["nodes"]):
        for child in node.get("children", []):
            parents[child] = parent

    world: dict[int, np.ndarray] = {}
    def transform(index: int) -> np.ndarray:
        if index not in world:
            local = _matrix(document["nodes"][index])
            world[index] = transform(parents[index]) @ local if index in parents else local
        return world[index]

    materials = [entry.get("name", "") for entry in document.get("materials", [])]
    rows = []
    wheels = {}
    conversion = np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]], np.float64)
    wheel_keys = {"wheel_fl": 1, "wheel_fr": 2, "wheel_rl": 3, "wheel_rr": 4}
    for node_index, node in enumerate(document["nodes"]):
        if "mesh" not in node:
            continue
        lineage = []
        cursor = node_index
        while True:
            lineage.append(document["nodes"][cursor].get("name", "").lower())
            if cursor not in parents:
                break
            cursor = parents[cursor]
        wheel = next((value for key, value in wheel_keys.items()
                      if any(name == key or name.startswith(key + "_") for name in lineage)), 0)
        matrix = transform(node_index)
        linear = matrix[:3, :3]
        normal_matrix = np.linalg.inv(linear).T
        mesh = document["meshes"][node["mesh"]]
        for primitive in mesh["primitives"]:
            if primitive.get("mode", 4) != 4:
                continue
            position = _accessor(document, binary, primitive["attributes"]["POSITION"])
            normal = _accessor(document, binary, primitive["attributes"]["NORMAL"])
            index = _accessor(document, binary, primitive["indices"]).astype(np.int64)
            if len(index) % 3:
                raise ValueError("triangle index count is not divisible by three")
            xyz = position @ linear.T + matrix[:3, 3]
            norm = normal @ normal_matrix.T
            norm /= np.maximum(np.linalg.norm(norm, axis=1, keepdims=True), 1e-8)
            xyz = xyz @ conversion.T
            norm = norm @ conversion.T
            xyz, norm = xyz[index], norm[index]
            material = _material(materials[primitive.get("material", 0)])
            centre = np.zeros(3, np.float32)
            if wheel:
                centre = (matrix[:3, 3] @ conversion.T).astype(np.float32)
                wheels[wheel] = centre.tolist()
            count = len(index)
            rows.append(np.column_stack((
                xyz, norm, np.full((count, 2), wheel), np.full(count, material),
                np.tile(centre, (count, 1)), np.zeros((count, 4)),
            )).astype(np.float32))
    data = np.vstack(rows)
    if not np.isfinite(data).all() or len(data) % 3:
        raise ValueError("invalid expanded vehicle mesh")
    report = {
        "vertices": len(data), "triangles": len(data) // 3,
        "bounds_min": data[:, :3].min(0).tolist(),
        "bounds_max": data[:, :3].max(0).tolist(),
        "wheel_centres": wheels,
    }
    return data, report
