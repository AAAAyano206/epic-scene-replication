"""Load and deform the CC0 Tevy sedan from the Spindle physical state.

The returned geometry is a real, named vehicle mesh.  Damage is evaluated in
vehicle-local coordinates before the complete mesh is transformed by the
120 Hz rigid-body pose.  The same material state therefore determines the
silhouette, normals, depth and colour seen by every camera.

Coordinates are metres with +X right, +Y forward and +Z up.  ``tick`` always
means a row in Spindle's 120 Hz ``states.csv``.  The roof displacement uses
``d0`` .. ``d3`` directly because those columns already include their plastic
set.  It must never be added to ``p0`` .. ``p3``.
"""

from __future__ import annotations

from dataclasses import dataclass
import argparse
import hashlib
import json
from pathlib import Path
import struct
from typing import Any

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ASSET = (
    ROOT / "research/2026-12-17-switchyard/vehicles/assets/sedan.glb"
)
DEFAULT_STATES = (
    ROOT / "research/2026-12-23-spindle/free/evidence/states.csv"
)

_COMPONENT = {
    5120: np.dtype("i1"),
    5121: np.dtype("u1"),
    5122: np.dtype("<i2"),
    5123: np.dtype("<u2"),
    5125: np.dtype("<u4"),
    5126: np.dtype("<f4"),
}
_WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


@dataclass(frozen=True)
class Body:
    """Immutable local-space vehicle and its renderer-facing attributes."""

    position: np.ndarray
    normal: np.ndarray
    uv: np.ndarray
    index: np.ndarray
    linear_rgba: np.ndarray
    roughness: np.ndarray
    metallic: np.ndarray
    glass: np.ndarray
    paint: np.ndarray
    part: np.ndarray
    part_names: tuple[str, ...]
    wheel_centres: dict[int, np.ndarray]
    source: str
    source_sha256: str


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _read_glb(path: Path) -> tuple[dict[str, Any], bytes]:
    with path.open("rb") as stream:
        if stream.read(4) != b"glTF":
            raise ValueError(f"not a binary glTF file: {path}")
        version, declared = struct.unpack("<II", stream.read(8))
        if version != 2 or declared != path.stat().st_size:
            raise ValueError((version, declared, path.stat().st_size))
        json_size, json_type = struct.unpack("<I4s", stream.read(8))
        if json_type != b"JSON":
            raise ValueError("GLB does not begin with a JSON chunk")
        document = json.loads(stream.read(json_size).decode("utf-8"))
        stream.seek((stream.tell() + 3) & ~3)
        binary_size, binary_type = struct.unpack("<I4s", stream.read(8))
        if binary_type not in {b"BIN\x00", b"BIN "}:
            raise ValueError("GLB does not contain an embedded BIN chunk")
        binary = stream.read(binary_size)
    if len(binary) != binary_size:
        raise ValueError("truncated GLB binary chunk")
    return document, binary


def _node_matrix(node: dict[str, Any]) -> np.ndarray:
    if "matrix" in node:
        return np.asarray(node["matrix"], dtype="f8").reshape(4, 4).T
    translation = np.eye(4, dtype="f8")
    translation[:3, 3] = node.get("translation", [0.0, 0.0, 0.0])
    x, y, z, w = node.get("rotation", [0.0, 0.0, 0.0, 1.0])
    rotation = np.eye(4, dtype="f8")
    rotation[:3, :3] = (
        (1 - 2 * y * y - 2 * z * z, 2 * x * y - 2 * z * w, 2 * x * z + 2 * y * w),
        (2 * x * y + 2 * z * w, 1 - 2 * x * x - 2 * z * z, 2 * y * z - 2 * x * w),
        (2 * x * z - 2 * y * w, 2 * y * z + 2 * x * w, 1 - 2 * x * x - 2 * y * y),
    )
    scale = np.diag([*node.get("scale", [1.0, 1.0, 1.0]), 1.0])
    return translation @ rotation @ scale


