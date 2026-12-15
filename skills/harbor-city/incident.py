"""Build a separate 144-frame rollover incident for the harbor-city study.

The incident is deliberately separate from the main traffic event.  Motion data
comes from :func:`traffic.crash`; this module adds renderable geometry, visible
nose deformation, mesh-aware ground clearance, debris, dust and sparks.
"""

from __future__ import annotations

import math

import bpy
import traffic
import vehicles
from mathutils import Euler, Vector

FPS = 24
FRAMES = 144
COLLECTION_NAME = "harbor-incident"


def _material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    metallic: float = 0.0,
    roughness: float = 0.5,
    emission: float = 0.0,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Alpha"].default_value = color[3]
    if emission:
        socket = shader.inputs.get("Emission Color") or shader.inputs.get("Emission")
        if socket is not None:
            socket.default_value = color
        shader.inputs["Emission Strength"].default_value = emission
    if color[3] < 1.0:
        material.surface_render_method = "DITHERED"
    return material


def _volume_material(
    name: str, color: tuple[float, float, float, float]
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    coordinates = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.noise_dimensions = "3D"
    noise.inputs["Scale"].default_value = 3.6
    noise.inputs["Detail"].default_value = 4.2
    noise.inputs["Roughness"].default_value = 0.72
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.42
    ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp.color_ramp.elements[1].position = 0.70
    # Keep the volume readable in Eevee without filling the entire proxy
    # sphere. The broad zero-density end cuts holes through each puff; this
    # higher peak only affects the remaining wisps.
    ramp.color_ramp.elements[1].color = (0.65, 0.65, 0.65, 1.0)
    density = nodes.new("ShaderNodeMath")
    density.operation = "MULTIPLY"
    density.inputs[1].default_value = 2.0
    volume = nodes.new("ShaderNodeVolumePrincipled")
    volume.inputs["Color"].default_value = color
    volume.inputs["Anisotropy"].default_value = 0.18
    links.new(coordinates.outputs["Generated"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], density.inputs[0])
    links.new(density.outputs[0], volume.inputs["Density"])
    links.new(volume.outputs["Volume"], output.inputs["Volume"])
    return material


def _link_to_collection(
    obj: bpy.types.Object, collection: bpy.types.Collection
) -> None:
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)


