"""Blender 4.5 adapter for the offline Switchyard structure cache.

Typical stage integration::

    from structure.blender import StructureSystem
    structure = StructureSystem(cars, state, data["names"], cache_path)
    ...
    structure.apply(state_index)

``apply`` is deliberately stateless.  It is safe for 24/120 Hz output, frame
retries and disjoint render batches.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector


DEFORM_PARTS = (
    "body", "bonnet", "boot", "door_", "glass_", "window_trim", "headlamp",
    "taillamp", "grille", "mirror_", "handle_", "repeater_", "washer_", "wipers",
    "roof_fin", "pillar_",
)
PROCEDURAL_PARTS = ("white-door", "lightbar", "pushbar")
PANE_OBJECT = {
    "windshield": "glass_windshield",
    "rear": "glass_rear",
    "side_lf": "door_FL_glass_side_L",
    "side_lr": "door_RL_glass_side_L",
    "side_rf": "door_FR_glass_side_R",
    "side_rr": "door_RR_glass_side_R",
    "head_l": "headlamp_lens_L",
    "head_r": "headlamp_lens_R",
    "tail_l": "taillamp_lens_L",
    "tail_r": "taillamp_lens_R",
}


def _matrix(matrix) -> np.ndarray:
    return np.asarray([[float(value) for value in row] for row in matrix], dtype=np.float64)


def _transform(points: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def _nearest_binding(points: np.ndarray, cage: np.ndarray, count: int = 8) -> tuple[np.ndarray, np.ndarray]:
    indices = np.empty((len(points), count), dtype=np.uint16)
    weights = np.empty((len(points), count), dtype=np.float32)
    for start in range(0, len(points), 8192):
        stop = min(start + 8192, len(points))
        delta = points[start:stop, None, :] - cage[None, :, :]
        distance2 = np.einsum("vni,vni->vn", delta, delta)
        nearest = np.argpartition(distance2, count - 1, axis=1)[:, :count]
        selected = np.take_along_axis(distance2, nearest, axis=1)
        # Compact-support inverse distance follows a local panel between rails
        # without allowing a far roof node to pull the sill.
        scale = np.maximum(np.min(selected, axis=1, keepdims=True), 0.0025)
        weight = np.exp(-selected / (scale * 3.4)) / np.maximum(selected, 0.0012)
        weight /= weight.sum(axis=1, keepdims=True)
        indices[start:stop] = nearest
        weights[start:stop] = weight
    return indices, weights


@dataclass
class _MeshBinding:
    obj: bpy.types.Object
    original_vehicle: np.ndarray
    node_indices: np.ndarray
    weights: np.ndarray
    vehicle_to_object: np.ndarray

    def apply(self, node_displacement: np.ndarray) -> None:
        delta = np.einsum(
            "vki,vk->vi", node_displacement[self.node_indices], self.weights, optimize=True
        )
        local = _transform(self.original_vehicle + delta, self.vehicle_to_object)
        self.obj.data.vertices.foreach_set("co", np.ascontiguousarray(local, dtype=np.float32).ravel())
        self.obj.data.update()


@dataclass
class _FragmentBatch:
    source: bpy.types.Object
    obj: bpy.types.Object
    fracture_frame: int
    initial_centres: np.ndarray
    relative: np.ndarray
    velocity: np.ndarray
    axis: np.ndarray
    spin: np.ndarray
    hz: int
    visible: bool = False
    last_frame: int | None = None

    def apply(self, frame: int) -> None:
        broken = frame >= self.fracture_frame
        if broken != self.visible:
            self.source.hide_render = broken
            self.source.hide_viewport = broken
            self.obj.hide_render = not broken
            self.obj.hide_viewport = not broken
            self.visible = broken
        if not broken:
            self.last_frame = frame
            return
        if self.last_frame == frame:
            return
        t = (frame - self.fracture_frame) / self.hz
        gravity = 9.81
        centre = self.initial_centres + self.velocity * t
        centre[:, 2] -= 0.5 * gravity * t * t
        ground = 0.012
        vz = self.velocity[:, 2]
        z0 = np.maximum(self.initial_centres[:, 2] - ground, 0.0)
        hit = (vz + np.sqrt(np.maximum(vz * vz + 2.0 * gravity * z0, 0.0))) / gravity
        landed = t > hit
        if np.any(landed):
            tau = t - hit[landed]
            impact_v = np.abs(vz[landed] - gravity * hit[landed])
            bounce_z = ground + 0.19 * impact_v * tau - 0.5 * gravity * tau * tau
            settled = bounce_z <= ground
            centre[landed, 2] = np.maximum(bounce_z, ground)
            damping = np.exp(-1.65 * tau)
            centre[landed, :2] = (
                self.initial_centres[landed, :2]
                + self.velocity[landed, :2] * hit[landed, None]
                + self.velocity[landed, :2]
                * ((1.0 - damping) / 1.65)[:, None]
            )
            if np.any(settled):
                selected = np.flatnonzero(landed)[settled]
                centre[selected, 2] = ground
        angle = self.spin * np.minimum(t, 3.6)
        c, s = np.cos(angle)[:, None, None], np.sin(angle)[:, None, None]
        axis = self.axis[:, None, :]
        cross = np.cross(axis, self.relative)
        dot = np.sum(axis * self.relative, axis=2, keepdims=True)
        rotated = self.relative * c + cross * s + axis * dot * (1.0 - c)
        vertices = centre[:, None, :] + rotated
        self.obj.data.vertices.foreach_set("co", np.ascontiguousarray(vertices, dtype=np.float32).ravel())
        self.obj.data.update()
        self.last_frame = frame


@dataclass
class _LoosePanel:
    source: bpy.types.Object
    obj: bpy.types.Object
    fracture_frame: int
    initial_matrix: Matrix
    velocity: Vector
    axis: Vector
    angular_speed: float
    hz: int

    def apply(self, frame: int) -> None:
        broken=frame>=self.fracture_frame
        self.source.hide_render=broken;self.source.hide_viewport=broken
        self.obj.hide_render=not broken;self.obj.hide_viewport=not broken
        if not broken:return
        t=(frame-self.fracture_frame)/self.hz
        translation=self.velocity*t+Vector((0,0,-4.905*t*t))
        start_z=self.initial_matrix.translation.z
        if start_z+translation.z<.035:
            translation.z=.035-start_z
            translation.x*=np.exp(-.85*t);translation.y*=np.exp(-.85*t)
        spin=Quaternion(self.axis,self.angular_speed*min(t,3.0)).to_matrix().to_4x4()
        self.obj.matrix_world=Matrix.Translation(translation)@self.initial_matrix@spin


class StructureSystem:
    """Bind fleet police meshes and sample structural/glass state by index."""

    def __init__(
        self,
        cars: dict[int, object],
        state: np.ndarray,
        names: Iterable[str],
        cache_path: str | Path,
        collection: bpy.types.Collection | None = None,
    ) -> None:
        names = [str(value) for value in names]
        self.state = np.asarray(state)
        cache = np.load(cache_path, allow_pickle=False)
        if str(cache["schema"]) != "switchyard-structure-v2":
            raise ValueError(f"结构缓存 schema 不兼容: {cache['schema']}")
        if list(map(str, cache["names"])) != names:
            raise ValueError("结构缓存与 state.npz 的 names 顺序不一致")
        if len(self.state) != int(cache["source_frames"]):
            raise ValueError("结构缓存与 state.npz 的帧数不一致")
        self.hz = int(cache["source_hz"])
        self.cage = np.asarray(cache["cage_rest"], dtype=np.float32)
        # One deliberate 29 MiB resident array avoids re-inflating the NPZ on
        # every rendered sample.  All other cache arrays are tiny.
        self.displacement = np.asarray(cache["node_displacement"])
        self.vehicle_names = list(map(str, cache["vehicle_names"]))
        self.fracture_frame = np.asarray(cache["fracture_frame"], dtype=np.int32)
        self.fracture_impulse = np.asarray(cache["fracture_impulse"], dtype=np.float32)
        self.fracture_point = np.asarray(cache["fracture_point_local"], dtype=np.float32)
        self.pane_names = list(map(str, cache["pane_names"]))
        cache.close()
        self.bindings: list[list[_MeshBinding]] = [[] for _ in self.vehicle_names]
        # The imported meshes are already the zero-displacement state.  This
        # lets thousands of undamaged frames pass without touching mesh data
        # or forcing Cycles to rebuild a BVH.
        self.last_displacement = np.zeros(
            (len(self.vehicle_names), len(self.cage), 3), dtype=np.float32
        )
        self.fragments: list[_FragmentBatch] = []
        self.loose_panels: list[_LoosePanel] = []
        self.collection = collection or bpy.context.collection
        for state_index, car in cars.items():
            if getattr(car, "kind", None) != "police":
                continue
            name = names[state_index]
            if name not in self.vehicle_names:
                continue
            slot = self.vehicle_names.index(name)
            if float(np.max(np.abs(self.displacement[:, slot]))) > 1.0e-5:
                self.bindings[slot] = self._bind_car(car)
            self._make_fragments(car, state_index, slot)
            self._make_loose_panel(car,state_index,slot)

    def _car_meshes(self, car: object) -> list[bpy.types.Object]:
        prefix = f"fleet.police.{car.index:02d}."
        result = []
        for obj in bpy.data.objects:
            if obj.type != "MESH" or not obj.name.startswith(prefix):
                continue
            source = str(obj.get("source_part", "")).split(".")[0]
            if source.startswith(DEFORM_PARTS) or any(token in obj.name for token in PROCEDURAL_PARTS):
                result.append(obj)
        return result

    def _bind_car(self, car: object) -> list[_MeshBinding]:
        bpy.context.view_layer.update()
        bindings: list[_MeshBinding] = []
        motion_world_inverse = _matrix(car.motion.matrix_world.inverted())
        for obj in self._car_meshes(car):
            obj.data = obj.data.copy()
            coordinates = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
            obj.data.vertices.foreach_get("co", coordinates)
            object_to_vehicle = motion_world_inverse @ _matrix(obj.matrix_world)
            original_vehicle = _transform(coordinates.reshape(-1, 3), object_to_vehicle).astype(np.float32)
            node_indices, weights = _nearest_binding(original_vehicle, self.cage)
            bindings.append(
                _MeshBinding(
                    obj=obj,
                    original_vehicle=original_vehicle,
                    node_indices=node_indices,
                    weights=weights,
                    vehicle_to_object=np.linalg.inv(object_to_vehicle),
                )
            )
        return bindings

    def _pane_object(self, car: object, pane_name: str) -> bpy.types.Object | None:
        source_name = PANE_OBJECT[pane_name]
        prefix = f"fleet.police.{car.index:02d}."
        return next(
            (
                obj
                for obj in bpy.data.objects
                if obj.type == "MESH"
                and obj.name.startswith(prefix)
                and str(obj.get("source_part", "")).split(".")[0] == source_name
            ),
            None,
        )

    def _make_fragments(self, car: object, state_index: int, slot: int) -> None:
        for pane_index, pane_name in enumerate(self.pane_names):
            frame = int(self.fracture_frame[slot, pane_index])
            if frame < 0:
                continue
            source = self._pane_object(car, pane_name)
            if source is None:
                continue
            batch = self._fragment_batch(source, car, state_index, slot, pane_index, frame)
            if batch is not None:
                self.fragments.append(batch)

    def _make_loose_panel(self,car:object,state_index:int,slot:int)->None:
        pane=int(np.argmax(self.fracture_impulse[slot]))
        impulse=float(self.fracture_impulse[slot,pane])
        frame=int(self.fracture_frame[slot,pane])
        if frame<0 or impulse<14000:return
        source_part={
            'side_lf':'door_FL_body','side_lr':'door_RL_body',
            'side_rf':'door_FR_body','side_rr':'door_RR_body',
            'windshield':'bonnet_body','rear':'boot_body',
        }.get(self.pane_names[pane])
        if not source_part:return
        prefix=f"fleet.police.{car.index:02d}."
        source=next((o for o in bpy.data.objects if o.type=='MESH' and o.name.startswith(prefix)
            and str(o.get('source_part','')).split('.')[0]==source_part),None)
        if source is None:return
        root_to_object=_matrix(car.root.matrix_world.inverted())@_matrix(source.matrix_world)
        row=self.state[frame,state_index]
        rotation=Euler((float(row[4]),float(row[5]),float(row[3])),'YXZ').to_matrix().to_4x4()
        initial=(Matrix.Translation(Vector(row[:3]))@rotation@
            Matrix.Translation(Vector((0,0,float(car.ride_height))))@Matrix(root_to_object.tolist()))
        frame0=max(0,frame-1);frame1=min(len(self.state)-1,frame+1)
        dt=(frame1-frame0)/self.hz
        rigid=Vector((self.state[frame1,state_index,:3]-self.state[frame0,state_index,:3])/max(dt,1e-6))
        local=Vector(self.fracture_point[slot,pane]);local.z*=.18
        if local.length<.1:local=Vector((1,0,.1))
        outward=rotation.to_3x3() @ local.normalized()
        velocity=rigid+outward*min(8.5,2.0+impulse/6500.0)+Vector((0,0,1.5))
        axis=(outward.cross(Vector((0,0,1)))+Vector((.2,.1,.3))).normalized()
        obj=source.copy();obj.data=source.data.copy();obj.parent=None
        obj.name=source.name+'.released-panel';self.collection.objects.link(obj)
        obj.hide_render=True;obj.hide_viewport=True
        self.loose_panels.append(_LoosePanel(source,obj,frame,initial,velocity,axis,
            min(13.0,4.0+impulse/4500.0),self.hz))

    def _fragment_batch(
        self,
        source: bpy.types.Object,
        car: object,
        state_index: int,
        slot: int,
        pane_index: int,
        frame: int,
    ) -> _FragmentBatch | None:
        source.data.calc_loop_triangles()
        triangles = list(source.data.loop_triangles)
        if not triangles:
            return None
        if len(triangles) > 480:
            take = np.linspace(0, len(triangles) - 1, 480).astype(int)
            triangles = [triangles[index] for index in take]
        local = np.asarray(
            [[source.data.vertices[index].co[:] for index in tri.vertices] for tri in triangles],
            dtype=np.float64,
        )
        object_to_vehicle = _matrix(car.motion.matrix_world.inverted()) @ _matrix(source.matrix_world)
        local_vehicle = _transform(local.reshape(-1, 3), object_to_vehicle).reshape(-1, 3, 3)
        # Fragments must start on the already-crushed glazing, not the imported
        # undeformed pane.  Reuse the exact cage binding at the fracture frame
        # so the first broken sample cannot pop away from the door aperture.
        flat_vehicle = local_vehicle.reshape(-1, 3)
        fragment_nodes, fragment_weights = _nearest_binding(flat_vehicle, self.cage)
        fracture_deformation = self.displacement[frame, slot].astype(np.float32)
        flat_vehicle = flat_vehicle + np.einsum(
            "vki,vk->vi",
            fracture_deformation[fragment_nodes],
            fragment_weights,
            optimize=True,
        )
        local_vehicle = flat_vehicle.reshape(-1, 3, 3)
        row = self.state[frame, state_index]
        rotation = self._state_rotation(row)
        motion_origin = row[:3] + rotation @ np.asarray((0.0, 0.0, float(car.ride_height)))
        world = motion_origin + local_vehicle @ rotation.T
        centres = world.mean(axis=1)
        relative = world - centres[:, None, :]
        contact_local = self.fracture_point[slot, pane_index].astype(np.float64)
        radial_local = local_vehicle.mean(axis=1) - contact_local
        radial_local /= np.maximum(np.linalg.norm(radial_local, axis=1, keepdims=True), 0.08)
        outward_local = contact_local.copy()
        outward_local[2] *= 0.22
        outward_local /= max(float(np.linalg.norm(outward_local)), 0.1)
        radial_world = radial_local @ rotation.T
        outward_world = outward_local @ rotation.T
        frame0, frame1 = max(frame - 1, 0), min(frame + 1, len(self.state) - 1)
        sample_dt = (frame1 - frame0) / self.hz
        car_velocity = (self.state[frame1, state_index, :3] - self.state[frame0, state_index, :3]) / sample_dt
        rotation0 = self._state_rotation(self.state[frame0, state_index])
        rotation1 = self._state_rotation(self.state[frame1, state_index])
        omega_matrix = ((rotation1 - rotation0) / sample_dt) @ rotation.T
        angular_velocity = np.asarray(
            (omega_matrix[2, 1], omega_matrix[0, 2], omega_matrix[1, 0]), dtype=np.float64
        )
        rigid_velocity = car_velocity[None, :] + np.cross(
            angular_velocity[None, :], centres - motion_origin
        )
        phase = np.sin(np.einsum("ij,j->i", local_vehicle.mean(axis=1), np.asarray((17.13, 31.71, 11.47))))
        variation = 0.5 + 0.5 * phase
        impulse = float(self.fracture_impulse[slot, pane_index])
        speed = np.clip(1.2 + impulse / 4200.0, 1.6, 8.0)
        velocity = (
            rigid_velocity
            + outward_world[None, :] * speed * (0.46 + 0.52 * variation[:, None])
            + radial_world * speed * (0.20 + 0.22 * (1.0 - variation[:, None]))
        )
        velocity[:, 2] += 0.35 + 1.2 * variation
        axis = np.column_stack(
            (
                np.sin(phase * 9.1 + 0.3),
                np.cos(phase * 7.3 - 0.8),
                np.sin(phase * 11.7 + 1.2),
            )
        )
        axis /= np.maximum(np.linalg.norm(axis, axis=1, keepdims=True), 1.0e-6)
        spin = 5.0 + 19.0 * variation
        vertices = world.reshape(-1, 3)
        faces = np.arange(len(vertices), dtype=np.int32).reshape(-1, 3)
        mesh = bpy.data.meshes.new(f"{source.name}.tempered-shards")
        mesh.from_pydata(vertices.tolist(), [], faces.tolist())
        mesh.update()
        obj = bpy.data.objects.new(f"{source.name}.tempered-shards", mesh)
        self.collection.objects.link(obj)
        if source.data.materials:
            mesh.materials.append(source.data.materials[0])
        obj.hide_render = True
        obj.hide_viewport = True
        return _FragmentBatch(source, obj, frame, centres, relative, velocity, axis, spin, self.hz)

    @staticmethod
    def _state_rotation(row: np.ndarray) -> np.ndarray:
        yaw, pitch, roll = map(float, row[3:6])
        cy, sy, cp, sp, cr, sr = (
            np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
        )
        return np.asarray(
            (
                (cy*cr-sy*sp*sr, -sy*cp, cy*sr+sy*sp*cr),
                (sy*cr+cy*sp*sr, cy*cp, sy*sr-cy*sp*cr),
                (-cp*sr, sp, cp*cr),
            ),
            dtype=np.float64,
        )

    def apply(self, state_index: int) -> None:
        index = int(np.clip(state_index, 0, len(self.displacement) - 1))
        for slot, bindings in enumerate(self.bindings):
            if not bindings:
                continue
            node_displacement = self.displacement[index, slot].astype(np.float32)
            if np.max(np.abs(node_displacement - self.last_displacement[slot])) < 1.0e-5:
                continue
            for binding in bindings:
                binding.apply(node_displacement)
            self.last_displacement[slot] = node_displacement
        for fragment in self.fragments:
            fragment.apply(index)
        for panel in self.loose_panels:
            panel.apply(index)


__all__ = ["StructureSystem"]