class _Decoder:
    def __init__(self, document: dict[str, Any], binary: bytes):
        self.document = document
        self.binary = binary

    def accessor(self, index: int) -> np.ndarray:
        accessor = self.document["accessors"][index]
        if "sparse" in accessor:
            raise ValueError("sparse accessors are not supported by this asset loader")
        view = self.document["bufferViews"][accessor["bufferView"]]
        dtype = _COMPONENT[accessor["componentType"]]
        width = _WIDTH[accessor["type"]]
        count = accessor["count"]
        item_bytes = dtype.itemsize * width
        stride = view.get("byteStride", item_bytes)
        start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        if stride == item_bytes:
            result = np.frombuffer(
                self.binary, dtype=dtype, count=count * width, offset=start
            ).reshape(count, width)
        else:
            result = np.ndarray(
                (count, width),
                dtype=dtype,
                buffer=self.binary,
                offset=start,
                strides=(stride, dtype.itemsize),
            )
        result = np.array(result, copy=True)
        if accessor.get("normalized") and dtype.kind in "iu":
            if dtype.kind == "u":
                result = result.astype("f4") / np.iinfo(dtype).max
            else:
                result = np.maximum(
                    result.astype("f4") / np.iinfo(dtype).max, -1.0
                )
        return result

    def image(self, image_index: int) -> np.ndarray:
        image = self.document["images"][image_index]
        view = self.document["bufferViews"][image["bufferView"]]
        begin = view.get("byteOffset", 0)
        encoded = np.frombuffer(
            self.binary, dtype="u1", count=view["byteLength"], offset=begin
        )
        decoded = cv.imdecode(encoded, cv.IMREAD_UNCHANGED)
        if decoded is None:
            raise ValueError(f"could not decode embedded image {image_index}")
        if decoded.ndim == 2:
            decoded = cv.cvtColor(decoded, cv.COLOR_GRAY2RGBA)
        elif decoded.shape[2] == 3:
            decoded = cv.cvtColor(decoded, cv.COLOR_BGR2RGBA)
        else:
            decoded = cv.cvtColor(decoded, cv.COLOR_BGRA2RGBA)
        return decoded.astype("f4") / 255.0


def _srgb_to_linear(value: np.ndarray) -> np.ndarray:
    value = np.clip(value, 0.0, 1.0)
    return np.where(
        value <= 0.04045, value / 12.92, ((value + 0.055) / 1.055) ** 2.4
    )


def _sample(texture: np.ndarray, uv: np.ndarray) -> np.ndarray:
    height, width = texture.shape[:2]
    u = np.mod(uv[:, 0], 1.0) * (width - 1)
    # glTF UVs address the lower-left texture origin; OpenCV rows begin at top.
    v = (1.0 - np.mod(uv[:, 1], 1.0)) * (height - 1)
    x0 = np.floor(u).astype("i4")
    y0 = np.floor(v).astype("i4")
    x1 = np.minimum(x0 + 1, width - 1)
    y1 = np.minimum(y0 + 1, height - 1)
    fx = (u - x0)[:, None]
    fy = (v - y0)[:, None]
    upper = texture[y0, x0] * (1 - fx) + texture[y0, x1] * fx
    lower = texture[y1, x0] * (1 - fx) + texture[y1, x1] * fx
    return upper * (1 - fy) + lower * fy


def _world_matrices(document: dict[str, Any]) -> list[np.ndarray]:
    nodes = document["nodes"]
    parents = {child: parent for parent, node in enumerate(nodes) for child in node.get("children", [])}
    result: list[np.ndarray] = []
    for current in range(len(nodes)):
        chain = [current]
        while chain[-1] in parents:
            chain.append(parents[chain[-1]])
        transform = np.eye(4, dtype="f8")
        for node_index in reversed(chain):
            transform = transform @ _node_matrix(nodes[node_index])
        result.append(transform)
    return result


