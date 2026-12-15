"""Measure which tracks, camera matrices, and static geometric data change under edits."""

import hashlib
import json

import bpy
import numpy as np
import stage

base = stage.CITY
other = stage.TRANSFER


def get(b, n):
    return json.loads((b / "logs" / f"{n}-frames.json").read_text())


def mesh_sig(s):
    h = hashlib.sha256()
    for o in sorted(s.objects, key=lambda item: item.name):
        if (
            o.type != "MESH"
            or o.parent
            or o.name.startswith(("Drive.", "Park.", "__vehicle"))
        ):
            continue
        h.update(o.name.encode())
        arr = np.empty(len(o.data.vertices) * 3, dtype="f")
        o.data.vertices.foreach_get("co", arr)
        h.update(arr.tobytes())
        h.update(np.array(o.matrix_world).tobytes())
    return h.hexdigest()


def snapshot(b, n):
    bpy.ops.wm.open_mainfile(filepath=str(b / "outputs" / f"{n}.blend"))
    s = bpy.context.scene
    cam = bpy.data.objects["CAM • follow"]
    dr = {obj["actor"]: obj for obj in s.objects if obj.get("actor")}
    h = hashlib.sha256()
    positions = []
    for f in range(144):
        s.frame_set(f + 1)
        h.update(np.array(cam.matrix_world).tobytes())
        positions.append(
            {k: tuple(ob.location) + tuple(ob.rotation_euler) for k, ob in dr.items()}
        )
    return dict(
        camera=h.hexdigest(),
        fixed_mesh_vertex_hash=mesh_sig(s),
        wheel_radius=[
            ob["radius"]
            for ob in bpy.data.objects
            if ob.name.startswith("Drive.red.wheel.") and ob.get("vehicle_wheel")
        ],
        shape=dr["red"]["vehicle_kind"],
        materials=len(bpy.data.materials),
        objects=len(dr),
        unpacked_images=[
            im.name
            for im in bpy.data.images
            if im.source == "FILE" and im.filepath and not im.packed_file
        ],
    ), positions


summary = {}
ref, source = snapshot(base, "port")
summary["port"] = ref
for k in ("delayed", "market", "sedan", "density"):
    cur, rows = snapshot(other, k)
    delta = {
        name: max(
            float(np.linalg.norm(np.array(a[name][:3]) - b[name][:3]))
            for a, b in zip(source, rows)
        )
        for name in source[0]
    }
    cur.update(
        world_path_displacement_m={
            name: round(v, 4) for name, v in delta.items() if v > 1e-5
        },
        same_camera=cur["camera"] == ref["camera"],
        same_fixed_geometry=cur["fixed_mesh_vertex_hash"]
        == ref["fixed_mesh_vertex_hash"],
    )
    assert cur["same_camera"]
    if k != "market":
        assert cur["same_fixed_geometry"], k
    if k == "delayed":
        assert delta["black"] == 0 and delta["bus"] > 1 and delta["silver"] > 1
    if k in ("sedan", "density"):
        assert not cur["world_path_displacement_m"]
    summary[k] = cur
    stage.writej(other / "logs/edit-audit.json", summary)
print("Checked cameras and paths", list(summary))
