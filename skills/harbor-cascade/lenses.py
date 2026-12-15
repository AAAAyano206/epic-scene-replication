"""Continuous camera geometry for a single-clock collision. Positions in metres."""

import math
import numpy as np
import bpy
from mathutils import Vector, Quaternion
from reel import TIMES, COUNT, shots


def illumination(s):
    n = s.world.node_tree.nodes
    n["Sky rotation"].inputs["Rotation"].default_value[2] = math.radians(118)
    n["Background"].inputs["Strength"].default_value = 0.247
    sun = bpy.data.lights["Low sun"]
    sun.energy = 2.75
    sun.color = (1, 0.647, 0.372)
    sun.angle = math.radians(3.0)
    bpy.data.objects["Low sun"].rotation_euler = tuple(map(math.radians, (61, -9, 1.5)))
    for light in bpy.data.lights:
        if "Wharf lantern" in light.name:
            light.energy = 425
            light.color = (1, 0.49, 0.205)
        if "reflected skylight" in light.name:
            light.energy = 78 if "black" in light.name else 33
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        b = m.node_tree.nodes.get("Principled BSDF")
        if not b:
            continue
        if m.name.endswith("avenue / glass-warm"):
            b.inputs["Base Color"].default_value = (0.047, 0.033, 0.023, 1)
            b.inputs["Emission Color"].default_value = (0.79, 0.351, 0.119, 1)
            b.inputs["Emission Strength"].default_value = 0.12
            b.inputs["Coat Weight"].default_value = 0.8
            b.inputs["Metallic"].default_value = 0.54
        strength = b.inputs["Emission Strength"]
        if strength.is_linked or not strength.default_value:
            continue
        if any(
            t in m.name.lower()
            for t in [
                "windows",
                "lantern",
                "storefront",
                "shop-light",
                "warm-window",
                "lit-window",
                "neon",
                "signboard",
                "avenue / glow",
                "reading room",
                "shopfront",
            ]
        ):
            strength.default_value *= 2.4
    s.view_settings.exposure = 0.76
    s.render.motion_blur_shutter = 0.385


def view(take, n, t, u):
    red, b, am, s = [take.sample(k, t) for k in ("red", "black", "amber", "silver")]
    x, y = b[:2]
    if n == "avenue":
        return (
            (-8.1 + 5.7 * u, y - 26 + 4 * u, 13.5 - 7.0 * u),
            (3.76, y + 10, 2.6),
            34,
            1.6 - 1.5 * u,
            6,
        )
    if n == "lead":
        return (
            (red[0] - 3.45 + 1.15 * u, red[1] + 6.7 - u * 0.89, 0.46 + 0.19 * u),
            (red[0] + 0.3, red[1] + 0.34, 0.72),
            40,
            1.2 - u * 2.2,
            2.3,
        )
    if n == "hunt":
        return (
            (x - 3.6 - 1.45 * u, y + 7.57 - 4.2 * u, 0.52 + 0.37 * u),
            (x, y + 0.29, 0.846),
            38,
            1.6 + u * 1.95,
            2.3,
        )
    if n == "gap":
        return (
            (x + 2.37 + 1.2 * u, y - 7.5 - 1.65 * u, 1.47 + 2.15 * u),
            (3.89, y + 3.8, 0.9),
            30,
            -1.32,
            4.1,
        )
    if n == "choice":
        return (
            (-6.3 + 0.8 * u, y - 14.6, 12.75 - 3.1 * u),
            (4.18, y + 6.2, 0.7),
            30,
            0,
            5.6,
        )
    if n == "crush":
        return (
            (-4.59 + 0.78 * u, 11.8 + u * 5.74, 1.3 + 0.59 * u),
            (4.87, 12.31 + 6.82 * u, 0.88),
            30,
            -1.86,
            3.5,
        )
    if n == "closing":
        return (
            (-6.3 + 4.2 * u, -5.1 + 7.0 * u, 8.2 - 2.13 * u),
            (3.19, 10.98 + 4.78 * u, 0.4),
            28,
            1.8,
            5,
        )
    if n == "shunt":
        return (
            (-3.65, 13.32 + 3.88 * u, 0.58 + 0.625 * u),
            (3.34, y - 1.48, 0.96),
            32,
            1.35,
            3.45,
        )
    if n == "pivot":
        return (
            (-5.46 + 0.75 * u, 28.7 + u * 3.47, 1.41 + 1.37 * u),
            (3.82, y + 0.53, 1.05),
            32,
            -1.33 + u * 1.5,
            3.7,
        )
    if n == "roof":
        return (
            (-6.14 + 0.89 * u, y - 4.58 + 4.08 * u, 0.84 + 0.37 * u),
            (x + 0.55, y + 0.1, 1.36),
            33,
            -2.3 + u * 4.15 + 11.6 * math.sin(math.pi * u) ** 2,
            2.8,
        )
    if n == "bounce":
        return (
            (-3.31 + u * 2.25, y + 10.78 - u, 0.83 + 1.38 * u),
            (x + 1.03, y, 1.22),
            37,
            1.3,
            3.9,
        )
    if n == "slide":
        return (
            (-4.68 - u * 0.6, y - 7.81 + u * 3.6, 0.56 + u * 0.21),
            (x + 0.35, y, 1.28),
            33,
            1.2,
            3.8,
        )
    if n == "tailback":
        a = take.sample("a0", t)
        return (
            (-6.6 + 0.83 * u, 19.2 + 6.91 * u, 0.63 + 0.74 * u),
            (0.68, 0.52 * a[1] + 0.48 * am[1], 0.92),
            32,
            2.25 - u * 2,
            2.75,
        )
    if n == "crossfire":
        c = take.sample("b0", t)
        return (
            (-6.42 - 0.9 * u, 50.16 - u * 4.47, 1.37 - 0.68 * u),
            (0.32, 0.57 * y + 0.43 * c[1], 0.88),
            30,
            1.05,
            3.4,
        )
    if n == "second":
        a = am
        c = take.sample("a1", t)
        return (
            (7.69 + 1.2 * u, c[1] + 1.25 + u * 3.7, 1.36 + 1.17 * u),
            (0.47 * (c[0] + a[0]), 0.51 * c[1] + 0.49 * a[1], 1.14),
            32,
            0.66,
            4,
        )
    if n == "sandwich":
        return (
            (-8.6 - 0.38 * u, 40.34 + 6.48 * u, 1.28 + 1.95 * u),
            (-0.81, 43.01 + 1.36 * u, 1.08),
            31,
            -1.67 + 3 * u,
            3.6,
        )
    if n == "rush":
        return (
            (9.1 - 0.48 * u, 19.6 + u * 7.4, 10.56 + 4.4 * u),
            (-0.15, 36.14 + u * 6.5, 1.26),
            28,
            -1.75,
            5.9,
        )
    if n == "aftermath":
        return (
            (9.65 - 4.95 * u, 24.64 - u * 6.6, 11.32 + 13.54 * u),
            (0.4, 45.87 + 2.5 * u, 1.47),
            29,
            1.7 - 2 * u,
            6,
        )
    if n == "escape":
        return (
            (7.1 - u * 1.65, red[1] + 8.62 - u * 4.1, 1.08 - u * 0.54),
            (red[0], red[1] + 0.6, 0.83),
            43,
            -1.25,
            2.4,
        )
    raise KeyError(n)


