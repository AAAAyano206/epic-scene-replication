"""Install the camera-matched Gaussian sequence as a Cycles background plane."""

from __future__ import annotations

from pathlib import Path


def install_background_plane(
    scene,
    camera,
    frame_directory: Path | str,
    *,
    first_frame: int,
    frame_count: int,
    distance_m: float = 700.0,
):
    """Create one view-matched emissive plane visible to glossy/transmission rays."""

    import bpy

    directory = Path(frame_directory)
    first_image = directory / f"{first_frame:04d}.png"
    if not first_image.is_file():
        raise FileNotFoundError(first_image)
    image = bpy.data.images.load(str(first_image), check_existing=False)
    image.name = "Switchyard 3DGS sequence"
    image.source = "SEQUENCE"
    image.colorspace_settings.name = "sRGB"

    mesh = bpy.data.meshes.new("Switchyard 3DGS background mesh")
    mesh.from_pydata(
        [(-1.0, -1.0, -distance_m), (1.0, -1.0, -distance_m), (1.0, 1.0, -distance_m), (-1.0, 1.0, -distance_m)],
        [],
        [(0, 1, 2, 3)],
    )
    uv = mesh.uv_layers.new(name="UVMap")
    for loop, coordinate in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.uv = coordinate
    plane = bpy.data.objects.new("Switchyard 3DGS camera background", mesh)
    scene.collection.objects.link(plane)
    plane.parent = camera
    plane.matrix_parent_inverse.identity()
    plane.location = (0.0, 0.0, 0.0)
    plane.rotation_euler = (0.0, 0.0, 0.0)
    plane["distance_m"] = float(distance_m)

    material = bpy.data.materials.new("Switchyard 3DGS camera material")
    material.use_nodes = True
    material.surface_render_method = "DITHERED"
    nodes = material.node_tree.nodes
    nodes.clear()
    links = material.node_tree.links
    output = nodes.new("ShaderNodeOutputMaterial")
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.interpolation = "Linear"
    texture.extension = "CLIP"
    texture.image_user.frame_start = int(first_frame)
    texture.image_user.frame_duration = int(frame_count)
    texture.image_user.frame_offset = int(first_frame)-1
    texture.image_user.use_auto_refresh = True
    emission = nodes.new("ShaderNodeEmission")
    transparent = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(texture.outputs["Color"], emission.inputs["Color"])
    links.new(texture.outputs["Alpha"], mix.inputs[0])
    links.new(transparent.outputs[0], mix.inputs[1])
    links.new(emission.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], output.inputs[0])
    mesh.materials.append(material)
    plane.visible_shadow = False
    plane.visible_diffuse = False
    plane.visible_volume_scatter = False
    plane["image_node"] = texture.name
    update_background_plane(plane, camera, scene)
    return plane


def update_background_plane(plane, camera, scene) -> None:
    """Match the plane to the current animated focal length and render aspect."""

    distance_m = float(plane["distance_m"])
    width = float(scene.render.resolution_x) * float(scene.render.pixel_aspect_x)
    height = float(scene.render.resolution_y) * float(scene.render.pixel_aspect_y)
    half_width = distance_m * float(camera.data.sensor_width) / (2.0 * float(camera.data.lens))
    half_height = half_width * height / width
    plane.scale = (half_width, half_height, 1.0)
