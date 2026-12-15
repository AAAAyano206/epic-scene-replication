"""Probe evaluated mesh/rig projection at actual rendered times. Blender -b tracking.blend -P measure.py."""

import json
import math
import os
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

s = bpy.context.scene
objs = s.objects
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dynamics import Sim

sim = Sim(2.65, 0.358)
timer = time.monotonic()


def mesh(o, dep):
    ev = o.evaluated_get(dep)
    me = ev.data
    locs = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", locs)
    xyz = locs.reshape((-1, 3))
    mat = np.asarray(ev.matrix_world)
    return xyz @ mat[:3, :3].T + mat[:3, 3]


def proj(cam, dep):
    return np.asarray(
        cam.calc_matrix_camera(dep, x=1920, y=960) @ cam.matrix_world.inverted()
    )


def pixels(v, mat):
    clip = v @ mat[:, :3].T + mat[:, 3]
    return (clip[:, :2] / clip[:, 3:4] * [1, -1] + 1) * [960, 480]


def bounds(v):
    return [*v.min(0).tolist(), *v.max(0).tolist()]


s.frame_set(1)
dep = bpy.context.evaluated_depsgraph_get()
road = mesh(objs["Street • measured contact surface"], dep)[::2]
h = objs["Hub.FR"]
sp = objs["Spin.FR"]
cal = objs["Caliper.FR"]
y = objs["yellow_trim"]
v = mesh(y, dep)
v = v[(v[:, 1] < -0.7) & (v[:, 0] > 0.40)]
print("CREST", bounds(v), v[:4], flush=True)
rot = objs["wheel.003"]
v = mesh(rot, dep) - np.array(h.matrix_world.translation)
for r in [0.11, 0.14, 0.19, 0.2, 0.22, 0.235, 0.25]:
    sub = v[np.abs(np.hypot(v[:, 0], v[:, 2]) - r) < 0.01]
    if len(sub):
        print("CAST", r, bounds(sub), flush=True)
for o in cal.children:
    if o.type == "MESH":
        print(
            "CAL",
            o.name,
            bounds(mesh(o, dep) - np.array(h.matrix_world.translation)),
            flush=True,
        )
rlist = []
n = int(os.getenv("CHECK_STEP", "1"))
# A subset of radial mesh rings is sufficient for the tyre contact band.
for i in range(0, 481, n):
    s.frame_set(i + 1)
    dep = bpy.context.evaluated_depsgraph_get()
    cam = s.camera
    st = sim.at(i / 120)
    C = proj(cam, dep)
    m = np.array(h.matrix_world.translation)
    # Subtract the common travelling origin only when comparing to road-fixed heights.
    offset = (
        objs["Travelling origin"].matrix_world.translation.x
        if "Travelling origin" in objs
        else 0.0
    )
    ev = mesh(objs["Casing.FR"], dep)
    low = ev[ev[:, 2] < 0.09]
    gaps = (low[:, 2] - np.interp(low[:, 0] - offset, road[:, 0], road[:, 2])) * 1000
    touching = low[gaps < 0.9]
    v = pixels(ev, C)
    a = ev[0] - m
    dot = np.array(objs["Check.FR"].matrix_world.translation) - m
    q = np.array(objs["Nickel valve.FR"].matrix_world.translation) - m
    normal = np.array(cal.matrix_world.translation) - m
    arch = np.array(objs["Suspended body"].matrix_world @ Vector((1.325, -0.94, 0.4)))
    pts = np.array([m + [0.0, -0.124, 0], m + q, m + dot, m + normal, arch])
    # For direct tracking in the video, project a unit circle in the wheel's face plane.
    circle = np.array(
        [
            m + [0, -0.132, 0],
            m + [0.311, -0.132, 0],
            m + [0, -0.132, 0.311],
            m + [-0.311, -0.132, 0],
            m + [0, -0.132, -0.311],
        ]
    )
    rows = dict(
        i=i,
        x=float(m[0] - offset),
        speed=st["speed"],
        z=float(m[2]),
        ground=sim.road(m[0] - offset),
        pitch=st["pitch"],
        clearance=float(arch[2] - m[2] - 0.358),
        normal_load=st["front_load"],
        min_gap_mm=float(np.min(gaps)),
        patch_mm=float(np.ptp(touching[:, 0]) * 1000) if len(touching) else 0.0,
        casing_phase=math.atan2(a[0], a[2]),
        valve_phase=math.atan2(q[0], q[2]),
        check_phase=math.atan2(dot[0], dot[2]),
        brake_phase=math.atan2(normal[0], normal[2]),
        bbox=bounds(v),
        features=pixels(pts, C).tolist(),
        circle=pixels(circle, C).tolist(),
    )
    rlist.append(rows)
    if i % n == 0 and i % (max(1, 120 // n) * n) == 0:
        print(
            "PROBE", i, rows["min_gap_mm"], rows["patch_mm"], rows["bbox"], flush=True
        )
for key in ["min_gap_mm", "clearance", "normal_load", "patch_mm", "z"]:
    vals = [r[key] for r in rlist]
    print("RANGE", key, min(vals), max(vals))
for key in ["casing_phase", "valve_phase", "check_phase", "brake_phase"]:
    phases = np.unwrap([r[key] for r in rlist])
    print("ANGLE", key, phases[-1] - phases[0])
print("RUNTIME", time.monotonic() - timer)
Path("geometry.json").write_text(json.dumps(rlist))
