"""Procedural rubber skin for the optical51 tyre object.

``add_tread(ob, wheels)`` builds one seamless grayscale tread mask, assigns
loop UVs derived from each solved wheel centre, and installs a bump-only
Cycles material on the supplied tyre object.  It never edits vertices.
"""

from __future__ import annotations

import math

import numpy as np

MASK_WIDTH = 2048
MASK_HEIGHT = 1024
UV_NAME = "RubberTread"
MATERIAL_NAME = "RubberTread"
IMAGE_NAME = "RubberTreadMask"
SEED = 510


def _band(distance, half_width, softness):
    """A flat-topped groove profile with a short soft edge."""
    return np.clip((half_width + softness - distance) / softness, 0.0, 1.0)


def _slits(phase, width, softness):
    """Periodic knife-cut profile one unit cell wide."""
    fract = np.mod(phase, 1.0)
    return _band(np.minimum(fract, 1.0 - fract), width, softness)


def tread_mask():
    """Return a seamless (height, width) grayscale height field in [0, 1].

    Axes are circumferential U and lateral V in the loaded tyre frame.  White
    is the raised block; dark cuts are grooves read by bump, roughness and
    albedo ramps.  All periodic terms use an integer number of U cycles.
    """
    u = (np.arange(MASK_WIDTH, dtype=np.float32) + 0.5) / MASK_WIDTH
    v = (np.arange(MASK_HEIGHT, dtype=np.float32) + 0.5) / MASK_HEIGHT
    u, v = np.meshgrid(u, v)
    d = v - 0.5
    s = np.abs(d)

    # Four broad circumferential channels.  The remaining ribs become blocks.
    grooves = np.zeros_like(s)
    for offset in (-0.272, -0.118, 0.118, 0.272):
        grooves = np.maximum(grooves, _band(np.abs(d - offset), 0.0105, 0.0035))

    # Alternating V sipes across the crown; the mirrored shoulder family adds
    # short crossing cuts only outboard of the centre rib.
    n = 76
    slant = 9.0
    sipes = _slits(u * n + s * slant, 0.046, 0.009)
    sipes *= np.clip((0.370 - s) / 0.010, 0.0, 1.0)
    shoulder = _slits(u * n - s * slant + 0.37, 0.034, 0.009)
    shoulder *= np.clip((s - 0.190) / 0.018, 0.0, 1.0)
    shoulder *= np.clip((0.370 - s) / 0.010, 0.0, 1.0)

    depth = np.maximum.reduce([grooves * 0.90, sipes * 0.72, shoulder * 0.52])
    height = 1.0 - depth

    # Fine moulded circles on the shoulder edge and the two sidewalls.  A tiny
    # circumferential ripple avoids a perfectly machined repeat.
    rings = np.zeros_like(s)
    for radius, half_width, strength in (
            (0.374, 0.0040, 0.46), (0.389, 0.0030, 0.42),
            (0.405, 0.0025, 0.38), (0.426, 0.0022, 0.32),
            (0.450, 0.0022, 0.28), (0.477, 0.0020, 0.24),
            (0.498, 0.0018, 0.20)):
        rings = np.maximum(rings, _band(np.abs(s - radius), half_width, 0.0018)
                           * strength)
    rings *= 0.84 + 0.16 * np.sin(2.0 * math.pi * 18.0 * u + 33.0 * s)
    height -= rings

    # Fine frosted rubber grains, smoothed to the same physical scale in U
    # and V (the atlas is about 4.8 times finer across the sidewall).  Wrapped
    # filtering keeps the U seam seamless.
    rng = np.random.default_rng(SEED)
    grain = rng.standard_normal((MASK_HEIGHT, MASK_WIDTH)).astype(np.float32)
    try:
        import cv2
        grain = cv2.GaussianBlur(grain, (0, 0), 0.8, sigmaY=3.8,
                                 borderType=cv2.BORDER_WRAP)
    except Exception:
        pass
    grain /= max(float(grain.std()), 1e-6)
    height += grain * 0.032
    return np.clip(height, 0.02, 1.0).astype(np.float32)


def _wheel_frames(wheels):
    """Loaded centre X/Y/Z and measured lateral width for every wheel."""
    frames = []
    for wheel in wheels:
        centre = wheel["center"]
        z = wheel.get("loaded_center_height_m")
        if z is None:
            z = float(wheel["measured_radius"]) - float(wheel["sink"])
        width = wheel.get("measured_width", wheel.get("width_section", 0.216))
        frames.append((float(centre[0]), float(centre[1]), float(z),
                       float(width)))
    if not frames:
        raise ValueError("wheels must contain the casing wheel log")
    return np.asarray(frames, dtype=np.float64)


