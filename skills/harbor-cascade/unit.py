"""Additional photography on the same motion. Only change camera/lens keys."""

import math
import bpy
from mathutils import Quaternion, Vector
from reel import OUT, LOG, read, sha, write
from lenses import linear
from bpy_extras.object_utils import world_to_camera_view


def setup():
    src = OUT / "locked.blend"
    assert sha(src) == read(LOG / "locked.json")["sha"]
    bpy.ops.wm.open_mainfile(filepath=str(src))
    s = bpy.context.scene
    black = s.objects["Drive.black"]
    poses = {}
    for i in range(219, 244):
        s.frame_set(i + 1)
        poses[i] = black.matrix_world.copy()

    def go(ob, pos, orient, f, lens, focus):
        ob.location = pos
        ob.rotation_quaternion = orient
        ob.data.lens = lens
        ob.data.dof.focus_distance = focus
        ob.keyframe_insert("location", frame=f + 1)
        ob.keyframe_insert("rotation_quaternion", frame=f + 1)
        ob.data.keyframe_insert("dof.focus_distance", frame=f + 1)
        ob.data.keyframe_insert("lens", frame=f + 1)

    # A small rear-facing rig on the silver car shows how little distance
    # remains between its rear door and the fast approaching black SUV.
    ob = s.objects["CAM / Cascade / crush"]
    ob.animation_data_clear()
    ob.data.animation_data_clear()
    ob.data.dof.aperture_fstop = 7.1
    ob.data.clip_start = 0.035
    for i in range(127, 158):
        s.frame_set(i + 1)
        m = s.objects["Drive.silver"].matrix_world.copy()
        pos = m @ Vector((-1.215, 0.335, 1.137))
        rq = m.to_quaternion() @ Vector((-0.225, -1.0, -0.08)).to_track_quat("-Z", "Y")
        go(ob, pos, rq, i, 17.65, 2.43)
    linear(ob)
    linear(ob.data)
    mounts = []
    for k in ["pivot", "roof"]:
        ob = s.objects["CAM / Cascade / " + k]
        ob.animation_data_clear()
        ob.data.animation_data_clear()
        ob.data.dof.aperture_fstop = 6.7
        ob.data.clip_start = 0.035
        prev = None
        for i, m in poses.items():
            # Camera clamped to the passenger-side fender. Both its view and
            # its horizon are tied to the evaluated chassis, including heave.
            pos = m @ Vector((1.115, 1.285, 1.115))
            rq = m.to_quaternion() @ Vector((0.285, -1.0, -0.068)).to_track_quat(
                "-Z", "Y"
            )
            if prev and rq.dot(prev) < 0:
                rq.negate()
            prev = rq.copy()
            go(ob, pos, rq, i, 17.8, 1.67)
            if k == "roof":
                mounts.append(dict(frame=i, height=pos.z))
        linear(ob)
        linear(ob.data)
    # Cross the crease diagonally. Keep the moving bonnet and the engine
    # compartment together in the frame as the two cars recoil.
    ob = s.objects["CAM / Cascade / sandwich"]
    ob.animation_data_clear()
    ob.data.animation_data_clear()
    ob.data.dof.aperture_fstop = 4.7
    for i in range(365, 394):
        u = (i - 366) / 26
        s.frame_set(i + 1)
        pt = s.objects["Drive.a0"].matrix_world @ Vector((0, 2, 0.9))
        qt = s.objects["Drive.b0"].matrix_world @ Vector((0, 2, 0.9))
        pos = Vector((-5.02 + 0.24 * u, 40.08 + 3.25 * u, 2.78 + 0.92 * u))
        vec = (pt + qt) * 0.5 + Vector((0, 0, 0.22 + 0.40 * u)) - pos
        rot = vec.to_track_quat("-Z", "Y") @ Quaternion(
            (0, 0, 1), math.radians(-4.35 + 3.36 * u)
        )
        go(ob, pos, rot, i, 31.8 - 5.1 * u, vec.length)
    linear(ob)
    linear(ob.data)
    # Reverse of the junction. Fly away from the clock down to the wreck.
    ob = s.objects["CAM / Cascade / aftermath"]
    ob.animation_data_clear()
    ob.data.animation_data_clear()
    ob.data.dof.aperture_fstop = 7.5
    points = []
    for i in range(449, 481):
        u = (i - 450) / 29
        pos = Vector((-6.98 + 5.95 * u, 79.1 - 12.1 * u, 23.78 - 9.68 * u))
        aim = Vector((-6.47 + 7.55 * u, 49.0 + 1.68 * u, 9.68 - 8.12 * u))
        vec = aim - pos
        rot = vec.to_track_quat("-Z", "Y") @ Quaternion(
            (0, 0, 1), math.radians(1.5 - 2.3 * u)
        )
        go(ob, pos, rot, i, 18.5 + 5.9 * u, vec.length)
    linear(ob)
    linear(ob.data)
    for i in range(450, 480):
        s.frame_set(i + 1)

        def proj(vec):
            return [round(c, 4) for c in world_to_camera_view(s, ob, vec)]

        points.append(
            dict(
                frame=i,
                clock=proj(Vector((-14.9, 67.6, 22.2))),
                black=proj(black.matrix_world @ Vector((0, 0, 0.81))),
            )
        )
    assert min(item["height"] for item in mounts if 221 <= item["frame"] <= 240) > 0.035
    s.frame_set(1)
    target = OUT / "unit.blend"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    write(
        LOG / "unit.json",
        dict(sha=sha(target), source=sha(src), mount=mounts, overhead=points),
    )
    print(
        "Camera heights",
        mounts[0],
        mounts[-3],
        "clock and car",
        points[0],
        points[-1],
        flush=True,
    )


if __name__ == "__main__":
    setup()
