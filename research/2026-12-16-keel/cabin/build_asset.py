#!/usr/bin/env python3
"""Pose the CC0 MakeHuman male and build the V15 restrained SUV cabin.

Run this file with the project's Blender Python environment.  The emitted NPZ
uses vehicle-local metres and expanded triangles, so the film renderer needs no
Blender dependency.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "male-base.glb"
OUT = HERE / "cabin.npz"
FPS = 120
FRAMES = 2150


def normal(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    value = np.cross(b - a, c - a)
    return value / max(float(np.linalg.norm(value)), 1.0e-9)


class Mesh:
    def __init__(self) -> None:
        self.rows: list[np.ndarray] = []

    def tri(self, a, b, c, colour, tag=40.0) -> None:
        xyz = np.asarray((a, b, c), dtype=np.float64)
        n = normal(*xyz)
        self.rows.append(
            np.column_stack(
                (
                    xyz,
                    np.repeat(n[None], 3, axis=0),
                    np.repeat(np.asarray(colour, dtype=np.float64)[None], 3, axis=0),
                    np.full((3, 1), tag),
                )
            )
        )

    def quad(self, a, b, c, d, colour, tag=40.0) -> None:
        self.tri(a, b, c, colour, tag)
        self.tri(a, c, d, colour, tag)

    def add(self, value: np.ndarray) -> None:
        self.rows.append(np.asarray(value, dtype=np.float64))

    def finish(self) -> np.ndarray:
        result = np.concatenate(self.rows, axis=0).astype(np.float32)
        assert result.ndim == 2 and result.shape[1] == 10 and len(result) % 3 == 0
        assert np.isfinite(result).all()
        return result


def matrix(centre, scale=(1.0, 1.0, 1.0), rotation=(0.0, 0.0, 0.0)) -> np.ndarray:
    rx, ry, rz = rotation
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    x = np.array(((1, 0, 0), (0, cx, -sx), (0, sx, cx)), dtype=float)
    y = np.array(((cy, 0, sy), (0, 1, 0), (-sy, 0, cy)), dtype=float)
    z = np.array(((cz, -sz, 0), (sz, cz, 0), (0, 0, 1)), dtype=float)
    out = np.eye(4)
    out[:3, :3] = z @ y @ x @ np.diag(scale)
    out[:3, 3] = centre
    return out


def apply(points: np.ndarray, transform: np.ndarray) -> np.ndarray:
    return points @ transform[:3, :3].T + transform[:3, 3]


def ellipsoid(mesh: Mesh, centre, radius, colour, tag=40.0, rings=12, sectors=24, rotation=(0, 0, 0)) -> None:
    transform = matrix(centre, radius, rotation)
    vertices = []
    for j in range(rings + 1):
        latitude = -math.pi / 2 + math.pi * j / rings
        for i in range(sectors):
            longitude = 2 * math.pi * i / sectors
            vertices.append((math.cos(latitude) * math.cos(longitude), math.cos(latitude) * math.sin(longitude), math.sin(latitude)))
    vertices = apply(np.asarray(vertices), transform)
    for j in range(rings):
        for i in range(sectors):
            k = j * sectors + i
            h = j * sectors + (i + 1) % sectors
            p = (j + 1) * sectors + i
            q = (j + 1) * sectors + (i + 1) % sectors
            if j:
                mesh.tri(vertices[k], vertices[h], vertices[q], colour, tag)
            if j < rings - 1:
                mesh.tri(vertices[k], vertices[q], vertices[p], colour, tag)


def hair_cap(mesh: Mesh, centre, radius, colour, tag=41.0, rings=8, sectors=28) -> None:
    """A cropped cap with a receding, irregular front hairline."""
    cx, cy, cz = centre
    rx, ry, rz = radius
    values = []
    for j in range(rings + 1):
        row = []
        for i in range(sectors):
            longitude = 2 * math.pi * i / sectors
            # +Y is the face/front. Lift that edge to avoid a helmet-straight
            # fringe while retaining lower coverage around the crown and rear.
            base = .08 + .26 * max(0.0, math.sin(longitude))
            latitude = base + (math.pi / 2 - base) * j / rings
            waviness = 1.0 + .035 * math.sin(5 * longitude) + .022 * math.sin(11 * longitude)
            row.append((cx + rx * math.cos(latitude) * math.cos(longitude) * waviness,
                        cy + ry * math.cos(latitude) * math.sin(longitude) * waviness,
                        cz + rz * math.sin(latitude)))
        values.append(row)
    values = np.asarray(values)
    for j in range(rings):
        for i in range(sectors):
            h = (i + 1) % sectors
            mesh.quad(values[j, i], values[j, h], values[j + 1, h], values[j + 1, i], colour, tag)


def box(mesh: Mesh, centre, half, colour, tag=40.0, rotation=(0, 0, 0)) -> None:
    sx, sy, sz = half
    corners = np.asarray([(x, y, z) for x in (-sx, sx) for y in (-sy, sy) for z in (-sz, sz)])
    corners = apply(corners, matrix(centre, rotation=rotation))
    faces = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))
    for face in faces:
        mesh.quad(*(corners[k] for k in face), colour, tag)


def cylinder(mesh: Mesh, a, b, radius, colour, tag=40.0, sectors=16) -> None:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    axis = b - a
    axis /= np.linalg.norm(axis)
    seed = np.array((0.0, 0.0, 1.0)) if abs(axis[2]) < 0.8 else np.array((0.0, 1.0, 0.0))
    u = np.cross(axis, seed)
    u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    ring_a = []
    ring_b = []
    for k in range(sectors):
        offset = radius * (math.cos(2 * math.pi * k / sectors) * u + math.sin(2 * math.pi * k / sectors) * v)
        ring_a.append(a + offset)
        ring_b.append(b + offset)
    for k in range(sectors):
        h = (k + 1) % sectors
        mesh.quad(ring_a[k], ring_b[k], ring_b[h], ring_a[h], colour, tag)
        mesh.tri(a, ring_a[h], ring_a[k], colour, tag)
        mesh.tri(b, ring_b[k], ring_b[h], colour, tag)


def torus(mesh: Mesh, centre, major, minor, colour, tag=40.0, axis="y", segments=40, sides=10) -> None:
    values = np.empty((segments, sides, 3), dtype=float)
    for i in range(segments):
        a = 2 * math.pi * i / segments
        for j in range(sides):
            b = 2 * math.pi * j / sides
            if axis == "y":
                point = ((major + minor * math.cos(b)) * math.cos(a), minor * math.sin(b), (major + minor * math.cos(b)) * math.sin(a))
            else:
                point = ((major + minor * math.cos(b)) * math.cos(a), (major + minor * math.cos(b)) * math.sin(a), minor * math.sin(b))
            values[i, j] = np.asarray(centre) + point
    for i in range(segments):
        for j in range(sides):
            mesh.quad(values[i, j], values[(i + 1) % segments, j], values[(i + 1) % segments, (j + 1) % sides], values[i, (j + 1) % sides], colour, tag)


def ribbon(mesh: Mesh, points, width, colour, tag=40.0) -> None:
    points = np.asarray(points, dtype=float)
    for a, b in zip(points, points[1:]):
        direction = b - a
        side = np.cross(direction, np.array((0.0, 1.0, 0.0)))
        if np.linalg.norm(side) < 1.0e-7:
            side = np.cross(direction, np.array((1.0, 0.0, 0.0)))
        side *= width / np.linalg.norm(side)
        mesh.quad(a - side, b - side, b + side, a + side, colour, tag)


def cabin_mesh() -> np.ndarray:
    mesh = Mesh()
    # Values are display colours.  They stay above crushed-black so the host's
    # physically based lighting, rather than pre-darkening, establishes shade.
    leather = (0.18, 0.19, 0.20)
    leather_side = (0.10, 0.11, 0.12)
    stitch = (0.49, 0.46, 0.39)
    dashboard = (0.14, 0.15, 0.16)
    rubber = (0.065, 0.070, 0.075)
    aluminium = (0.42, 0.45, 0.46)
    screen = (0.035, 0.105, 0.143)
    glow = (0.11, 0.58, 0.78)

    # Two complete seats with soft bolsters, head restraints and visible seams.
    for x in (-0.47, 0.47):
        lift = .085 if x < 0 else 0.0
        ellipsoid(mesh, (x, -0.20, 0.58 + lift), (0.34, 0.39, 0.13), leather, rings=16, sectors=32, rotation=(0.09, 0, 0))
        ellipsoid(mesh, (x, -0.43, 0.99 + lift), (0.34, 0.13, 0.47), leather, rings=18, sectors=32, rotation=(-0.10, 0, 0))
        ellipsoid(mesh, (x, -0.45, 1.43 + lift), (0.245, 0.115, 0.17), leather_side, rings=14, sectors=28)
        for sx in (-0.27, 0.27):
            ellipsoid(mesh, (x + sx, -0.18, 0.62 + lift), (0.075, 0.30, 0.11), leather_side, rings=12, sectors=24)
            ellipsoid(mesh, (x + sx, -0.38, 1.00 + lift), (0.075, 0.11, 0.39), leather_side, rings=12, sectors=24, rotation=(-0.1, 0, 0))
        ribbon(mesh, ((x - .21, -0.075, .685 + lift), (x, .04, .706 + lift), (x + .21, -.075, .685 + lift)), .006, stitch)
        ribbon(mesh, ((x - .205, -.32, 1.19 + lift), (x, -.30, 1.255 + lift), (x + .205, -.32, 1.19 + lift)), .006, stitch)
        cylinder(mesh, (x - .12, -.45, 1.27 + lift), (x - .12, -.45, 1.36 + lift), .014, aluminium, 42)
        cylinder(mesh, (x + .12, -.45, 1.27 + lift), (x + .12, -.45, 1.36 + lift), .014, aluminium, 42)

    # Dashboard, knee panel, centre console and a layered instrument cluster.
    box(mesh, (0, .68, 1.105), (.84, .105, .115), dashboard)
    box(mesh, (0, .70, .91), (.82, .075, .075), rubber)
    ellipsoid(mesh, (-.47, .575, 1.185), (.24, .090, .105), dashboard, rings=12, sectors=28)
    box(mesh, (0, .605, 1.18), (.17, .055, .105), screen, 43, rotation=(-.08, 0, 0))
    box(mesh, (0, .18, .72), (.13, .39, .10), dashboard)
    box(mesh, (0, .32, .84), (.11, .24, .045), aluminium, 42, rotation=(.10, 0, 0))
    cylinder(mesh, (0, .31, .88), (0, .32, 1.01), .029, rubber, 40)
    ellipsoid(mesh, (0, .32, 1.025), (.055, .045, .04), aluminium, 42, rings=7, sectors=16)
    for x in (-.56, -.38):
        torus(mesh, (x, .565, 1.22), .064, .007, aluminium, 42, axis="y", segments=24, sides=7)
        ellipsoid(mesh, (x, .56, 1.22), (.052, .008, .052), (0.015, .022, .026), 40, rings=6, sectors=18)
    for x in (-.55, -.47, -.39):
        cylinder(mesh, (x, .553, 1.22), (x, .545, 1.22), .0065, glow, 43, sectors=9)
    for x in (-.18, .18):
        box(mesh, (x, .548, 1.23), (.12, .016, .035), rubber)
        for dx in (-.08, -.027, .027, .08):
            cylinder(mesh, (x + dx, .526, 1.21), (x + dx, .57, 1.25), .003, aluminium, 42, sectors=6)

    # Left-hand steering wheel and collapsible column.
    torus(mesh, (-.47, .49, 1.12), .185, .022, rubber, axis="y", segments=48, sides=10)
    cylinder(mesh, (-.47, .39, 1.12), (-.47, .55, 1.12), .050, dashboard, 40, sectors=20)
    for end in ((-.47, .49, 1.285), (-.615, .49, 1.04), (-.325, .49, 1.04)):
        cylinder(mesh, (-.47, .485, 1.12), end, .018, aluminium, 42, sectors=10)
    cylinder(mesh, (-.47, .52, 1.09), (-.47, .69, .99), .025, aluminium, 42, sectors=12)
    cylinder(mesh, (-.63, .51, 1.12), (-.71, .51, 1.12), .010, rubber, 40, sectors=8)
    cylinder(mesh, (-.31, .51, 1.12), (-.23, .51, 1.12), .010, rubber, 40, sectors=8)

    # Footwell, pedals, sill carpet and rear bulkhead establish depth through a broken window.
    # Carpet follows the actual foot soles; the former 0.31 m surface cut
    # through the posed feet in the inspection render.
    # The visible coachwork floor starts at z=.30.  Keep the entire carpet
    # above it so no dark rectangle can protrude below the SUV sill.
    box(mesh, (0, -.10, .383), (.84, .92, .018), (0.070, .074, .078))
    box(mesh, (0, -.99, .84), (.82, .035, .53), dashboard)
    box(mesh, (-.58, .61, .56), (.075, .025, .12), aluminium, 42, rotation=(-.23, 0, 0))
    box(mesh, (-.39, .61, .57), (.065, .025, .10), aluminium, 42, rotation=(-.23, 0, 0))
    for x in (-.80, .80):
        # A door card, not a solid door: its 1.06 m top leaves both side
        # window openings completely clear from z=1.20 m upwards.
        box(mesh, (x, -.15, .72), (.025, .74, .34), dashboard)
        ribbon(mesh, ((x * .995, -.72, .86), (x * .995, .36, .82)), .010, aluminium, 42)

    # Three-point belts.  The left belt crosses the driver, the empty passenger belt is stowed.
    ribbon(mesh, ((-.77, -.48, 1.55), (-.34, -.20, .79), (-.20, -.04, .64)), .022, (0.095, .098, .102))
    ribbon(mesh, ((-.76, -.40, .61), (-.20, -.04, .64)), .021, (0.095, .098, .102))
    box(mesh, (-.17, -.02, .65), (.025, .035, .055), (.61, .045, .027), 43)
    ribbon(mesh, ((.77, -.48, 1.55), (.77, -.52, .66)), .020, (0.095, .098, .102))

    # The crushed roof is cage-deformed by the host renderer.  A rigid
    # headliner would pierce it late in the roll, so this package deliberately
    # leaves the roof inner surface to that deformed shell.
    return mesh.finish()


def empty(name: str, location) -> bpy.types.Object:
    value = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(value)
    value.location = location
    return value


def setup_pose(armature: bpy.types.Object) -> None:
    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    for bone in armature.pose.bones:
        bone.rotation_mode = "XYZ"

    # Let a stable IK solution create a believable seated pose from the CC0 rig.
    for side, x in (("L", .18), ("R", -.18)):
        # The exported person is translated down into the vehicle after posing,
        # so the rig target sits 19 cm above the final pedal height.
        foot = empty(f"foot.{side}.target", (x, -.84, .54))
        knee = empty(f"knee.{side}.pole", (x, -.38, .94))
        leg = armature.pose.bones[f"lowerleg02.{side}"]
        ik = leg.constraints.new("IK")
        ik.target = foot
        ik.pole_target = knee
        ik.chain_count = 4
        ik.pole_angle = math.pi / 2 if side == "L" else -math.pi / 2

        hand = empty(f"hand.{side}.target", ((.18 if side == "L" else -.18), -.73, 1.37))
        elbow = empty(f"elbow.{side}.pole", ((.50 if side == "L" else -.50), -.37, 1.32))
        arm = armature.pose.bones[f"lowerarm02.{side}"]
        ik = arm.constraints.new("IK")
        ik.target = hand
        ik.pole_target = elbow
        ik.chain_count = 4
        ik.pole_angle = 0.0

    # A small lumbar curve avoids the rigid upright mannequin silhouette.
    armature.pose.bones["spine05"].rotation_euler.x = math.radians(-7.0)
    armature.pose.bones["spine04"].rotation_euler.x = math.radians(3.0)
    armature.pose.bones["spine02"].rotation_euler.x = math.radians(4.0)
    armature.pose.bones["neck01"].rotation_euler.x = math.radians(-2.0)
    # The source is an A-pose with open palms.  Curl every phalanx so the
    # fingers close around the wheel instead of reading as two flat starfish.
    for side in ("L", "R"):
        for finger in range(1, 6):
            for joint, degrees in ((1, 18), (2, 34), (3, 38)):
                armature.pose.bones[f"finger{finger}-{joint}.{side}"].rotation_euler.x = math.radians(degrees)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")


def vertex_role(obj: bpy.types.Object) -> list[str]:
    names = {group.index: group.name for group in obj.vertex_groups}
    result = []
    for vertex in obj.data.vertices:
        if not vertex.groups:
            result.append("skin")
            continue
        dominant = names[max(vertex.groups, key=lambda value: value.weight).group].lower()
        if any(word in dominant for word in ("finger", "wrist", "metacarpal", "head", "jaw", "neck", "oris", "eye", "oculi", "levator", "temporalis", "risorius", "special")):
            role = "skin"
        elif "foot" in dominant or "toe" in dominant:
            role = "shoe"
        elif any(word in dominant for word in ("upperleg", "lowerleg", "pelvis")):
            role = "trouser"
        else:
            role = "jacket"
        result.append(role)
    return result


def posed_driver() -> tuple[np.ndarray, dict[str, object]]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(SOURCE.resolve()))
    armature = next(value for value in bpy.context.scene.objects if value.type == "ARMATURE")
    body = next(value for value in bpy.context.scene.objects if value.type == "MESH" and value.name == "base_male_body")
    setup_pose(armature)
    roles = vertex_role(body)

    # Source person faces -Y. Rotate to vehicle +Y, place him in left seat, and
    # lower the pelvis to the cushion.  A uniform 0.94 scale yields a 1.68 m man.
    fit = matrix((-.47, -.19, -.170), (.94, .94, .94), (0, 0, math.pi))
    evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    data = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get())
    data.calc_loop_triangles()
    world_points = np.asarray([(evaluated.matrix_world @ vertex.co)[:] for vertex in data.vertices])
    points = apply(world_points, fit)
    world_normal = np.asarray([(evaluated.matrix_world.to_3x3() @ vertex.normal)[:] for vertex in data.vertices])
    normals = world_normal @ np.linalg.inv(fit[:3, :3])
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1.0e-9)

    palette = {
        "skin": np.asarray((.55, .37, .285)),
        "hair": np.asarray((.20, .205, .215)),
        "jacket": np.asarray((.115, .155, .185)),
        "trouser": np.asarray((.105, .112, .120)),
        "shoe": np.asarray((.055, .060, .065)),
    }
    rows = []
    counts = {key: 0 for key in palette}
    for triangle in data.loop_triangles:
        index = np.asarray(triangle.vertices)
        role = max((roles[k] for k in index), key=lambda value: sum(roles[k] == value for k in index))
        xyz = points[index].copy()
        nor = normals[index]
        centre = xyz.mean(axis=0)
        # Some ocular helper vertices in this base rig are weighted to a
        # generic facial group. Keep their eyelid surface in the skin family;
        # otherwise the jacket palette reads as bright blue goggles.
        eye_band = .018 < abs(centre[0] + .47) < .105
        if eye_band and 1.375 < centre[2] < 1.445 and centre[1] > -.115:
            role = "skin"
        if role == "skin" and abs(centre[0] + .47) < .18 and (
            (centre[2] > 1.46 and centre[1] < -.02) or
            (centre[2] > 1.39 and centre[1] < -.18)
        ):
            role = "hair"
            xyz += nor * .0035
        elif role != "skin":
            xyz += nor * ({"jacket": .0055, "trouser": .004, "shoe": .006}[role])
        colour = palette[role]
        rows.append(np.column_stack((xyz, nor, np.repeat(colour[None], 3, axis=0), np.full((3, 1), 41.0))))
        counts[role] += 1
    driver = np.concatenate(rows).astype(np.float32)
    source_faces = len(data.loop_triangles)
    evaluated.to_mesh_clear()

    # Smooth shoe shells conceal anatomical toes while preserving the two
    # distinct pedal poses. Hair is conformal to the source head above.
    extra = Mesh()
    ellipsoid(extra, (-.61, .60, .22), (.105, .165, .080), (.055, .060, .065), 41, rings=10, sectors=24, rotation=(.12, 0, 0))
    ellipsoid(extra, (-.26, .65, .39), (.105, .160, .080), (.055, .060, .065), 41, rings=10, sectors=24, rotation=(.12, 0, 0))
    driver = np.concatenate((driver, extra.finish())).astype(np.float32)
    # Raise only the lower limbs into the corrected footwell.  The smooth
    # falloff reaches zero at z=.86, so torso, hands, headroom and seat-back
    # contact stay unchanged.
    lower = driver[:, 2] < .86
    driver[lower, 2] += .27 * np.clip((.86 - driver[lower, 2]) / (.86 - .55), 0.0, 1.0)
    assert float(driver[:, 2].min()) >= .396
    return driver, {"source_faces": source_faces, "roles": counts}


def occupant_motion(driver: np.ndarray) -> tuple[np.ndarray, dict[str, object]]:
    motion_path = HERE.parent / "physics" / "motion.npz"
    with np.load(motion_path) as source:
        velocity = source["lin_vel"][:, 0].astype(np.float64)
        rotation = source["rot"][:, 0].astype(np.float64)
        angular = source["ang_vel"][:, 0].astype(np.float64)
    frames = len(velocity)
    dt = 1 / FPS
    acceleration = np.gradient(velocity, dt, axis=0)
    local = np.einsum("nij,nj->ni", rotation.transpose(0, 2, 1), acceleration)
    local_angular = np.einsum("nij,nj->ni", rotation.transpose(0, 2, 1), angular)
    target = np.clip(-local * np.asarray((.0010, .00125, .00055)), -.024, .024)
    offset = np.zeros(3)
    speed = np.zeros(3)
    translations = np.empty((frames, 3))
    omega = 13.0
    damping = 2 * .78 * omega
    for frame in range(frames):
        force = omega * omega * (target[frame] - offset) - damping * speed
        speed += force * dt
        offset += speed * dt
        translations[frame] = np.clip(offset, -.025, .025)
    angle = np.column_stack((-.018 * local[:, 1], .015 * local[:, 0], -.0020 * local_angular[:, 2]))
    angle = np.clip(angle, -math.radians(2.7), math.radians(2.7))
    for _ in range(4):
        angle[1:-1] = .25 * angle[:-2] + .5 * angle[1:-1] + .25 * angle[2:]

    transforms = np.empty((frames, 4, 4), dtype=np.float32)
    pivot = np.asarray((-.47, -.20, .78))
    for frame in range(frames):
        transform = matrix((0, 0, 0), rotation=angle[frame])
        transform[:3, 3] = pivot + translations[frame] - transform[:3, :3] @ pivot
        transforms[frame] = transform

    xyz = driver[:, :3]
    sample = np.unique(np.linspace(0, len(xyz) - 1, min(12000, len(xyz)), dtype=int))
    points = xyz[sample]
    low = np.full(3, np.inf)
    high = np.full(3, -np.inf)
    for transform in transforms:
        moved = apply(points, transform)
        low = np.minimum(low, moved.min(axis=0))
        high = np.maximum(high, moved.max(axis=0))
    # Bind 256 actual crown samples to the same deforming roof cage as the
    # coachwork.  This is a per-frame head/liner test, not a rest-roof guess.
    crown = np.unique(xyz[xyz[:, 2] > 1.40], axis=0)
    crown = crown[np.linspace(0, len(crown) - 1, min(256, len(crown)), dtype=int)]
    liner_rest = crown.copy()
    liner_rest[:, 2] = 1.76
    unit = np.clip((liner_rest - np.asarray((-.96, -2.22, .28))) / np.asarray((1.92, 4.44, 1.60)), 0, 1) * (4, 8, 4)
    lower = np.minimum(unit.astype(np.int32), (3, 7, 3))
    fraction = unit - lower
    corner = np.indices((2, 2, 2)).reshape(3, 8).T
    indices = (lower[:, None] + corner) @ np.asarray((1, 5, 45))
    weights = np.prod(np.where(corner, fraction[:, None], 1.0 - fraction[:, None]), axis=2)
    with np.load(motion_path) as source:
        cage = source["cage_displacement_local"].astype(np.float64)
    roof_z = liner_rest[None, :, 2] + np.einsum("fpij,pi->fpj", cage[:, indices], weights)[:, :, 2]
    head_z = np.einsum("fij,pj->fpi", transforms[:, :3, :3], crown)[:, :, 2] + transforms[:, None, 2, 3]
    clearance = roof_z - head_z
    clearance_index = np.unravel_index(np.argmin(clearance), clearance.shape)
    door_inward = float(np.max(cage[:, :, 0]))
    deformed_left_window_x = -.915 + door_inward
    report = {
        "maximum_translation_m": float(np.linalg.norm(translations, axis=1).max()),
        "maximum_rotation_deg": float(np.degrees(np.linalg.norm(angle, axis=1)).max()),
        "motion_bounds_m": [low.tolist(), high.tolist()],
        "deformed_roof_minimum_z_m": float(roof_z.min()),
        "roof_clearance_m": float(clearance.min()),
        "minimum_roof_clearance_sample": int(clearance_index[0]),
        "crown_samples": int(len(crown)),
        "maximum_door_inward_m": door_inward,
        "deformed_left_window_inner_x_m": deformed_left_window_x,
        "left_window_clearance_m": float(low[0] - deformed_left_window_x),
        "centreline_clearance_m": float(-high[0]),
    }
    return transforms, report


def preview(cabin: np.ndarray, driver: np.ndarray) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str((HERE / "preview.png").resolve())
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    scene.world.color = (.025, .032, .04)

    def obj(name: str, rows: np.ndarray) -> None:
        face_values = rows[::3, 6:10]
        # Builder colours are constant within each triangle. Grouping them keeps
        # the inspection render faithful without creating 100k material slots.
        key = np.column_stack((np.round(face_values[:, :3] * 255), face_values[:, 3])).astype(np.int16)
        unique, group = np.unique(key, axis=0, return_inverse=True)
        for index, value_key in enumerate(unique):
            colour = value_key[:3] / 255
            tag = value_key[3]
            take = np.flatnonzero(group == index)
            sample = rows[(take[:, None] * 3 + np.arange(3)[None]).reshape(-1)]
            vertices = sample[:, :3]
            faces = np.arange(len(vertices)).reshape(-1, 3)
            data = bpy.data.meshes.new(f"{name}.{index}")
            data.from_pydata(vertices.tolist(), [], faces.tolist())
            value = bpy.data.objects.new(f"{name}.{index}", data)
            scene.collection.objects.link(value)
            material = bpy.data.materials.new(f"{name}.{index}")
            material.diffuse_color = (*colour, 1)
            material.metallic = .72 if tag == 42 else 0
            material.roughness = .30 if tag == 42 else (.44 if tag == 41 else .56)
            value.data.materials.append(material)

    obj("cabin", cabin)
    obj("driver", driver)
    for centre, energy, size in (((-1.6, 2.7, 2.7), 850, 4.0), ((2.2, .7, 1.5), 420, 3.0)):
        light = bpy.data.lights.new("softbox", "AREA")
        light.energy = energy
        light.shape = "DISK"
        light.size = size
        value = bpy.data.objects.new("softbox", light)
        value.location = centre
        scene.collection.objects.link(value)
    camera_data = bpy.data.cameras.new("Camera")
    camera = bpy.data.objects.new("Camera", camera_data)
    scene.collection.objects.link(camera)
    camera.location = (0, 3.55, 1.58)
    direction = Vector((-.08, -.05, 1.05)) - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 62
    scene.camera = camera
    bpy.ops.render.render(write_still=True)
    # A driver-side window inspection proves the face points toward vehicle
    # +Y and the lowered door card does not mask the head/shoulders.
    scene.render.filepath = str((HERE / "preview-side.png").resolve())
    camera.location = (-2.75, .06, 1.52)
    direction = Vector((-.43, -.10, 1.10)) - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 58
    bpy.ops.render.render(write_still=True)


def main() -> None:
    assert SOURCE.exists(), SOURCE
    driver, source = posed_driver()
    fixed = cabin_mesh()
    transforms, motion = occupant_motion(driver)
    np.savez_compressed(OUT, fixed=fixed, driver=driver, driver_transforms=transforms)
    report = {
        "schema": "keel-cabin-v1",
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "source_url": "https://www.innerscene.com/tools/library/3d-parts/male-base-mesh-3d-person-rigged-a-pose-380e6d89",
        "source_license": "CC0 1.0 / public domain",
        "motion_sha256": hashlib.sha256((HERE.parent / "physics" / "motion.npz").read_bytes()).hexdigest(),
        "fixed_triangles": len(fixed) // 3,
        "driver_triangles": len(driver) // 3,
        "total_triangles": (len(fixed) + len(driver)) // 3,
        "source": source,
        "motion": motion,
        "coordinate_system": "+X right, +Y front, +Z up, metres",
        "driver_seat": "left, x < 0",
        "driver_facing": "+Y / vehicle front",
        "passenger_seat": "empty",
        "steering_wheel_centre_m": [-.47, .49, 1.12],
        "door_card_top_z_m": 1.06,
        "footwell_floor_minimum_z_m": .365,
        "restrained_driver_minimum_z_m": motion["motion_bounds_m"][0][2],
    }
    assert report["total_triangles"] < 160_000
    assert motion["roof_clearance_m"] > .045
    assert motion["motion_bounds_m"][0][2] > .11
    assert motion["motion_bounds_m"][0][2] >= .396
    assert motion["left_window_clearance_m"] > .015
    assert motion["centreline_clearance_m"] > .03
    triangles = fixed.reshape(-1, 3, 10)
    centroids = triangles[:, :, :3].mean(axis=1)
    colours = triangles[:, :, 6:9].mean(axis=1)
    door_material = np.all(np.isclose(colours, (.14, .15, .16), atol=1e-5), axis=1)
    side_window = door_material & (np.abs(centroids[:, 0]) > .78) & (centroids[:, 2] >= 1.20)
    assert not np.any(side_window)
    (HERE / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
    preview(fixed, driver)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