def _set_uvs(ob, frames):
    """Attach wheel-local circumferential/lateral UVs to all mesh corners."""
    frames = np.asarray(frames, dtype=np.float64)
    mesh = ob.data
    count = len(mesh.vertices)
    co = np.empty(count * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", co)
    co = co.reshape(count, 3).astype(np.float64)

    # Include Y in the assignment: the two wheels on an axle share almost the
    # same X/Z centre, so an XZ-only nearest test would mix left and right.
    delta = co[:, None, :] - frames[None, :, :3]
    nearest = np.argmin(np.einsum("ijk,ijk->ij", delta, delta), axis=1)
    f = frames[nearest]
    theta = np.arctan2(co[:, 2] - f[:, 2], co[:, 0] - f[:, 0])
    lateral = np.clip((co[:, 1] - f[:, 1]) / f[:, 3] + 0.5, 0.0, 1.0)

    loops = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", loops)
    loop_total = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("loop_total", loop_total)
    loop_start = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("loop_start", loop_start)
    if not np.all(loop_total == 3):
        raise ValueError("tyre mesh must be triangulated")

    # Unwrap each triangle around its first corner.  This keeps values next
    # to the atan2 branch cut continuous inside the triangle; the texture's
    # integer U period makes the tiny 0..1 overshoot harmless.
    corners = loop_start[:, None] + np.arange(3, dtype=np.int32)[None, :]
    tri = theta[loops[corners]]
    ref = tri[:, :1]
    offset = np.mod(tri - ref + math.pi, 2.0 * math.pi) - math.pi
    u = np.empty(len(mesh.loops), dtype=np.float32)
    u[corners] = ((ref + offset) / (2.0 * math.pi) + 0.5).astype(np.float32)

    layer = mesh.uv_layers.get(UV_NAME)
    if layer is None:
        layer = mesh.uv_layers.new(name=UV_NAME)
    uvs = np.column_stack((u, lateral[loops])).astype(np.float32)
    layer.data.foreach_set("uv", uvs.ravel())
    mesh.uv_layers.active_index = [item.name for item in mesh.uv_layers].index(UV_NAME)
    return UV_NAME


def _mask_image():
    """Create (or refresh) the packed Blender image holding ``tread_mask``."""
    import bpy

    old = bpy.data.images.get(IMAGE_NAME)
    if old is not None:
        bpy.data.images.remove(old)
    height = tread_mask()
    rgba = np.empty((MASK_HEIGHT, MASK_WIDTH, 4), dtype=np.float32)
    rgba[..., :3] = height[..., None]
    rgba[..., 3] = 1.0
    image = bpy.data.images.new(IMAGE_NAME, width=MASK_WIDTH, height=MASK_HEIGHT,
                                alpha=False, float_buffer=False)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(np.ascontiguousarray(rgba).ravel())
    image.update()
    try:
        image.pack()
    except Exception:
        pass  # Generated pixels also render in-process without packing.
    return image


def _material(image):
    """Build the one-mask bump, roughness and albedo material."""
    import bpy

    material = bpy.data.materials.get(MATERIAL_NAME)
    if material is None:
        material = bpy.data.materials.new(MATERIAL_NAME)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (620, 40)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (300, 40)
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Specular IOR Level"].default_value = 0.36
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    uv = nodes.new("ShaderNodeUVMap")
    uv.uv_map = UV_NAME
    uv.location = (-820, 80)
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.extension = "REPEAT"
    texture.interpolation = "Linear"
    texture.label = "Rubber groove height map"
    texture.location = (-620, 80)
    links.new(uv.outputs["UV"], texture.inputs["Vector"])

    albedo = nodes.new("ShaderNodeValToRGB")
    albedo.label = "Groove albedo"
    albedo.location = (-180, 260)
    ramp = albedo.color_ramp
    ramp.interpolation = "EASE"
    ramp.elements[0].position = 0.16
    ramp.elements[0].color = (0.0045, 0.0045, 0.0050, 1.0)
    ramp.elements[1].position = 0.96
    ramp.elements[1].color = (0.0260, 0.0265, 0.0285, 1.0)
    ramp.elements.new(0.50).color = (0.0120, 0.0120, 0.0130, 1.0)
    links.new(texture.outputs["Color"], albedo.inputs["Fac"])
    links.new(albedo.outputs["Color"], bsdf.inputs["Base Color"])

    roughness = nodes.new("ShaderNodeMapRange")
    roughness.label = "Groove roughness / frosted falloff"
    roughness.location = (-180, 0)
    roughness.inputs["From Min"].default_value = 0.14
    roughness.inputs["From Max"].default_value = 0.98
    roughness.inputs["To Min"].default_value = 0.84
    roughness.inputs["To Max"].default_value = 0.56
    roughness.clamp = True
    links.new(texture.outputs["Color"], roughness.inputs["Value"])
    links.new(roughness.outputs["Result"], bsdf.inputs["Roughness"])

    # Bump only: geometry stays exactly where casing.py solved it.
    bump = nodes.new("ShaderNodeBump")
    bump.label = "Rubber moulding bump (no displacement)"
    bump.location = (-180, -260)
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.0017
    links.new(texture.outputs["Color"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return material


def add_tread(ob, wheels):
    """Install seamless, 3D-attached tread on ``ob`` for the casing wheel log.

    Parameters
    ----------
    ob : bpy.types.Object
        The single combined tyre mesh returned as ``scene.build(...)[0]['tire']``.
    wheels : sequence of mapping
        The four records from ``casing.wheel_regions`` / ``wheel_log``.

    Returns the assigned Blender material.  No other object, mesh or material
    is changed; the tyre vertices are read but never written.
    """
    frames = _wheel_frames(wheels)
    _set_uvs(ob, frames)
    material = _material(_mask_image())
    mesh = ob.data
    mesh.materials.clear()
    mesh.materials.append(material)
    mesh.polygons.foreach_set(
        "material_index", np.zeros(len(mesh.polygons), dtype=np.int32))
    mesh.update()
    return material