def _box(
    name: str,
    dimensions: tuple[float, float, float],
    location: tuple[float, float, float],
    material: bpy.types.Material,
    collection: bpy.types.Collection,
    *,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.04,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        modifier = obj.modifiers.new("impact-softened-edge", "BEVEL")
        modifier.width = bevel
        modifier.segments = 3
    obj.data.materials.append(material)
    _link_to_collection(obj, collection)
    return obj


def _local_bounds(root: bpy.types.Object) -> list[Vector]:
    bpy.context.view_layer.update()
    inverse = root.matrix_world.inverted()
    points = [
        inverse @ obj.matrix_world @ Vector(corner)
        for obj in root.children_recursive
        if obj.type == "MESH"
        for corner in obj.bound_box
    ]
    if not points:
        raise RuntimeError("incident vehicle contains no mesh geometry")
    return points


def _add_crumple_shape(root: bpy.types.Object) -> bpy.types.ShapeKey:
    body = next(
        (
            obj
            for obj in root.children_recursive
            if obj.type == "MESH" and obj.name.endswith(".body")
        ),
        None,
    )
    if body is None:
        raise RuntimeError("detailed sedan has no body mesh to deform")
    basis = body.shape_key_add(name="undamaged")
    impact = body.shape_key_add(name="front-corner-impact")
    max_y = max(vertex.co.y for vertex in body.data.vertices)
    start_y = max_y - 1.25
    for source, target in zip(basis.data, impact.data):
        weight = max(0.0, min(1.0, (source.co.y - start_y) / 1.25))
        if weight:
            side = 0.35 + 0.65 * max(0.0, source.co.x / 0.95)
            amount = weight * side
            target.co.y -= 0.72 * amount
            target.co.x -= 0.18 * amount
            target.co.z += (
                0.10 * amount * math.sin(source.co.x * 8.0 + source.co.z * 4.0)
            )
    impact.value = 0.0
    return impact


def _front_parts(
    root: bpy.types.Object,
) -> list[tuple[bpy.types.Object, Vector, Vector, Euler, float]]:
    """Capture fascia and front-wheel transforms for matching crumple motion."""
    result: list[tuple[bpy.types.Object, Vector, Vector, Euler, float]] = []
    for obj in root.children:
        y = float(obj.location.y)
        if y <= 0.88 or obj.type not in {"MESH", "EMPTY"}:
            continue
        weight = max(0.0, min(1.0, (y - 0.88) / 1.46))
        if bool(obj.get("vehicle_wheel")):
            weight = max(weight, 0.28)
        result.append(
            (
                obj,
                obj.location.copy(),
                obj.scale.copy(),
                obj.rotation_euler.copy(),
                weight,
            )
        )
    return result


def _key_linear(obj: bpy.types.ID) -> None:
    animation = getattr(obj, "animation_data", None)
    if animation and animation.action:
        for curve in animation.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"


def _make_barrier(collection: bpy.types.Collection) -> bpy.types.Object:
    concrete = _material("incident.concrete", (0.28, 0.29, 0.28, 1.0), roughness=0.91)
    barrier = _box(
        "incident-barrier",
        (1.45, 0.78, 0.86),
        (0.72, 2.30, 0.43),
        concrete,
        collection,
        rotation=(0.0, 0.0, -0.10),
        bevel=0.12,
    )
    barrier["incident_role"] = "static-impact-object"
    # A small chipped corner gives the contact point a readable silhouette.
    chip = _box(
        "incident-barrier-chip",
        (0.34, 0.18, 0.24),
        (1.33, 1.91, 0.70),
        concrete,
        collection,
        rotation=(0.18, -0.12, 0.26),
        bevel=0.035,
    )
    chip["incident_role"] = "barrier-chip"
    return barrier


def _make_debris(collection: bpy.types.Collection) -> list[bpy.types.Object]:
    metal = _material(
        "incident.debris-metal", (0.08, 0.10, 0.12, 1.0), metallic=0.82, roughness=0.28
    )
    glass = _material(
        "incident.debris-glass", (0.16, 0.25, 0.30, 0.52), metallic=0.18, roughness=0.12
    )
    pieces: list[bpy.types.Object] = []
    for index in range(18):
        scale = 0.07 + 0.025 * (index % 5)
        piece = _box(
            f"incident-debris-{index:02d}",
            (scale * 1.7, scale * 0.58, scale * (0.28 + 0.15 * (index % 3))),
            (0.0, 0.0, -2.0),
            glass if index % 4 == 0 else metal,
            collection,
            rotation=(index * 0.19, index * 0.31, index * 0.13),
            bevel=0.006,
        )
        pieces.append(piece)
    return pieces


def _make_effects(
    collection: bpy.types.Collection,
) -> tuple[list[bpy.types.Object], list[bpy.types.Object]]:
    dust_material = _volume_material("incident.dust", (0.72, 0.74, 0.76, 1.0))
    spark_material = _material(
        "incident.spark", (1.0, 0.16, 0.008, 1.0), roughness=0.18, emission=22.0
    )
    dust: list[bpy.types.Object] = []
    sparks: list[bpy.types.Object] = []
    for index in range(10):
        bpy.ops.mesh.primitive_ico_sphere_add(
            subdivisions=2, radius=1.0, location=(0.0, 0.0, -2.0)
        )
        puff = bpy.context.object
        puff.name = f"incident-dust-{index:02d}"
        puff.data.materials.append(dust_material)
        _link_to_collection(puff, collection)
        dust.append(puff)
    for index in range(16):
        bpy.ops.mesh.primitive_ico_sphere_add(
            subdivisions=1, radius=0.028, location=(0.0, 0.0, -2.0)
        )
        spark = bpy.context.object
        spark.name = f"incident-spark-{index:02d}"
        spark.data.materials.append(spark_material)
        _link_to_collection(spark, collection)
        sparks.append(spark)
    return dust, sparks


def build() -> dict[str, object]:
    """Create and animate the incident, returning objects and measured limits."""
    if COLLECTION_NAME in bpy.data.collections:
        raise RuntimeError(f"collection {COLLECTION_NAME!r} already exists")
    collection = bpy.data.collections.new(COLLECTION_NAME)
    bpy.context.scene.collection.children.link(collection)

    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = FRAMES
    scene.render.fps = FPS

    root = vehicles.make("sedan", "175369", "incident-car", detailed=True)
    _link_to_collection(root, collection)
    for child in root.children_recursive:
        _link_to_collection(child, collection)
    root.rotation_mode = "XYZ"
    bounds = _local_bounds(root)
    shape = _add_crumple_shape(root)
    front_parts = _front_parts(root)
    wheels = [obj for obj in root.children_recursive if bool(obj.get("vehicle_wheel"))]
    if len(wheels) != 4:
        raise RuntimeError(
            f"detailed sedan must expose four wheel pivots, got {len(wheels)}"
        )
    wheel_rotations = {obj.name: obj.rotation_euler.copy() for obj in wheels}
    crumpling_wheel_names = {item[0].name for item in front_parts}
    barrier = _make_barrier(collection)
    debris = _make_debris(collection)
    dust, sparks = _make_effects(collection)

    minimum_clearance = math.inf
    maximum_lift = 0.0
    for frame in range(1, FRAMES + 1):
        t = (frame - 1) / FPS
        state = traffic.crash(t)
        vehicle = state["vehicle"]
        orientation = Euler(
            (float(vehicle["pitch"]), float(vehicle["roll"]), float(vehicle["yaw"])),
            "XYZ",
        )
        matrix = orientation.to_matrix()
        rotated_minimum = min((matrix @ point).z for point in bounds)
        clearance_lift = max(0.0, -rotated_minimum)
        root.location = (
            float(vehicle["x"]),
            float(vehicle["y"]),
            float(vehicle["z"]) + clearance_lift,
        )
        root.rotation_euler = orientation
        root.keyframe_insert("location", frame=frame)
        root.keyframe_insert("rotation_euler", frame=frame)
        shape.value = min(1.0, float(vehicle["deformation"]) / 0.32)
        shape.keyframe_insert("value", frame=frame)
        crumple = shape.value
        for (
            obj,
            original_location,
            original_scale,
            original_rotation,
            weight,
        ) in front_parts:
            amount = crumple * weight
            obj.location = original_location.copy()
            obj.location.y -= 0.72 * amount
            obj.location.x -= 0.13 * amount
            obj.location.z += 0.07 * amount * math.sin(original_location.x * 6.0 + 0.4)
            obj.scale = original_scale.copy()
            if not bool(obj.get("vehicle_wheel")):
                obj.scale.y *= 1.0 - 0.42 * amount
            obj.rotation_euler = original_rotation.copy()
            obj.rotation_euler.x += 0.09 * amount
            obj.rotation_euler.z += (
                0.12 if original_location.x >= 0 else -0.08
            ) * amount
            obj.keyframe_insert("location", frame=frame)
            obj.keyframe_insert("scale", frame=frame)
            obj.keyframe_insert("rotation_euler", frame=frame)
        # The procedural sedan points along local +Y and each wheel axle is
        # local X. A forward-moving contact patch therefore needs negative X
        # rotation. Deriving angle from path distance keeps the spin continuous
        # through the impact while the chassis independently yaws and rolls.
        wheel_angle = -(float(vehicle["y"]) + 22.0) / 0.355
        for wheel in wheels:
            if wheel.name not in crumpling_wheel_names:
                wheel.rotation_euler = wheel_rotations[wheel.name].copy()
            wheel.rotation_euler.x += wheel_angle
            wheel.keyframe_insert("rotation_euler", frame=frame)
        minimum_clearance = min(minimum_clearance, rotated_minimum + root.location.z)
        maximum_lift = max(maximum_lift, clearance_lift)

        for piece, datum in zip(debris, state["debris"]):
            active = bool(datum["active"])
            piece.hide_render = not active
            piece.hide_viewport = not active
            piece.location = (float(datum["x"]), float(datum["y"]), float(datum["z"]))
            piece.rotation_euler = (
                float(datum["yaw"]) * 0.63,
                float(datum["yaw"]) * 0.81,
                float(datum["yaw"]),
            )
            piece.keyframe_insert("hide_render", frame=frame)
            piece.keyframe_insert("hide_viewport", frame=frame)
            piece.keyframe_insert("location", frame=frame)
            piece.keyframe_insert("rotation_euler", frame=frame)

        impact_tau = t - float(state["impact_time"])
        for index, puff in enumerate(dust):
            age = impact_tau - 0.055 * index
            active = 0.0 <= age <= 1.75
            angle = math.tau * index / len(dust)
            radial = 0.32 + 0.24 * (index % 3)
            puff.hide_render = not active
            puff.hide_viewport = not active
            puff.location = (
                1.15 + math.cos(angle) * radial + math.cos(angle) * 0.34 * age,
                1.95 + math.sin(angle) * radial + (0.72 + 0.13 * (index % 4)) * age,
                0.10 + (0.38 + 0.06 * (index % 3)) * age,
            )
            size = 0.10 + (0.52 + 0.045 * (index % 3)) * max(age, 0.0)
            puff.scale = (size * 1.35, size * 1.70, size)
            puff.rotation_euler = (
                0.31 * index,
                0.18 * index,
                angle + 0.24 * max(age, 0.0),
            )
            puff.keyframe_insert("hide_render", frame=frame)
            puff.keyframe_insert("hide_viewport", frame=frame)
            puff.keyframe_insert("location", frame=frame)
            puff.keyframe_insert("scale", frame=frame)
            puff.keyframe_insert("rotation_euler", frame=frame)

        for index, spark in enumerate(sparks):
            age = impact_tau - 0.012 * (index % 4)
            active = 0.0 <= age <= 0.55
            angle = -1.0 + 2.0 * index / max(1, len(sparks) - 1)
            speed = 2.8 + 0.24 * (index % 5)
            spark.hide_render = not active
            spark.hide_viewport = not active
            spark.location = (
                1.15 + math.sin(angle) * speed * max(age, 0.0),
                1.92 + math.cos(angle) * speed * max(age, 0.0),
                max(
                    0.03,
                    0.62
                    + (2.0 + 0.12 * index) * max(age, 0.0)
                    - 4.905 * max(age, 0.0) ** 2,
                ),
            )
            spark.keyframe_insert("hide_render", frame=frame)
            spark.keyframe_insert("hide_viewport", frame=frame)
            spark.keyframe_insert("location", frame=frame)

    for animated in [
        root,
        shape,
        *wheels,
        *(item[0] for item in front_parts),
        *debris,
        *dust,
        *sparks,
    ]:
        _key_linear(animated)
    scene.frame_set(1)
    return {
        "collection": collection,
        "vehicle": root,
        "barrier": barrier,
        "debris": debris,
        "dust": dust,
        "sparks": sparks,
        "minimum_mesh_clearance_m": float(minimum_clearance),
        "maximum_roll_clearance_lift_m": float(maximum_lift),
        "animated_front_parts": len(front_parts),
        "animated_wheels": len(wheels),
        "impact_world": traffic.crash(traffic.crash(0.0)["impact_time"])["contact"],
        "suggested_camera": {
            "location": (10.5, -8.5, 3.2),
            "target": (1.2, 8.0, 0.9),
            "lens_mm": 34.0,
            "usable_frames": (22, 96),
        },
    }


__all__ = ["build"]
