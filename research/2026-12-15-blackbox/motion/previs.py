#!/usr/bin/env python3
"""Build and optionally render an eight-second bridge motion previs in Blender.

This deliberately uses a real multi-part Ferrari mesh so rotating wheels and
fixed brake hardware remain inspectable.  It is a motion/camera reference,
not a proposed final-pixel shot: four linked copies share one car model and
there is no production city dressing.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RUNTIME = REPO / ".runtime" / "blackbox-motion"
FRAMES = RUNTIME / "frames"
ASSET = REPO / ".runtime" / "tracking" / "car.glb"
BLEND = HERE / "bridge-previs.blend"
MOVIE = HERE / "bridge-previs.mp4"
EVIDENCE = HERE / "previs-evidence.json"
FPS = 24
START = 240.0
END = 248.0
N = round((END - START) * FPS)
COLORS = {
    "red": (0.58, 0.012, 0.018, 1),
    "blue": (0.015, 0.12, 0.46, 1),
    "yellow": (0.76, 0.38, 0.008, 1),
    "gray": (0.12, 0.14, 0.16, 1),
}


def load_rows():
    data = defaultdict(list)
    with (HERE / "state.csv").open() as stream:
        for row in csv.DictReader(stream):
            if row["vehicle"] in COLORS and START - 0.2 <= float(row["t"]) <= END + 0.2:
                data[row["vehicle"]].append({
                    key: (float(value) if key not in ("vehicle", "route") else value)
                    for key, value in row.items()
                })
    return data


def interpolate(rows, t):
    position = (t - float(rows[0]["t"])) / 0.1
    low = max(0, min(len(rows)-1, int(math.floor(position))))
    high = min(len(rows)-1, low + 1)
    mix = max(0.0, min(1.0, position - low))
    out = {}
    for key, left in rows[low].items():
        if isinstance(left, float):
            out[key] = left + (rows[high][key] - left) * mix
        else:
            out[key] = left
    return out


def centre(y):
    return 8.0 * math.sin(y / 92.0)


def heading(y):
    # Asset points along local +Y.  This is yaw from +Y toward -X.
    return -math.atan((8.0 / 92.0) * math.cos(y / 92.0))


def material(name, color, metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return mat


def road_mesh():
    vertices, faces = [], []
    width = 18.0
    ys = [(-180 + i * 4.0) for i in range(230)]
    for y in ys:
        x = centre(y)
        slope = (8.0/92.0) * math.cos(y/92.0)
        length = math.hypot(1.0, slope)
        nx, ny = 1.0/length, -slope/length
        vertices.extend([(x - nx*width/2, y - ny*width/2, 0),
                         (x + nx*width/2, y + ny*width/2, 0)])
    for i in range(len(ys)-1):
        j = i*2
        faces.append((j, j+1, j+3, j+2))
    mesh = bpy.data.meshes.new("metric-bridge-road")
    mesh.from_pydata(vertices, [], faces)
    ob = bpy.data.objects.new("bridge-road", mesh)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(material("wet-asphalt", (0.018,0.022,0.027,1), 0.0, 0.31))
    return ob


def add_bridge():
    road_mesh()
    line = material("lane-paint", (0.62,0.65,0.67,1), 0.0, 0.46)
    rail = material("guardrail", (0.17,0.20,0.23,1), 0.75, 0.24)
    for lane in (-3.7, 3.7):
        for y in range(-170, 740, 18):
            bpy.ops.mesh.primitive_cube_add(location=(centre(y)+lane, y, 0.016),
                                            scale=(0.055, 4.8, 0.012))
            bpy.context.object.data.materials.append(line)
    for side in (-9.2, 9.2):
        for y in range(-170, 740, 10):
            bpy.ops.mesh.primitive_cube_add(location=(centre(y)+side, y, 0.72),
                                            scale=(0.09, 5.1, 0.09))
            bpy.context.object.data.materials.append(rail)
    # Repeated portals create strong parallax and make speed legible.
    concrete = material("bridge-concrete", (0.16,0.17,0.18,1), 0.0, 0.7)
    for y in range(-120, 760, 90):
        for x in (-12.0, 12.0):
            bpy.ops.mesh.primitive_cube_add(location=(centre(y)+x, y, 7), scale=(0.7,0.7,7))
            bpy.context.object.data.materials.append(concrete)
        bpy.ops.mesh.primitive_cube_add(location=(centre(y), y, 13.5), scale=(12.7,0.55,0.45))
        bpy.context.object.data.materials.append(concrete)


def add_car(name, color):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(ASSET), loglevel=50)
    imported = [ob for ob in bpy.context.scene.objects if ob not in before]
    roots = [ob for ob in imported if ob.parent is None]
    rig = bpy.data.objects.new(f"vehicle-{name}", None)
    bpy.context.collection.objects.link(rig)
    for ob in roots:
        world = ob.matrix_world.copy()
        ob.parent = rig
        ob.matrix_world = world
    for ob in imported:
        if ob.type == "MESH" and ob.name.split(".")[0] == "body":
            for index, old in enumerate(ob.data.materials):
                new = old.copy() if old else material(f"{name}-paint", color)
                new.name = f"{name}-paint-{index}"
                new.diffuse_color = color
                if new.use_nodes:
                    shader = new.node_tree.nodes.get("Principled BSDF")
                    if shader:
                        shader.inputs["Base Color"].default_value = color
                        shader.inputs["Metallic"].default_value = 0.72
                        shader.inputs["Roughness"].default_value = 0.22
                ob.data.materials[index] = new
    wheels = [ob for ob in imported if ob.type == "EMPTY" and
              ob.name.split(".")[0] in ("wheel_rr","wheel_rl","wheel_fl","wheel_fr")]
    # Brakes/calipers are kept fixed by counter-rotating them relative to their wheel parent.
    brakes = [ob for ob in imported if ob.type == "MESH" and
              ob.name.split(".")[0] == "brake"]
    rig["actor"] = name
    return rig, wheels, brakes


def linear_keys(ob):
    if not ob.animation_data or not ob.animation_data.action:
        return
    for curve in ob.animation_data.action.fcurves:
        for point in curve.keyframe_points:
            point.interpolation = "LINEAR"


def build(render):
    if not ASSET.exists():
        raise FileNotFoundError(ASSET)
    rows = load_rows()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Tide Line bridge motion previs"
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = N
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.world = bpy.data.worlds.new("night-blue-hour")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.018, 0.031, 0.060, 1)
    background.inputs["Strength"].default_value = 0.24
    scene.view_settings.look = "AgX - Medium High Contrast"
    add_bridge()
    bpy.ops.object.light_add(type="SUN", location=(0,0,25))
    bpy.context.object.rotation_euler = (0.35, -0.2, -0.6)
    bpy.context.object.data.energy = 2.4
    bpy.context.object.data.color = (0.48,0.60,0.86)
    for x in (-11,11):
        for y in range(-100, 720, 45):
            bpy.ops.object.light_add(type="AREA", location=(centre(y)+x,y,8))
            lamp = bpy.context.object
            lamp.data.energy = 230
            lamp.data.shape = "DISK"
            lamp.data.size = 2.2
            lamp.data.color = (1.0,0.46,0.16)
            lamp.rotation_euler = (0,0,0)
    cars = {name: add_car(name, color) for name,color in COLORS.items()}
    starts = {name: interpolate(rows[name], START) for name in COLORS}
    first_red = starts["red"]["scene_s_m"]
    evidence = []
    for frame in range(N):
        t = START + frame / FPS
        actor_frame = {}
        for name, (rig, wheels, brakes) in cars.items():
            state = interpolate(rows[name], t)
            # Keep the physical bridge coordinate continuous even when the
            # editorial state changes gray to the separate runoff route at
            # 246 s.  Odometer is the non-resetting distance truth.
            y = (starts[name]["scene_s_m"] - first_red +
                 state["odometer_m"] - starts[name]["odometer_m"])
            x = centre(y) + state["lateral_m"]
            pitch = max(-0.055, min(0.055, -state["accel_mps2"] * 0.0045))
            heave = 0.006 * math.sin(state["odometer_m"] * 0.73 + len(name))
            rig.location = (x, y, heave)
            rig.rotation_euler = (pitch, 0.0, heading(y))
            rig.keyframe_insert("location", frame=frame+1)
            rig.keyframe_insert("rotation_euler", frame=frame+1)
            angle = -state["odometer_m"] / state["wheel_radius_m"]
            for wheel in wheels:
                wheel.rotation_euler.x = angle
                wheel.keyframe_insert("rotation_euler", frame=frame+1)
            for brake in brakes:
                # The imported caliper is a child of the wheel carrier.  Undo
                # wheel spin so it remains fixed relative to the upright.
                brake.rotation_euler.x = -angle
                brake.keyframe_insert("rotation_euler", frame=frame+1)
            actor_frame[name] = {"x":x,"y":y,"speed_kmh":state["speed_kmh"],
                                 "wheel_rad_s":state["wheel_rad_s"],
                                 "accel_mps2":state["accel_mps2"]}
        evidence.append({"frame":frame,"t":t,"actors":actor_frame})
    for rig,wheels,brakes in cars.values():
        linear_keys(rig)
        for ob in wheels + brakes:
            linear_keys(ob)
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    cam.name = "dynamic-bridge-chase-camera"
    cam.data.lens = 42
    cam.data.sensor_width = 36
    scene.camera = cam
    for frame in range(N):
        red = evidence[frame]["actors"]["red"]
        y = red["y"]
        a = heading(y)
        tangent = Vector((-math.sin(a), math.cos(a), 0))
        normal = Vector((math.cos(a), math.sin(a), 0))
        centrepoint = Vector((red["x"],y,0.75))
        orbit = 1.3 * math.sin(frame / N * math.pi)
        eye = centrepoint - tangent*(31.0-orbit) + normal*(7.0+orbit) + Vector((0,0,2.2))
        target = centrepoint + tangent*13 + Vector((0,0,0.1))
        cam.location = eye
        cam.rotation_euler = (target-eye).to_track_quat("-Z","Y").to_euler()
        cam.keyframe_insert("location", frame=frame+1)
        cam.keyframe_insert("rotation_euler", frame=frame+1)
        evidence[frame]["camera"] = {"xyz":list(eye),"target":list(target),"lens_mm":42}
        forward = (target-eye).normalized()
        right = forward.cross(Vector((0,0,1))).normalized()
        up = right.cross(forward).normalized()
        tan_x = 36.0 / (2.0 * 42.0)
        tan_y = tan_x / (960.0 / 540.0)
        for actor in evidence[frame]["actors"].values():
            relative = Vector((actor["x"], actor["y"], 0.72)) - eye
            depth = relative.dot(forward)
            ndc_x = relative.dot(right) / max(1e-6, depth * tan_x)
            ndc_y = relative.dot(up) / max(1e-6, depth * tan_y)
            actor["camera_ndc"] = [ndc_x, ndc_y, depth]
            actor["centre_in_frame"] = depth > 0 and abs(ndc_x) < 1 and abs(ndc_y) < 1
    linear_keys(cam)
    BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND), compress=True)
    record = {
        "purpose": "motion and camera evidence; not final-pixel footage",
        "source_window_s": [START, END], "fps": FPS, "frames": N,
        "resolution": [960,540], "engine": "Blender 4.5 EEVEE Next",
        "asset": str(ASSET.relative_to(REPO)),
        "asset_sha256": hashlib.sha256(ASSET.read_bytes()).hexdigest(),
        "state_sha256": hashlib.sha256((HERE/"state.csv").read_bytes()).hexdigest(),
        "frames_truth": evidence,
    }
    EVIDENCE.write_text(json.dumps(record, separators=(",", ":")) + "\n")
    if not render:
        return
    if FRAMES.exists():
        shutil.rmtree(FRAMES)
    FRAMES.mkdir(parents=True)
    scene.render.filepath = str(FRAMES / "frame-")
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(animation=True)
    subprocess.run([
        "ffmpeg","-y","-hide_banner","-loglevel","error","-framerate",str(FPS),
        "-i",str(FRAMES/"frame-%04d.png"),"-vf",
        "eq=brightness=0.045:gamma=1.18:saturation=1.18",
        "-c:v","libx264","-preset","medium","-crf","17","-pix_fmt","yuv420p",str(MOVIE)
    ], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args()
    build(args.render)
