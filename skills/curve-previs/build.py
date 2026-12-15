"""Bake a metric coastal shot into Blender. Export its evaluated triangles and matrices."""

import argparse
import json
import math
import time
from pathlib import Path

import bpy
import cars
import numpy as np
from layout import FPS, LANE, H, N, W, metadata, rig, route, schedule, yaw
from mathutils import Matrix, Vector
from terrain import terrain


def scenery():
    vs, fs, slots, colors = terrain()
    mesh = bpy.data.meshes.new("Pacific highway")
    mesh.from_pydata(vs, [], fs)
    for value, mode in colors:
        mat = bpy.data.materials.new("env-" + value)
        mat.diffuse_color = cars._rgb(value)
        mat["mode"] = mode
        mesh.materials.append(mat)
    mesh.polygons.foreach_set("material_index", np.array(slots, dtype="i"))
    mesh.update()
    ob = bpy.data.objects.new("Sea • granite • three lanes", mesh)
    bpy.context.collection.objects.link(ob)
    return ob


def triangles(ob):
    # Vertex attributes are in object space. Preserve Blender split normals and material IDs.
    mesh = ob.data
    mesh.calc_loop_triangles()
    n = len(mesh.loop_triangles)
    tri = np.empty((n, 3), dtype=np.int32)
    loops = np.empty_like(tri)
    mt = np.empty(n, dtype=np.int32)
    co = np.empty((len(mesh.vertices), 3), dtype="f")
    norms = np.empty((len(mesh.loops), 3), dtype="f")
    mesh.vertices.foreach_get("co", co.reshape(-1))
    mesh.loop_triangles.foreach_get("vertices", tri.reshape(-1))
    mesh.loop_triangles.foreach_get("loops", loops.reshape(-1))
    mesh.loop_triangles.foreach_get("material_index", mt)
    mesh.corner_normals.foreach_get("vector", norms.reshape(-1))
    mats = []
    for material in mesh.materials:
        mode = material.get("mode", 0)
        metal = 0
        glow = 0
        rough = 0.7
        if material.use_nodes:
            shader = material.node_tree.nodes.get("Principled BSDF")
            if shader:
                metal = shader.inputs["Metallic"].default_value
                rough = shader.inputs["Roughness"].default_value
                glow = shader.inputs["Emission Strength"].default_value
        mats.append([*material.diffuse_color[:3], mode, metal, rough, glow])
    attrib = np.array(mats, dtype="f")[mt]
    return np.concatenate(
        (co[tri.ravel()], norms[loops.ravel()], attrib.repeat(3, axis=0)), axis=1
    )


def safe_distance(p, q):
    # Separation along any of four local axes proves no box intersection.
    delta = np.array(p["xyz"][:2]) - q["xyz"][:2]

    def axes(actor):
        a = actor["yaw"]
        return np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])

    u, v = axes(p), axes(q)
    z = np.vstack((u, v))
    size = np.array([1.15, 2.51])
    return float(
        np.max(np.abs(z @ delta) - np.abs(z @ u.T) @ size - np.abs(z @ v.T) @ size)
    )