def _normalise_source(position: np.ndarray) -> np.ndarray:
    # Source: +X vehicle-left, +Y up, +Z forward.  The dimensions are the
    # audited values recorded by the existing Switchyard asset pipeline.
    result = np.column_stack(
        (-position[:, 0] * (1.98 / 2.102),
         position[:, 2] * (2.86 / 2.83),
         position[:, 1] * 1.0634)
    )
    # Centre the 2.86 m wheelbase and put its wheel centres on the physical rig.
    result[:, 1] -= 0.5 * ((1.475 * 2.86 / 2.83) + (-1.355 * 2.86 / 2.83))
    result[:, 2] += -0.449 - 0.334 * 1.0634
    return result.astype("f4")


def _normalise_normal(normal: np.ndarray) -> np.ndarray:
    result = np.column_stack(
        (-normal[:, 0] / (1.98 / 2.102),
         normal[:, 2] / (2.86 / 2.83),
         normal[:, 1] / 1.0634)
    )
    length = np.linalg.norm(result, axis=1, keepdims=True)
    return (result / np.maximum(length, 1e-12)).astype("f4")


def _bake_normal_map(
    position: np.ndarray,
    normal: np.ndarray,
    uv: np.ndarray,
    triangle: np.ndarray,
    texture: np.ndarray,
    scale: float,
) -> np.ndarray:
    """Bake a tangent-space texture into vertex normals for a simple PBR API."""
    p0, p1, p2 = (position[triangle[:, i]] for i in range(3))
    t0, t1, t2 = (uv[triangle[:, i]] for i in range(3))
    edge1, edge2 = p1 - p0, p2 - p0
    delta1, delta2 = t1 - t0, t2 - t0
    determinant = delta1[:, 0] * delta2[:, 1] - delta1[:, 1] * delta2[:, 0]
    usable = np.abs(determinant) > 1e-9
    tangent = np.zeros_like(position)
    face = np.zeros_like(edge1)
    face[usable] = (
        edge1[usable] * delta2[usable, 1, None]
        - edge2[usable] * delta1[usable, 1, None]
    ) / determinant[usable, None]
    for corner in range(3):
        np.add.at(tangent, triangle[:, corner], face)
    tangent -= normal * np.sum(tangent * normal, axis=1, keepdims=True)
    tangent /= np.maximum(np.linalg.norm(tangent, axis=1, keepdims=True), 1e-12)
    bitangent = np.cross(normal, tangent)
    sample = _sample(texture, uv)[:, :3] * 2.0 - 1.0
    sample[:, :2] *= scale
    result = tangent * sample[:, 0, None]
    result += bitangent * sample[:, 1, None]
    result += normal * sample[:, 2, None]
    missing = np.linalg.norm(tangent, axis=1) < 0.5
    result[missing] = normal[missing]
    return result / np.maximum(np.linalg.norm(result, axis=1, keepdims=True), 1e-12)


