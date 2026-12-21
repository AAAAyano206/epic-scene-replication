"""Part-aware coachwork adapter for the Foundry material-shell cache.

The dense cache remains the authority for permanent deformation.  This module
adds only sub-centimetre buckling on the real Tevy mesh and a vertex attribute
for road abrasion.  Both are strictly zero before the first non-zero cache
sample.  Detached panels created by ``StructureSystem`` are intentionally not
bound a second time.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import bpy
import numpy as np


DEFORM_PARTS = (
    "body", "bonnet_body", "boot_body", "door_", "glass_", "window_trim",
    "pillar_", "headlamp", "taillamp", "grille", "mirror_", "handle_", "wipers",
)
METAL_PARTS = ("body", "bonnet_body", "boot_body", "door_", "window_trim", "pillar_")
ATTRIBUTE = "foundry_exposed_metal"


def matrix(value) -> np.ndarray:
    return np.asarray([[float(x) for x in row] for row in value], dtype=np.float64)


def transform(points: np.ndarray, value: np.ndarray) -> np.ndarray:
    return points @ value[:3, :3].T + value[:3, 3]


def bind(points: np.ndarray, cage: np.ndarray, count: int = 12):
    """Return stable inverse-distance bindings to the dense structural cage."""
    count = min(count, len(cage))
    d2 = np.sum((points[:, None] - cage[None]) ** 2, axis=2)
    nearest = np.argpartition(d2, count - 1, axis=1)[:, :count]
    chosen = np.take_along_axis(d2, nearest, axis=1)
    scale = np.maximum(chosen.min(axis=1, keepdims=True), 0.0018)
    weight = np.exp(-chosen / scale / 3.2) / np.maximum(chosen, 0.0008)
    weight /= weight.sum(axis=1, keepdims=True)
    return nearest.astype(np.uint16), weight.astype(np.float32)


def wrinkle(original: np.ndarray, normal: np.ndarray, delta: np.ndarray,
            damage: np.ndarray, metal: bool) -> tuple[np.ndarray, np.ndarray]:
    """Apply bounded, strain-gated sheet buckling in vehicle coordinates.

    The phase is evaluated on imported vertices, so the result is attached to
    the panel surface rather than drawn as an independent seam.  The returned
    abrasion value is only a damage precursor.  World-space road contact is
    added after object transforms are evaluated.
    """
    if not metal or not np.any(delta):
        return original + delta, np.zeros(len(original), dtype=np.float32)
    deformation = np.linalg.norm(delta, axis=1)
    severity = np.clip(deformation / 0.105 + damage * 0.72, 0.0, 1.0)
    active = np.clip((severity - 0.065) / 0.935, 0.0, 1.0)
    # Short, intersecting wavelengths read as sheet buckling without changing
    # the sedan silhouette by more than 7.5 millimetres.
    phase = (
        np.sin(original[:, 0] * 41.0 + original[:, 1] * 13.0)
        + 0.58 * np.sin(original[:, 1] * 29.0 - original[:, 2] * 37.0)
        + 0.31 * np.sin(original[:, 0] * 67.0 + original[:, 2] * 23.0)
    ) / 1.89
    roof = np.clip((original[:, 2] - 1.08) / 0.26, 0.0, 1.0)
    door = np.clip((np.abs(original[:, 0]) - 0.62) / 0.26, 0.0, 1.0)
    amplitude = (0.0034 + 0.0041 * np.maximum(roof, door)) * active ** 1.55
    folded = original + delta + normal * (phase * amplitude)[:, None]
    precursor = np.clip(active * (0.35 + 0.65 * np.abs(phase)), 0.0, 1.0)
    return folded, precursor.astype(np.float32)


def _damage_material(obj: bpy.types.Object) -> None:
    """Mix exposed steel into existing paint without changing the zero mask."""
    # Read object-linked slots.  Police paint is assigned through an object
    # override, while ``obj.data.materials`` still points at the source blue
    # sedan materials.
    for slot_index, material_slot in enumerate(obj.material_slots):
        material = material_slot.material
        if material is None or not material.use_nodes:
            continue
        lower = material.name.lower()
        if not any(token in lower for token in ("paint", "body", "metal")):
            continue
        copied = material.copy()
        copied.name = f"{obj.name}.foundry.{slot_index}.{material.name}"
        material_slot.link = "OBJECT"
        material_slot.material = copied
        nodes = copied.node_tree.nodes
        links = copied.node_tree.links
        shader = nodes.get("Principled BSDF")
        if shader is None:
            continue
        base = shader.inputs.get("Base Color")
        if base is None:
            continue
        old_link = base.links[0] if base.is_linked else None
        old_socket = old_link.from_socket if old_link is not None else None
        old_colour = tuple(base.default_value)
        attr = nodes.new("ShaderNodeAttribute")
        attr.attribute_name = ATTRIBUTE
        mix = nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MIX"
        mix.inputs[1].default_value = old_colour
        mix.inputs[2].default_value = (0.19, 0.175, 0.145, 1.0)
        if old_link is not None:
            links.remove(old_link)
            links.new(old_socket, mix.inputs[1])
        links.new(attr.outputs["Fac"], mix.inputs[0])
        links.new(mix.outputs["Color"], base)


@dataclass
class MeshBinding:
    obj: bpy.types.Object
    source_part: str
    original_local: np.ndarray
    original: np.ndarray
    normal: np.ndarray
    nodes: np.ndarray
    weights: np.ndarray
    to_object: np.ndarray
    attribute: object | None
    metal: bool

    def apply(self, displacement: np.ndarray, node_damage: np.ndarray) -> None:
        # Police livery and body paint are assigned by finishset after
        # CoachworkShell is constructed.  Copy and extend those final materials
        # here, on the first rendered sample, so the black/white doors and
        # bonnet cannot fall back to the source model's blue paint.
        if self.metal and not self.obj.get("foundry_damage_material"):
            _damage_material(self.obj)
            self.obj["foundry_damage_material"] = True
        delta = np.einsum("vki,vk->vi", displacement[self.nodes], self.weights, optimize=True)
        damage = np.einsum("vk,vk->v", node_damage[self.nodes], self.weights, optimize=True)
        if np.any(delta):
            vehicle, abrasion = wrinkle(self.original, self.normal, delta, damage, self.metal)
            local = transform(vehicle, self.to_object)
        else:
            # Avoid a vehicle->object round trip on intact frames.  Besides
            # being cheaper, this keeps the imported mesh bit-for-bit stable.
            local = self.original_local
            abrasion = np.zeros(len(local), dtype=np.float32)
        self.obj.data.vertices.foreach_set("co", np.ascontiguousarray(local, dtype=np.float32).ravel())
        if self.attribute is not None:
            # Road contact is evaluated from the current object matrix.  It
            # therefore follows a rolling car and cannot float in screen space.
            world = transform(local, matrix(self.obj.matrix_world))
            road = np.clip((0.125 - world[:, 2]) / 0.095, 0.0, 1.0)
            streak = np.clip(np.sin(self.original[:, 1] * 74.0 + self.original[:, 0] * 19.0), 0.0, 1.0)
            exposed = abrasion * road * (0.28 + 0.72 * streak)
            self.attribute.data.foreach_set("value", exposed.astype(np.float32))
        self.obj.data.update()


class CoachworkShell:
    def __init__(self, cars: dict, state: np.ndarray, names: Iterable[str], path: str | Path):
        data = np.load(path, allow_pickle=False)
        schema = str(data["schema"])
        if schema not in {"forge-material-shell-v1", "foundry-material-shell-v1"}:
            raise ValueError(f"Foundry material cache schema mismatch: {schema}")
        self.start, self.stop = int(data["absolute_start"]), int(data["absolute_stop"])
        self.rest = data["rest"].astype(np.float32)
        self.displacement = data["displacement"]
        self.damage = data["node_damage"] if "node_damage" in data.files else np.zeros(
            self.displacement.shape[:-1], dtype=np.float16
        )
        self.vehicle_names = list(map(str, data["vehicle_names"]))
        self.bindings: list[list[MeshBinding]] = [[] for _ in self.vehicle_names]
        fleet_names = list(map(str, names))
        # MechanicsDriver is installed after this object is constructed.  Keep
        # the owning motion/name and discover each reduced BIW lazily on apply.
        self._biw: dict[int, object | None] = {}
        self._biw_owner: dict[int, tuple[str, object]] = {}
        self._cars: dict[int, object] = {}
        self._livery_ready: set[int] = set()
        bpy.context.view_layer.update()
        for state_index, car in cars.items():
            name = fleet_names[state_index]
            if name not in self.vehicle_names:
                continue
            slot = self.vehicle_names.index(name)
            self._cars[slot] = car
            inverse = matrix(car.motion.matrix_world.inverted())
            prefix = f"fleet.police.{car.index:02d}."
            for obj in tuple(bpy.data.objects):
                source = str(obj.get("source_part", "")).split(".")[0]
                if obj.type != "MESH" or not obj.name.startswith(prefix):
                    continue
                if obj.name.endswith(".released-panel") or not source.startswith(DEFORM_PARTS):
                    continue
                obj.data = obj.data.copy()
                flat = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
                obj.data.vertices.foreach_get("co", flat)
                object_to_car = inverse @ matrix(obj.matrix_world)
                original = transform(flat.reshape(-1, 3), object_to_car).astype(np.float32)
                local_normals = np.asarray([tuple(v.normal) for v in obj.data.vertices], dtype=np.float32)
                normal = local_normals @ np.linalg.inv(object_to_car[:3, :3])
                normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1.0e-6)
                nodes, weights = bind(original, self.rest)
                metal = source.startswith(METAL_PARTS)
                attribute = None
                if metal:
                    attribute = obj.data.attributes.get(ATTRIBUTE) or obj.data.attributes.new(
                        ATTRIBUTE, "FLOAT", "POINT"
                    )
                self.bindings[slot].append(MeshBinding(
                    obj, source, flat.reshape(-1, 3).copy(), original,
                    normal.astype(np.float32), nodes, weights,
                    np.linalg.inv(object_to_car), attribute, metal,
                ))
            self._biw_owner[slot] = (name, car.motion)

    def _fit_livery(self, slot: int) -> None:
        """Move the white livery onto the real door meshes.

        The legacy package used a thin rectangular box over each door.  That
        box cannot follow local panel buckling and becomes a grey floating
        card after rollover.  Reuse its exact approved material on the actual
        Tevy door paint slots, then suppress only the redundant box.
        """
        if slot in self._livery_ready:
            return
        car = self._cars[slot]
        prefix = f"fleet.police.{car.index:02d}."
        overlays = [obj for obj in bpy.data.objects if obj.name.startswith(prefix + "white-door-")]
        if overlays and overlays[0].data and overlays[0].data.materials:
            white = overlays[0].data.materials[0].copy()
            white.name = f"{prefix}paint-white-door"
            white["foundry_livery"] = "white"
            for binding in self.bindings[slot]:
                if not (binding.source_part.startswith("door_")
                        and binding.source_part.endswith("_body")):
                    continue
                for material_slot in binding.obj.material_slots:
                    material = material_slot.material
                    if material is not None and "paint" in material.name.lower():
                        material_slot.link = "OBJECT"
                        material_slot.material = white
        for obj in overlays:
            obj.hide_render = True
            obj.hide_viewport = True
        self._livery_ready.add(slot)

    def apply(self, absolute_index: int) -> None:
        local = int(np.clip(absolute_index - self.start, 0, self.stop - self.start))
        maxima = np.zeros(len(self.bindings), dtype=np.float32)
        for slot, meshes in enumerate(self.bindings):
            if slot in self._cars:
                self._fit_livery(slot)
            value = self.displacement[local, slot].astype(np.float32)
            maxima[slot] = float(np.max(np.abs(value)))
            node_damage = self.damage[local, slot].astype(np.float32)
            for mesh in meshes:
                mesh.apply(value, node_damage)
        # The reduced BIW curve is useful through released doors, but after a
        # deep roof collapse its older cage can protrude through the new skin.
        # Suppress only that helper at the proven collapse threshold.
        for slot, (name, motion) in self._biw_owner.items():
            obj = self._biw.get(slot)
            if obj is None or obj.name not in bpy.data.objects:
                obj = next((item for item in bpy.data.objects
                            if item.name == f"{name} reduced BIW" and item.parent == motion), None)
                self._biw[slot] = obj
            if obj is not None:
                obj.hide_render = bool(maxima[slot] > 0.16)
                obj.hide_viewport = bool(maxima[slot] > 0.16)
        # Text objects cannot be bent vertex-by-vertex.  Keep the original
        # markings on the intact car, then remove them with the damaged decal
        # once a door has materially folded instead of leaving rigid letters
        # floating above the crushed panel.
        for slot, car in self._cars.items():
            prefix = f"fleet.police.{car.index:02d}."
            damaged = bool(maxima[slot] > 0.035)
            for obj in bpy.data.objects:
                if obj.name.startswith((prefix + "police-", prefix + "unit-")):
                    obj.hide_render = damaged
                    obj.hide_viewport = damaged


class CompositeDriver:
    """Run the original glass/panel release before the real-mesh coachwork."""
    def __init__(self, base, material: CoachworkShell):
        self.base, self.material = base, material

    def apply(self, index: int) -> None:
        if self.base is not None:
            self.base.apply(index)
        self.material.apply(index)


def wrap(base, cars, state, names, cache_path):
    return CompositeDriver(base, CoachworkShell(cars, state, names, cache_path))


__all__ = ["CoachworkShell", "CompositeDriver", "bind", "wrinkle", "wrap"]
