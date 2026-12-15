"""Fit visible shells to the measured contact plane. Preserve the solver stream.

Only the affected frames and their shutter neighbours have to be retraced.
Offsets are local to this street and this choice of models. Angles still come
from the same dynamics samples.
"""

import json, hashlib
import bpy
from sequence import OUT, LOG
from mathutils import Vector


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


src = OUT / "breakaway.blend"
dst = OUT / "breakaway-final.blend"
bpy.ops.wm.open_mainfile(filepath=str(src))
s = bpy.context.scene
changed = set()
fits = {}


def fit(name, axis, first, values):
    obj = bpy.data.objects[name]
    s.frame_set(first + 1)
    base = obj.location.copy()
    # The added bus plate is in the scaled and reversed local frame of the asset.
    for i, delta in enumerate([0, *values, 0], start=first - 1):
        s.frame_set(i + 1)
        if obj.parent:
            vec = Vector((0, delta, 0))
            ref = obj.parent.matrix_world @ obj.matrix_parent_inverse
            obj.location = base + ref.to_3x3().inverted() @ vec
            obj.keyframe_insert("location", frame=i + 1)
        else:
            obj.location[axis] += delta
            obj.keyframe_insert("location", index=axis, frame=i + 1)
        if delta:
            changed.add(i)
    for fc in obj.animation_data.action.fcurves:
        if fc.data_path == "location":
            for pt in fc.keyframe_points:
                pt.interpolation = "LINEAR"
    fits.setdefault(name, {})["XYZ"[axis]] = dict(first=first, offset_m=values)


# Local steel folds at the contacts. The two cars briefly rebound in between.
fit(
    "Drive.black",
    1,
    137,
    [
        0.063,
        0.04,
        0.052,
        0.054,
        -0.048,
        -0.046,
        0.014,
        0.025,
        0.028,
        0.027,
        0.016,
        -0.011,
        -0.054,
        -0.02,
        -0.006,
    ],
)
# Secondary flex of the plate against its mounting bracket.
fit(
    "Drive.bus.rear-plate",
    1,
    145,
    [0.059, 0.064, 0.087, 0.082, 0.073, 0.042, 0.011, 0.004],
)
# A low, rounded nose reaches the sill later than its box collider. Close the
# measured gap during the impact. Blend the offset out as the wheel unloads.
fit(
    "Drive.amber",
    1,
    181,
    [
        0.029,
        0.095,
        0.186,
        0.278,
        0.344,
        0.380,
        0.302,
        0.218,
        0.193,
        0.197,
        0.165,
        0.124,
        0.081,
        0.042,
        0.012,
    ],
)
measurements = json.loads((LOG / "contact-scene.json").read_text())
# F262 is the sampled local minimum after the second contact begins.
gap = measurements["262"]["black"][0]
assert 0.008 < gap < 0.016
fit("Drive.black", 2, 262, [0.001 - gap])
s.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(dst), compress=True)
(LOG / "pickup.json").write_text(
    json.dumps(
        dict(
            base=sha(src),
            final=sha(dst),
            shifts=fits,
            rerender=sorted({i + j for i in changed for j in [-1, 0, 1]}),
        ),
        indent=2,
    )
)