def load_body(
    asset: str | Path = DEFAULT_ASSET,
    cache_dir: str | Path | None = None,
) -> Body:
    """Load the named CC0 sedan and return a flattened renderer mesh."""
    asset = Path(asset).resolve()
    document, binary = _read_glb(asset)
    copyright_text = document.get("asset", {}).get("copyright", "")
    if "CC0" not in copyright_text:
        raise ValueError(f"vehicle asset has no embedded CC0 declaration: {asset}")
    decoder = _Decoder(document, binary)
    matrices = _world_matrices(document)
    images = [decoder.image(i) for i in range(len(document.get("images", [])))]
    textures = document.get("textures", [])
    materials = document.get("materials", [])

    positions: list[np.ndarray] = []
    normals: list[np.ndarray] = []
    uvs: list[np.ndarray] = []
    indices: list[np.ndarray] = []
    colours: list[np.ndarray] = []
    roughness: list[np.ndarray] = []
    metallic: list[np.ndarray] = []
    glass: list[np.ndarray] = []
    paint: list[np.ndarray] = []
    part: list[np.ndarray] = []
    names: list[str] = []
    wheel_centres: dict[int, np.ndarray] = {}
    vertex_offset = 0

    for node_index, node in enumerate(document["nodes"]):
        if "mesh" not in node:
            continue
        name = node.get("name", f"node-{node_index}")
        part_id = len(names)
        names.append(name)
        matrix = matrices[node_index]
        normal_matrix = np.linalg.inv(matrix[:3, :3]).T
        node_vertices: list[np.ndarray] = []
        for primitive in document["meshes"][node["mesh"]]["primitives"]:
            if primitive.get("mode", 4) != 4:
                raise ValueError(f"non-triangle primitive in {name}")
            attributes = primitive["attributes"]
            source_position = decoder.accessor(attributes["POSITION"]).astype("f8")
            count = len(source_position)
            homogeneous = np.column_stack((source_position, np.ones(count)))
            source_position = (homogeneous @ matrix.T)[:, :3]
            source_normal = decoder.accessor(attributes["NORMAL"]).astype("f8")
            source_normal = source_normal @ normal_matrix.T
            uv = (
                decoder.accessor(attributes["TEXCOORD_0"]).astype("f4")
                if "TEXCOORD_0" in attributes
                else np.zeros((count, 2), dtype="f4")
            )
            local_triangle = decoder.accessor(primitive["indices"]).reshape(-1, 3).astype("u4")
            triangle = local_triangle + vertex_offset
            material_index = primitive.get("material", -1)
            material = materials[material_index] if material_index >= 0 else {}
            pbr = material.get("pbrMetallicRoughness", {})
            factor = np.asarray(pbr.get("baseColorFactor", [1, 1, 1, 1]), dtype="f4")
            rgba = np.broadcast_to(factor, (count, 4)).copy()
            texture_info = pbr.get("baseColorTexture")
            if texture_info is not None:
                texture = textures[texture_info["index"]]
                sampled = _sample(images[texture["source"]], uv)
                sampled[:, :3] = _srgb_to_linear(sampled[:, :3])
                rgba *= sampled
            material_name = material.get("name", "").lower()
            is_glass = any(word in material_name for word in ("glass", "lens", "windshield"))
            is_paint = "paint" in material_name
            transformed = _normalise_source(source_position)
            transformed_normal = _normalise_normal(source_normal)
            normal_info = material.get("normalTexture")
            if normal_info is not None:
                texture = textures[normal_info["index"]]
                transformed_normal = _bake_normal_map(
                    transformed,
                    transformed_normal,
                    uv,
                    local_triangle,
                    images[texture["source"]],
                    float(normal_info.get("scale", 1.0)),
                )
            positions.append(transformed)
            node_vertices.append(transformed)
            normals.append(transformed_normal)
            uvs.append(uv)
            indices.append(triangle)
            colours.append(rgba)
            roughness.append(np.full(count, pbr.get("roughnessFactor", 1.0), "f4"))
            metallic.append(np.full(count, pbr.get("metallicFactor", 1.0), "f4"))
            glass.append(np.full(count, is_glass, "?"))
            paint.append(np.full(count, is_paint, "?"))
            part.append(np.full(count, part_id, "u2"))
            vertex_offset += count
        if name.startswith("wheel_") and node_vertices:
            wheel_centres[part_id] = np.concatenate(node_vertices).mean(axis=0).astype("f4")

    all_position = np.concatenate(positions)
    all_normal = np.concatenate(normals)
    all_part = np.concatenate(part)
    for part_id, name in enumerate(names):
        if not name.startswith("wheel_"):
            continue
        selected = all_part == part_id
        centre = all_position[selected].mean(axis=0)
        radial = all_position[selected, 1:3] - centre[1:3]
        radius = float(np.linalg.norm(radial, axis=1).max())
        if not 0.28 < radius < 0.40:
            raise ValueError((name, radius))
        radial_scale = 0.31 / radius
        all_position[selected, 1:3] = centre[1:3] + radial * radial_scale
        all_normal[selected, 1:3] /= radial_scale
    # The physical side-contact shell sits at x=-1.064 m.  Scale the complete
    # body once so its actual left door skin is the contact surface, with no
    # screen-space offset or invisible gap.
    left_door_ids = [names.index("door_FL_body"), names.index("door_RL_body")]
    left_door = np.isin(all_part, left_door_ids)
    side_scale = 1.064 / abs(float(all_position[left_door, 0].min()))
    all_position[:, 0] *= side_scale
    all_normal[:, 0] /= side_scale
    all_normal /= np.maximum(np.linalg.norm(all_normal, axis=1, keepdims=True), 1e-12)
    wheel_centres = {
        part_id: all_position[all_part == part_id].mean(axis=0).astype("f4")
        for part_id, name in enumerate(names)
        if name.startswith("wheel_")
    }
    result = Body(
        position=all_position,
        normal=all_normal,
        uv=np.concatenate(uvs),
        index=np.concatenate(indices),
        linear_rgba=np.concatenate(colours),
        roughness=np.concatenate(roughness),
        metallic=np.concatenate(metallic),
        glass=np.concatenate(glass),
        paint=np.concatenate(paint),
        part=all_part,
        part_names=tuple(names),
        wheel_centres=wheel_centres,
        source=str(asset),
        source_sha256=_sha256(asset),
    )
    _validate_body(result)
    if cache_dir is not None:
        export_base(result, cache_dir)
    return result