def bake(folder, wide):
    start = time.perf_counter()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Coast convoy"
    scene.render.resolution_x = W
    scene.render.resolution_y = H
    scene.render.resolution_percentage = 100
    scene.frame_start = 1
    scene.frame_end = N
    scene.render.fps = FPS
    scene.render.fps_base = 1.0
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 8
    scene.cycles.max_bounces = 3
    scene.world = bpy.data.worlds.new("Daylight")
    scene.world.color = (0.46, 0.61, 0.8)
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 20))
    sun = bpy.context.object
    sun.rotation_euler = Vector((-0.57, -0.36, -1)).to_track_quat("-Z", "Y").to_euler()
    sun.data.energy = 3.2
    sun.data.angle = 0.07
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    cam.name = "Chase camera"
    cam.data.sensor_width = 36.0
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.clip_start = 0.14
    cam.data.clip_end = 900
    scene.camera = cam
    scene.view_layers[0].use_pass_object_index = True
    scene.view_layers[0].use_pass_z = True
    n = 20 if wide else 3
    count_label = "high" if wide else "chase"
    out = folder / "outputs"
    out.mkdir(exist_ok=True, parents=True)
    (folder / "logs").mkdir(exist_ok=True)
    objects = [scenery()]
    fleet = []
    for j in range(n):
        m = metadata(j)
        name = f"hero-{j + 1:02d}"
        body, tires = cars.build(m["kind"], m["color"], name)
        for item in [body, *tires]:
            item.pass_index = j + 1
            objects.append(item)
        bpy.context.view_layer.update()
        # car module positions tyre origins at each axle. Bake rotation about local X.
        for t in tires:
            if abs(t.location.z - t["radius"]) > 0.001:
                raise ValueError("wheel not on ground")
            if t.rotation_euler.to_matrix() != Matrix.Identity(3):
                rot = t.rotation_euler.to_matrix()
                t.data.transform(rot.to_4x4())
                t.rotation_euler = (0, 0, 0)
            t.parent = body
        bpy.context.view_layer.update()
        corners = []
        for item in [body, *tires]:
            corners.extend([item.matrix_world @ Vector(v) for v in item.bound_box])
        limits = np.abs(np.array(corners)).max(axis=0)
        if limits[0] > 1.15 or limits[1] > 2.51:
            raise ValueError(f"Unexpected geometry {limits}")
        m["max_abs_xyz"] = limits.tolist()
        fleet.append((body, tires, m))
        print("rig", j + 1, limits.round(3), flush=True)
    frames = []
    for i in range(N):
        camera = rig(i, wide)
        cam.location = camera["eye"]
        cam.rotation_euler = (
            (Vector(camera["target"]) - cam.location)
            .to_track_quat("-Z", "Y")
            .to_euler()
        )
        cam.data.lens = camera["lens"]
        for attr in ["location", "rotation_euler"]:
            cam.keyframe_insert(attr, frame=i + 1)
        frame = {"frame": i, "sec": i / FPS, "rig": camera, "cars": []}
        for j, (ob, tires, meta) in enumerate(fleet):
            s = schedule(i, j)
            d = meta["lane"] * LANE
            a = yaw(s)
            center = route(s, d)
            ob.location = center
            ob.rotation_euler = (0.0, 0.0, a)
            for attr in ["location", "rotation_euler"]:
                ob.keyframe_insert(attr, frame=i + 1)
            s0 = schedule(0, j)
            distance = s - s0 + d * (a - yaw(s0))
            for tire in tires:
                steering = (
                    math.atan(2.8 * (yaw(s + 1) - yaw(s - 1)) * 0.5)
                    if tire.location.y > 0
                    else 0.0
                )
                tire.rotation_euler = (-distance / tire["radius"], 0, steering)
                tire.keyframe_insert("rotation_euler", frame=i + 1)
            frame["cars"].append({"id": j + 1, "s": s, "d": d, "xyz": center, "yaw": a})
        rows = frame["cars"]
        frame["gap_m"] = rows[0]["s"] - rows[1]["s"]
        frame["separation_m"] = min(
            safe_distance(a, b) for k, a in enumerate(rows) for b in rows[:k]
        )
        if frame["separation_m"] <= 0:
            raise ValueError("overlap")
        frames.append(frame)
    mats = []
    views = []
    max_contact = 0.0
    max_pos = 0.0
    for i in range(N):
        scene.frame_set(i + 1)
        bpy.context.view_layer.update()
        mats.append(
            np.array([np.array(obj.matrix_world) for obj in objects], dtype="f")
        )
        for j, (ob, tires, _) in enumerate(fleet):
            max_pos = max(
                max_pos,
                (
                    ob.matrix_world.translation - Vector(frames[i]["cars"][j]["xyz"])
                ).length,
            )
            frames[i]["cars"][j]["contact"] = []
            for tire in tires:
                c = tire.matrix_world.translation
                max_contact = max(max_contact, abs(c.z - tire["radius"]))
                frames[i]["cars"][j]["contact"].append(
                    [float(c.x), float(c.y), float(c.z - tire["radius"])]
                )
        ext = cam.matrix_world.inverted()
        proj = cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=W, y=H)
        views.append(np.array(proj @ ext, dtype="f"))
        frames[i]["rig"]["world_to_clip"] = views[-1].tolist()
    if max_contact > 0.001 or max_pos > 0.001:
        raise ValueError((max_contact, max_pos))
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(
        filepath=str((out / f"{count_label}.blend").resolve()), compress=True
    )
    arrays = {f"mesh{idx}": triangles(obj) for idx, obj in enumerate(objects)}
    arrays.update(
        transforms=np.array(mats),
        views=np.array(views),
        ids=np.array([obj.pass_index for obj in objects]),
        eyes=np.array([f["rig"]["eye"] for f in frames], dtype="f"),
    )
    np.savez(out / f"{count_label}.npz", **arrays)
    log = {
        "engine": bpy.app.version_string,
        "frames": frames,
        "fleet": [m for _, _, m in fleet],
        "max_tire_error_m": max_contact,
        "max_actor_error_m": max_pos,
        "min_separation_m": min(f["separation_m"] for f in frames),
        "sensor_width_mm": 36,
        "seconds": time.perf_counter() - start,
    }
    (folder / "logs" / f"{count_label}-scene.json").write_text(
        json.dumps(log, ensure_ascii=False, separators=(",", ":")) + "\n"
    )
    print(count_label, "baked", log["seconds"], max_contact, max_pos, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--wide", action="store_true")
    a = p.parse_args()
    bake(a.folder, a.wide)
