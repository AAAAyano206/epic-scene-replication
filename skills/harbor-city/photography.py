"""Named cameras, lighting and Cycles device selection for repeated shot passes."""

import os
from math import radians

import bpy
from mathutils import Vector
from street import DATA


def prepare(width=960, samples=8, device="GPU"):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    if device == "GPU":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        devkind = os.environ.get("HC_DEVICE", "METAL")
        prefs.compute_device_type = devkind
        prefs.refresh_devices()
        if not any(d.type == devkind for d in prefs.devices):
            raise RuntimeError(devkind + " not detected")
        for d in prefs.devices:
            d.use = d.type == devkind
    s.cycles.device = device
    s.cycles.samples = samples
    s.cycles.max_bounces = 5
    s.cycles.glossy_bounces = 3
    s.cycles.diffuse_bounces = 2
    s.cycles.transmission_bounces = 4
    s.cycles.transparent_max_bounces = 5
    s.cycles.sample_clamp_indirect = 4
    s.cycles.use_denoising = True
    s.cycles.use_adaptive_sampling = False
    s.render.resolution_x = width
    s.render.resolution_y = round(width * 9 / 16 / 2) * 2
    s.render.resolution_percentage = 100
    s.render.film_transparent = False
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.image_settings.compression = 14
    s.render.use_persistent_data = True
    s.render.fps = 24
    s.frame_start = 1
    s.frame_end = 144
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    return s


def light_rig():
    s = bpy.context.scene
    world = bpy.data.worlds.new("Lothian • Light")
    s.world = world
    world.use_nodes = True
    nt = world.node_tree
    tex = nt.nodes.new("ShaderNodeTexEnvironment")
    tex.name = "Sky globe"
    tex.location = (-550, 90)
    coords = nt.nodes.new("ShaderNodeTexCoord")
    coords.location = (-1050, 90)
    spin = nt.nodes.new("ShaderNodeMapping")
    spin.location = (-815, 90)
    spin.name = "Sky rotation"
    nt.links.new(coords.outputs["Generated"], spin.inputs[0])
    nt.links.new(spin.outputs[0], tex.inputs[0])
    nt.links.new(tex.outputs["Color"], nt.nodes.get("Background").inputs[0])
    for name in [
        "kloofendal_48d_partly_cloudy_puresky_2k.hdr",
        "kloppenheim_06_puresky_2k.hdr",
    ]:
        im = bpy.data.images.load(str(DATA / name), check_existing=True)
        im.use_fake_user = True
    sun = bpy.data.lights.new("Low sun", "SUN")
    sun.energy = 1
    sun.angle = radians(4)
    sun.color = (1, 0.79, 0.59)
    obj = bpy.data.objects.new("Low sun", sun)
    bpy.context.collection.objects.link(obj)
    obj.rotation_euler = (radians(34), radians(-22), radians(22))
    weather("wet")


def weather(mode):
    s = bpy.context.scene
    day = mode == "day"
    night = mode == "night"
    nt = s.world.node_tree
    nt.nodes["Sky globe"].image = next(
        m
        for m in bpy.data.images
        if m.name.startswith("kloofendal" if day else "kloppenheim")
    )
    nt.nodes["Sky rotation"].inputs["Rotation"].default_value[2] = radians(
        78 if day else 134
    )
    nt.nodes["Background"].inputs["Strength"].default_value = (
        0.032 if night else (0.42 if day else 0.67)
    )
    s.view_settings.exposure = 0.68 if night else (0.36 if day else 0.75)
    bpy.data.lights["Low sun"].energy = 0.0 if night else (1.4 if day else 0.82)
    for l in bpy.data.lights:
        if l.name.startswith("Wharf lantern"):
            l.energy = 1250 if night else (0 if day else 45)
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        rain = m.node_tree.nodes.get("Rain control")
        if rain:
            rain.inputs[0].default_value = 0 if day else 1
        bs = m.node_tree.nodes.get("Principled BSDF")
        if bs and m.name.startswith("Quay / Lantern"):
            bs.inputs["Emission Strength"].default_value = (
                24 if night else (0 if day else 2.8)
            )
    s["weather"] = mode


def camera(name, loc, target, mm, focus=0, fstop=4):
    obj = bpy.data.objects.get("CAM • " + name)
    if not obj:
        cam = bpy.data.cameras.new(name)
        obj = bpy.data.objects.new("CAM • " + name, cam)
        bpy.context.collection.objects.link(obj)
    cam = obj.data
    cam.lens = mm
    cam.clip_start = 0.035
    cam.clip_end = 1800
    obj.location = loc
    obj.rotation_euler = (
        (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    )
    cam.dof.use_dof = bool(focus)
    if focus:
        cam.dof.focus_distance = focus
        cam.dof.aperture_fstop = fstop
        cam.dof.aperture_blades = 8
    bpy.context.scene.camera = obj
    return obj