def _validate_body(body: Body) -> None:
    count = len(body.position)
    if count < 90_000 or len(body.index) < 100_000:
        raise ValueError((count, len(body.index)))
    for array in (
        body.normal, body.uv, body.linear_rgba, body.roughness, body.metallic,
        body.glass, body.paint, body.part,
    ):
        if len(array) != count:
            raise ValueError((array.shape, count))
    if body.index.max(initial=0) >= count or body.index.min(initial=0) < 0:
        raise ValueError("triangle index outside vertex range")
    if not np.isfinite(body.position).all() or not np.isfinite(body.normal).all():
        raise ValueError("non-finite vehicle geometry")
    if len(body.wheel_centres) != 4:
        raise ValueError(f"expected four separate wheel meshes: {body.wheel_centres}")
    needed = {"door_FL_body", "door_RL_body", "underbody", "glass_windshield"}
    if not needed.issubset(body.part_names):
        raise ValueError(needed - set(body.part_names))


def read_states(path: str | Path = DEFAULT_STATES) -> np.recarray:
    states = np.genfromtxt(path, delimiter=",", names=True).view(np.recarray)
    if len(states) != 480 or not np.array_equal(states.tick, np.arange(480)):
        raise ValueError("expected exactly 480 sequential 120 Hz physical states")
    for name in ("x", "y", "z", "qw", "qx", "qy", "qz", "door", "d0", "d1", "d2", "d3"):
        if name not in states.dtype.names:
            raise ValueError(f"missing state field {name}")
    return states