def linear(ob):
    if not ob.animation_data:
        return
    for fc in ob.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"


def cameras(s, take):
    from reel import CONTROL, LOG, Take, read

    # Lock off all camera transforms, focus tracks and impact recoil to
    # the main world even when the subject has moved or been removed.
    if CONTROL:
        take = Take(LOG / "pileup.json")
    recoil = read(LOG / "pileup.json")["events"]
    s.timeline_markers.clear()
    cams = []
    for n, f, l, *_ in shots():
        name = "CAM / Cascade / " + n
        cam = bpy.data.cameras.new(name)
        ob = bpy.data.objects.new(name, cam)
        s.collection.objects.link(ob)
        ob.rotation_mode = "QUATERNION"
        cam.sensor_width = 36
        cam.dof.use_dof = True
        cam.dof.aperture_blades = 9
        cam.dof.aperture_ratio = 1.35
        cam.clip_end = 1200
        prev = None
        for i in range(f - 1, l + 1):
            u = (i - f) / (l - f)
            t = (
                TIMES[i]
                if 0 <= i < COUNT
                else TIMES[0] - 1 / 24
                if i < 0
                else TIMES[-1] + 1 / 24
            )
            eye, look, lens, roll, ap = view(take, n, t, u)
            # A small physical recoil at the contact frame, settling in four frames.
            kick = sum(
                min(1, e["impulse"] / 20000)
                * np.exp(-14 * (t - e["at"]))
                * math.sin(48 * (t - e["at"]))
                for e in recoil
                if 0 < t - e["at"] < 0.35 and e["impulse"] > 4500
            )
            eye = Vector(eye) + Vector((0.013 * kick, 0.007 * kick, 0.035 * kick))
            d = Vector(look) - eye
            rot = d.to_track_quat("-Z", "Y") @ Quaternion(
                (0, 0, 1), math.radians(roll + 0.35 * kick)
            )
            if prev and rot.dot(prev) < 0:
                rot.negate()
            prev = rot.copy()
            ob.location = eye
            ob.rotation_quaternion = rot
            cam.lens = lens
            cam.dof.aperture_fstop = ap
            cam.dof.focus_distance = d.length
            for path in ["location", "rotation_quaternion"]:
                ob.keyframe_insert(path, frame=i + 1)
            cam.keyframe_insert("dof.focus_distance", frame=i + 1)
        linear(ob)
        linear(cam)
        marker = s.timeline_markers.new(n, frame=f + 1)
        marker.camera = ob
        cams.append(ob)
    s.camera = cams[0]
    s.frame_end = COUNT
    s.frame_set(1)
    return len(cams)
