"""Blender adapter for :mod:`slipway-mechanics-v1`.

The staging script calls ``install`` once before animation tracks are built and
``apply`` after the ordinary body, chassis and lead updates.  The latter order
is intentional: this adapter replaces the guide-only cable with the sampled
force-bearing cable and adds the final tyre deflection without accumulating
transforms from the previous frame.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np


@dataclass
class _WheelRest:
    wheel: Any
    scale: np.ndarray
    location: np.ndarray


@dataclass
class _TyreLattice:
    wheel: Any
    car: Any
    obj: Any
    points: list[np.ndarray]
    radius: float


@dataclass
class _BodyFrame:
    vehicle: int
    curve: Any
    edges: np.ndarray


class MechanicsDriver:
    def __init__(self, cars: dict[int, Any], rigs: Any, state: np.ndarray,
                 frames: np.ndarray, track: Any, cache_path: Path):
        del frames, track
        self.cars = cars
        self.rigs = rigs
        with np.load(cache_path, allow_pickle=False) as data:
            self.data = {key: data[key] for key in data.files}
        if str(self.data["schema"]) != "slipway-mechanics-v1":
            raise ValueError(f"unsupported mechanics cache {self.data['schema']!r}")
        self.start = int(self.data["absolute_start_frame_120hz"])
        self.stop = int(self.data["absolute_stop_frame_120hz_inclusive"])
        if state.shape[0] <= self.stop:
            raise ValueError(f"mechanics cache ends at {self.stop}, state has {len(state)} frames")
        self.vehicle_indices = list(map(int, self.data["visible_vehicle_indices"]))
        self.wheels: dict[tuple[int, int], _WheelRest] = {}
        self.tyre_lattices: dict[tuple[int, int], _TyreLattice] = {}
        for vehicle in self.vehicle_indices:
            if vehicle not in cars:
                continue
            for wheel, obj in enumerate(cars[vehicle].wheels):
                self.wheels[(vehicle, wheel)] = _WheelRest(
                    obj, np.asarray(obj.scale, dtype=float).copy(),
                    np.asarray(obj.location, dtype=float).copy()
                )
                obj["slipway_contact_patch"] = True
        # Keep the production lead at 21 points.  rigs.update and guide.solve
        # own this point count and perform wheel/sill/vault avoidance before
        # our physical sag is applied.
        for lead, _ends in rigs.ob:
            if len(lead.data.splines[0].points) != 21:
                raise ValueError(f"lead {lead.name!r} must retain 21 guide points")
        self.body_frames: list[_BodyFrame] = []
        self._install_blender_geometry()

    def _install_blender_geometry(self) -> None:
        try:
            import bpy
            from mathutils import Vector
        except ImportError:
            return
        # The lattice remains aligned to the vehicle, while the wheel rotates
        # inside it.  Deformation therefore stays at the road contact patch.
        for vehicle in self.vehicle_indices:
            car = self.cars.get(vehicle)
            if car is None:
                continue
            for slot, wheel in enumerate(car.wheels):
                meshes = []
                for obj in (wheel, *wheel.children_recursive):
                    if obj.type != "MESH":
                        continue
                    tyre_polygons = [
                        poly for poly in obj.data.polygons
                        if poly.material_index < len(obj.data.materials)
                        and obj.data.materials[poly.material_index]
                        and any(token in obj.data.materials[poly.material_index].name.lower()
                                for token in ("tire", "tyre", "rubber"))
                    ]
                    if not tyre_polygons and not any(
                        token in obj.name.lower() for token in ("tire", "tyre", "rubber")
                    ):
                        continue
                    obj.data = obj.data.copy()
                    vertices = sorted({index for poly in tyre_polygons for index in poly.vertices})
                    group = obj.vertex_groups.new(name="Slipway tyre contact")
                    if vertices:
                        group.add(vertices, 1.0, "REPLACE")
                    meshes.append((obj, group.name if vertices else ""))
                if not meshes:
                    continue
                lattice = bpy.data.lattices.new(f"Slipway tyre {vehicle}.{slot}")
                lattice.points_u = 2
                lattice.points_v = 3
                lattice.points_w = 4
                lattice.interpolation_type_u = "KEY_LINEAR"
                lattice.interpolation_type_v = "KEY_LINEAR"
                lattice.interpolation_type_w = "KEY_CARDINAL"
                lattice_obj = bpy.data.objects.new(lattice.name, lattice)
                bpy.context.scene.collection.objects.link(lattice_obj)
                lattice_obj.hide_render = True
                lattice_obj.display_type = "WIRE"
                for mesh, group in meshes:
                    modifier = mesh.modifiers.new("Slipway road-contact patch", "LATTICE")
                    modifier.object = lattice_obj
                    if group:
                        modifier.vertex_group = group
                self.tyre_lattices[(vehicle, slot)] = _TyreLattice(
                    wheel, car, lattice_obj,
                    [np.asarray(point.co_deform, dtype=float).copy() for point in lattice.points],
                    float(car.wheel_radius),
                )

        # The outer skin is already driven by StructureSystem.  Add the actual
        # reduced BIW members as a separate internal steel curve, so deformation
        # is visible through released panels without applying shell displacement twice.
        rest = self._internal_biw(self.data["structure_rest_local"].astype(float))
        edges = self.data["structure_edges"].astype(int)
        structure_names = list(map(str, self.data["structure_vehicle_names"]))
        material = bpy.data.materials.new("Slipway exposed body-in-white")
        material.diffuse_color = (0.11, 0.105, 0.095, 1.0)
        material.use_nodes = True
        shader = material.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = (0.11, 0.105, 0.095, 1.0)
        shader.inputs["Metallic"].default_value = 0.86
        shader.inputs["Roughness"].default_value = 0.41
        for slot, name in enumerate(structure_names):
            vehicle = next((index for index, value in enumerate(map(str, self.data["vehicle_names"]))
                            if value == name), None)
            if vehicle is None or vehicle not in self.cars:
                continue
            curve = bpy.data.curves.new(f"{name} reduced BIW", "CURVE")
            curve.dimensions = "3D"
            curve.bevel_depth = 0.018
            curve.bevel_resolution = 1
            curve.resolution_u = 1
            curve.materials.append(material)
            for a, b in edges:
                spline = curve.splines.new("POLY")
                spline.points.add(1)
                spline.points.foreach_set("co", np.asarray((*rest[a], 1.0, *rest[b], 1.0), dtype="f"))
            obj = bpy.data.objects.new(curve.name, curve)
            bpy.context.scene.collection.objects.link(obj)
            obj.parent = self.cars[vehicle].motion
            self.body_frames.append(_BodyFrame(vehicle, obj, edges))

    @staticmethod
    def _internal_biw(nodes: np.ndarray) -> np.ndarray:
        """Keep the reduced load paths inside the sedan metal envelope."""
        result = np.asarray(nodes, dtype=float).copy()
        result[:, 0] *= 0.62
        result[:, 1] *= 0.83
        longitudinal = np.abs(result[:, 1])
        # The front and rear rails slope away under the windscreen.
        # Never draw the old roof continuation over glass or the bonnet.
        cap = np.interp(result[:, 1], [-2.2,-1.45,-.80,-.12,.24,.595,.90,1.35,2.25],
                        [.57,.63,.94,1.20,1.16,.835,.625,.568,.455])
        result[:, 2] = np.minimum(result[:, 2], cap)
        near_axle = (np.abs(longitudinal - 1.31) < 0.55) & (result[:, 2] < 0.74)
        result[near_axle, 0] = np.clip(result[near_axle, 0], -0.49, 0.49)
        result[:, 2] = np.maximum(result[:, 2], 0.22)
        return result

    def _frame(self, index: int) -> int | None:
        if index < self.start or index > self.stop:
            return None
        return index - self.start

    def apply(self, index: int, cars: dict[int, Any], rigs: Any) -> None:
        local = self._frame(index)
        if local is None:
            for rest in self.wheels.values():
                rest.wheel.scale[:] = rest.scale
            return
        # The cache is world-space.  The original lead carrier translates in
        # XY with the vault and has no rotation, so subtracting its location
        # yields the curve object's exact local coordinates.
        carrier = np.asarray(rigs.carrier.location, dtype=float)
        cable = self.data["cable_nodes_world"][local].astype(float) - carrier[None, None, :]
        tension = self.data["cable_tension_n"][local]
        for slot, (lead, ends) in enumerate(rigs.ob):
            points = lead.data.splines[0].points
            guide_raw = np.empty(len(points) * 4, dtype=float)
            points.foreach_get("co", guide_raw)
            guide = guide_raw.reshape(-1, 4)[:, :3]
            # Resample the 25-node mechanical curve to the unchanged 21-node
            # guide, then add only its gravity sag relative to its own chord.
            source_u = np.linspace(0.0, 1.0, len(cable[slot]))
            target_u = np.linspace(0.0, 1.0, len(guide))
            physical = np.column_stack([
                np.interp(target_u, source_u, cable[slot, :, axis]) for axis in range(3)
            ])
            chord = physical[0] + target_u[:, None] * (physical[-1] - physical[0])
            span = guide + (physical - chord)
            span[1:-1, 2] = np.maximum(span[1:-1, 2], 0.04)
            span[[0, -1]] = guide[[0, -1]]
            points.foreach_set(
                "co", np.column_stack((span, np.ones(len(span)))).astype("f").ravel()
            )
            lead.data.bevel_depth = 0.039 * (1.0 - min(float(tension[slot]) / 1_250_000.0, 0.035))
            lead.data.update_tag()
            # Retain the production sleeves, but orient them to the first and
            # last actual cable spans rather than to the older guide curve.
            try:
                from mathutils import Vector
                for end, pair in zip(ends, ((0, 1), (-1, -2))):
                    direction = Vector(span[pair[1]] - span[pair[0]])
                    if pair[0] < 0:
                        direction.negate()
                    end.location = Vector(span[pair[0]])
                    end.rotation_euler = direction.to_track_quat("Z", "X").to_euler()
            except (ImportError, AttributeError, ValueError):
                # Unit tests run outside Blender and intentionally exercise the
                # cache without requiring mathutils.
                pass

        compression = self.data["tyre_compression_m"][local]
        half_patch = self.data["tyre_contact_half_length_m"][local]
        for slot, vehicle in enumerate(self.vehicle_indices):
            if vehicle not in cars:
                continue
            radius = float(cars[vehicle].wheel_radius)
            for wheel in range(4):
                rest = self.wheels.get((vehicle, wheel))
                if rest is None:
                    continue
                value = min(float(compression[slot, wheel]), radius * 0.31)
                obj = rest.wheel
                obj["slipway_compression_m"] = value
                obj["slipway_normal_load_n"] = float(self.data["tyre_normal_load_n"][local, slot, wheel])
                lattice = self.tyre_lattices.get((vehicle, wheel))
                if lattice is not None:
                    try:
                        from mathutils import Matrix, Vector
                        basis = lattice.car.root.matrix_world.to_3x3().normalized().to_4x4()
                        basis.translation = lattice.wheel.matrix_world.translation
                        lattice.obj.matrix_world = basis @ Matrix.Diagonal(
                            Vector((max(0.13, radius * 0.48), radius, radius, 1.0))
                        )
                        amount = value / max(lattice.radius, 1.0e-6)
                        for point, original in zip(lattice.obj.data.points, lattice.points):
                            point.co_deform = original
                            z = float(original[2])
                            if z < -0.32:
                                point.co_deform.z += amount
                            elif z < 0.05:
                                point.co_deform.z += amount * 0.20
                    except (ImportError, AttributeError, ValueError):
                        pass

        displacement = self.data["structure_displacement_local"][local].astype(float)
        structure_names = list(map(str, self.data["structure_vehicle_names"]))
        for frame in self.body_frames:
            name = str(self.data["vehicle_names"][frame.vehicle])
            slot = structure_names.index(name)
            nodes = self._internal_biw(
                self.data["structure_rest_local"].astype(float) + displacement[slot]
            )
            for spline, (a, b) in zip(frame.curve.data.splines, frame.edges):
                spline.points.foreach_set(
                    "co", np.asarray((*nodes[a], 1.0, *nodes[b], 1.0), dtype="f")
                )
            frame.curve.data.update_tag()


_ACTIVE: MechanicsDriver | None = None


def install(cars: dict[int, Any], rigs: Any, state: np.ndarray,
            frames: np.ndarray, track: Any) -> MechanicsDriver:
    """Load ``SLIP_CACHE`` and initialise the production scene adapter."""
    global _ACTIVE
    variable = os.environ.get("SLIP_CACHE")
    if not variable:
        raise RuntimeError("SLIP_CACHE must point to mechanics-cache.npz")
    path = Path(variable).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    _ACTIVE = MechanicsDriver(cars, rigs, state, frames, track, path)
    return _ACTIVE


def apply(index: int, cars: dict[int, Any], rigs: Any) -> None:
    """Apply the cached mechanics state after ordinary staging updates."""
    if _ACTIVE is None:
        raise RuntimeError("mechanics.install must be called before mechanics.apply")
    _ACTIVE.apply(index, cars, rigs)


__all__ = ["MechanicsDriver", "apply", "install"]