def _smoothstep(edge0: float, edge1: float, value: np.ndarray) -> np.ndarray:
    t = np.clip((value - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _roof_crush(position: np.ndarray, support: np.ndarray) -> np.ndarray:
    """Continuous total roof travel through the four support measurements."""
    tx = np.clip((position[:, 0] + 0.62) / 1.24, 0.0, 1.0)
    ty = np.clip((position[:, 1] + 0.90) / 1.76, 0.0, 1.0)
    rear = support[0] * (1 - tx) + support[1] * tx
    front = support[2] * (1 - tx) + support[3] * tx
    travel_z = rear * (1 - ty) + front * ty
    vertical = _smoothstep(0.04, 0.68, position[:, 2])
    footprint = _smoothstep(-1.28, -0.88, position[:, 1])
    footprint *= 1.0 - _smoothstep(0.86, 1.28, position[:, 1])
    footprint *= _smoothstep(-0.93, -0.62, position[:, 0])
    footprint *= 1.0 - _smoothstep(0.62, 0.93, position[:, 0])
    return travel_z * vertical * footprint


def old_damage_mask(body: Body) -> np.ndarray:
    """Vertices whose persistent shape is governed only by ``state.door``."""
    ids = [
        i for i, name in enumerate(body.part_names)
        if name in {"door_FL_body", "door_RL_body"}
    ]
    y, z = body.position[:, 1], body.position[:, 2]
    panel = np.exp(-((y + 0.12) / 1.08) ** 4)
    panel *= np.exp(-((z - 0.05) / 0.52) ** 4)
    return np.isin(body.part, ids) & (body.position[:, 0] < -0.35) & (panel > 0.08)


def _deform_local(body: Body, state: np.record, travel: float, coupled=False) -> tuple[np.ndarray, np.ndarray]:
    position = body.position.copy()
    normal = body.normal.copy()

    # Rotate each real wheel assembly about its own mesh centre.  Wheel nodes
    # remain distinct from the body and are never included in panel crush.
    angle = -travel / 0.31
    cosine, sine = np.cos(angle), np.sin(angle)
    wheel_rotation = np.array(((1, 0, 0), (0, cosine, -sine), (0, sine, cosine)), dtype="f4")
    wheel_mask = np.zeros(len(position), dtype=bool)
    for part_id, centre in body.wheel_centres.items():
        selected = body.part == part_id
        wheel_mask |= selected
        position[selected] = (position[selected] - centre) @ wheel_rotation.T + centre
        normal[selected] = normal[selected] @ wheel_rotation.T

    # The left-door plastic variable is the sole driver of the old damage.
    # Once it freezes, the same input produces bit-identical local geometry.
    left = old_damage_mask(body)
    y, z = position[:, 1], position[:, 2]
    panel = np.exp(-((y + 0.12) / 1.08) ** 4) * np.exp(-((z - 0.05) / 0.52) ** 4)
    crease = 0.70 + 0.18 * np.cos((y + 0.05) * 8.1) + 0.12 * np.cos((z - 0.02) * 13.7)
    inward = float(state.door) * panel * np.clip(crease, 0.38, 1.0)
    if coupled:
        # Intrusion drives the inner card, B pillar and hardware. A continuous
        # taper through the jamb prevents the inner shell overtaking the skin.
        shared = {"body","interior","handle_FL","handle_RL","card_FL","card_RL",
                  "door_FL_body","door_RL_body","mirror_L","belt_FL","belt_RL",
                  "door_FL_glass_side_L","door_RL_glass_side_L","window_trim_L",
                  "glass_side_L","pillar_lining","belts_headrests","repeater_L"}
        zone = np.isin(body.part,[i for i,n in enumerate(body.part_names) if n in shared])
        depth = _smoothstep(.37,.80,-position[:,0])
        left = zone & (position[:,0] < -.37)
        falloff=1.-_smoothstep(.18,.50,z)
        inward *= depth*falloff
        # The cabin trim has a coarser tessellation; use a backing clearance
        # measured from the intrusion envelope, not the local crease peaks.
        backing=np.isin(body.part,[i for i,n in enumerate(body.part_names) if n in ("card_FL","card_RL","interior","belts_headrests","belt_FL","belt_RL")])
        inward[backing]=float(state.door)*1.15*depth[backing]*falloff[backing]

    position[left, 0] += inward[left]
    # Recompute a deterministic local normal approximation from the analytic
    # displacement gradient.  This retains the crease in all PBR passes.
    gy = inward * (-4.0 * ((y + 0.12) / 1.08) ** 3 / 1.08)
    gz = inward * (-4.0 * ((z - 0.05) / 0.52) ** 3 / 0.52)
    if coupled:
        gy-=float(state.door)*panel*1.458*np.sin((y+.05)*8.1)*depth*falloff
        gz-=float(state.door)*panel*1.644*np.sin((z-.02)*13.7)*depth*falloff
        gy*=normal[:,0]
        gz*=normal[:,0]
    normal[left, 1] -= gy[left]
    normal[left, 2] -= gz[left]

    # Bilinear interpolation of the four measured supports.  The d fields are
    # total support travel.  p is intentionally absent from this expression.
    support = np.maximum(
        np.array((state.d0, state.d1, state.d2, state.d3), dtype="f4"), 0.0
    )
    structure_names = {
        "body", "door_FL_glass_side_L", "door_FR_glass_side_R",
        "door_RL_glass_side_L", "door_RR_glass_side_R", "glass_rear",
        "glass_side_L", "glass_side_R", "glass_windshield", "headliner",
        "pillar_lining", "roof_fin", "window_trim_L", "window_trim_R",
    }
    structure_ids = np.array([i for i, name in enumerate(body.part_names) if name in structure_names], dtype="i4")
    structure = np.isin(body.part, structure_ids) & ~wheel_mask
    crush = _roof_crush(position, support)
    position[structure, 2] -= crush[structure]
    # Transform source normals by the deformation Jacobian.  Numerical
    # derivatives are evaluated only once per vertex and are deterministic.
    epsilon = 1e-3
    gradient = []
    for axis in range(3):
        displaced = position.copy()
        displaced[:, axis] += epsilon
        # Undo the just-applied vertical offset for evaluation in source space.
        displaced[:, 2] += crush
        gradient.append((_roof_crush(displaced, support) - crush) / epsilon)
    cx, cy, cz = gradient
    denominator = np.maximum(1.0 - cz, 0.15)
    original_z = normal[:, 2].copy()
    normal[structure, 0] += (cx * original_z / denominator)[structure]
    normal[structure, 1] += (cy * original_z / denominator)[structure]
    normal[structure, 2] = (original_z / denominator)[structure]
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
    return position.astype("f4"), normal.astype("f4")


def _quaternion_matrix(state: np.record) -> np.ndarray:
    w, x, y, z = map(float, (state.qw, state.qx, state.qy, state.qz))
    scale = 2.0 / max(w * w + x * x + y * y + z * z, 1e-16)
    return np.array(
        (
            (1 - scale * (y * y + z * z), scale * (x * y - z * w), scale * (x * z + y * w)),
            (scale * (x * y + z * w), 1 - scale * (x * x + z * z), scale * (y * z - x * w)),
            (scale * (x * z - y * w), scale * (y * z + x * w), 1 - scale * (x * x + y * y)),
        ),
        dtype="f4",
    )


def deform_tick(
    body: Body,
    states: np.recarray,
    tick: int,
    *,
    damage: bool = True, coupled: bool = False,
) -> dict[str, Any]:
    """Return a complete world-space renderer mesh for one 120 Hz tick."""
    if not 0 <= tick < len(states):
        raise IndexError(tick)
    state = states[tick]
    local, local_normal = (
        _deform_local(body, state, float(state.y - states[0].y), coupled)
        if damage
        else _deform_local(body, states[0], float(state.y - states[0].y))
    )
    rotation = _quaternion_matrix(state)
    translation = np.array((state.x, state.y, state.z), dtype="f4")
    return {
        "position": local @ rotation.T + translation,
        "position_local": local,
        "normal": local_normal @ rotation.T,
        "uv": body.uv,
        "index": body.index,
        "linear_rgba": body.linear_rgba,
        "roughness": body.roughness,
        "metallic": body.metallic,
        "glass": body.glass,
        "paint": body.paint,
        "part": body.part,
        "part_names": body.part_names,
        "old_damage": old_damage_mask(body),
        "car_position": translation,
        "car_quaternion_wxyz": np.array((state.qw, state.qx, state.qy, state.qz), dtype="f4"),
        "door_m": float(state.door) if damage else 0.0,
        "roof_total_m": (
            np.array((state.d0, state.d1, state.d2, state.d3), dtype="f4")
            if damage
            else np.zeros(4, dtype="f4")
        ),
        "tick": int(tick),
    }


def repaint(
    mesh: dict[str, Any],
    linear_rgb: tuple[float, float, float],
    parts: set[str] | None = None,
) -> dict[str, Any]:
    """Copy a mesh and recolour its paint while preserving glass and trim."""
    output = dict(mesh)
    colour = np.asarray(linear_rgb, dtype="f4")
    if colour.shape != (3,) or np.any(colour < 0) or np.any(colour > 1):
        raise ValueError("linear_rgb must contain three values in [0, 1]")
    selected = np.asarray(mesh["paint"], dtype=bool).copy()
    if parts is not None:
        ids = [i for i, name in enumerate(mesh["part_names"]) if name in parts]
        selected &= np.isin(mesh["part"], ids)
    rgba = np.array(mesh["linear_rgba"], copy=True)
    rgba[selected, :3] = colour
    output["linear_rgba"] = rgba
    return output


def police_livery(mesh: dict[str, Any]) -> dict[str, Any]:
    """Apply police colours to the actual paint primitives in the mesh."""
    result = repaint(mesh, (0.0030, 0.0042, 0.0060))
    white_doors = {"door_FL_body", "door_FR_body", "door_RL_body", "door_RR_body"}
    return repaint(result, (0.54, 0.58, 0.62), parts=white_doors)


def export_base(body: Body, output: str | Path) -> None:
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output / "base.npz",
        position=body.position,
        normal=body.normal,
        uv=body.uv,
        index=body.index,
        linear_rgba=body.linear_rgba,
        roughness=body.roughness,
        metallic=body.metallic,
        glass=body.glass,
        paint=body.paint,
        part=body.part,
        part_names=np.asarray(body.part_names),
    )
    manifest = {
        "source": body.source,
        "source_sha256": body.source_sha256,
        "license": "CC0-1.0",
        "coordinate_system": "+X right, +Y forward, +Z up; metres",
        "linear_rgb": True,
        "vertices": len(body.position),
        "triangles": len(body.index),
        "parts": list(body.part_names),
        "bounds_m": [body.position.min(axis=0).tolist(), body.position.max(axis=0).tolist()],
        "left_door_contact_x_m": float(
            body.position[old_damage_mask(body), 0].min()
        ),
        "old_damage_vertices": int(old_damage_mask(body).sum()),
        "wheel_centres_m": {body.part_names[key]: value.tolist() for key, value in body.wheel_centres.items()},
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    )


def export_motion(states: np.recarray, output: str | Path) -> None:
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    names = ("x", "y", "z", "qw", "qx", "qy", "qz", "door", "d0", "d1", "d2", "d3")
    np.savez_compressed(
        output / "motion.npz",
        tick=states.tick.astype("u2"),
        **{name: np.asarray(states[name], dtype="f4") for name in names},
    )


def _main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--asset", type=Path, default=DEFAULT_ASSET)
    parser.add_argument("--states", type=Path, default=DEFAULT_STATES)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    body = load_body(arguments.asset, arguments.output)
    states = read_states(arguments.states)
    export_motion(states, arguments.output)
    # Export a small set of actual deformed vertices for cross-renderer tests.
    selected = (0, 84, 198, 240, 475, 479)
    sample = {f"position_{tick}": deform_tick(body, states, tick)["position"] for tick in selected}
    np.savez_compressed(arguments.output / "samples.npz", **sample)
    print(json.dumps({"vertices": len(body.position), "triangles": len(body.index), "ticks": len(states)}))


if __name__ == "__main__":
    _main()
