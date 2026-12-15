"""Convert the solver's transverse spin into the vehicle's local left axis.
Flatten only rubber below its loaded contact height, after evaluating spin.
"""

import bpy, numpy as np

s = bpy.context.scene
s.frame_set(1)
rubber = []
for o in bpy.data.objects:
    if o.get("vehicle_wheel_spin") and o.animation_data:
        for curve in o.animation_data.action.fcurves:
            if curve.data_path == "rotation_euler" and curve.array_index == 1:
                for k in curve.keyframe_points:
                    k.co[1] *= -1
                curve.update()
    if o.type != "MESH" or not o.data.shape_keys:
        continue
    keys = o.data.shape_keys.key_blocks
    if "Tire rest" not in keys:
        continue
    # Geometry in the original file uses a material-specific shape key.
    # A stationary load flattening must not rotate around with the tyre.
    for n in ["Tire loaded", "Tire impact"]:
        keys[n].mute = True
    # Solver radii include the tyre tread omitted from the simplified render asset.
    # Hold rim dimensions fixed; add thickness in the tyre tread only.
    contact = o.shape_key_add(name="Ground compression", from_mix=False)
    contact.value = 1
    rest = np.zeros((len(o.data.vertices), 3), dtype=np.float32)
    keys[0].data.foreach_get("co", rest.ravel())
    ids = set()
    for face in o.data.polygons:
        if o.data.materials[face.material_index].get("vehicle_role") == "tire-rubber":
            ids.update(face.vertices)
    assert ids, o.name
    hub = o.parent
    while not hub.get("vehicle_hub"):
        hub = hub.parent
    rubber.append((o, hub, rest, np.array(sorted(ids)), contact))
assert len(rubber) == 8
# Move boot lining, outer lamp lenses, inset reflectors and steel as one crushed shell.
for tag in ("silver", "black"):
    r = bpy.data.objects["Pursuer." + tag]
    for ob in r.children_recursive:
        if ob.type != "MESH" or any(
            k in ob.name.lower()
            for k in (
                "wheel",
                "caliper",
                "mirror",
                "glass",
                "seat",
                "belt",
                "handle",
                "door_",
                "card_",
                "spin",
            )
        ):
            continue
        if not ob.data.shape_keys:
            ob.data = ob.data.copy()
            ob.shape_key_add(name="Undamaged")
            key = ob.shape_key_add(name="Permanent crush")
            for f, a in ((97, 0), (100, 0.35), (103, 0.95), (105, 1)):
                key.value = a
                key.keyframe_insert("value", frame=f)
        keys = ob.data.shape_keys.key_blocks
        if "Permanent crush" not in keys:
            continue
        key = keys["Permanent crush"]
        M = np.array(r.matrix_world.inverted() @ ob.matrix_world)
        local = np.zeros((len(key.data), 3), dtype=np.float32)
        keys[0].data.foreach_get("co", local.ravel())
        xyz = local @ M[:3, :3].T + M[:3, 3]
        x, y, z = xyz.T

        def soft(a):
            b = a.clip(0, 1)
            return b * b * (3 - 2 * b)

        sign = 1 if tag == "silver" else -1
        w = soft((-sign * x - 1.37) / 0.93) * soft((sign * y + 0.17) / 0.72)
        dz = w * (0.055 + 0.052 * np.cos(19 * z + 2 * y - 10 * x) + 0.035 * np.sin(12 * y + 8 * z))
        if "boot_body" in ob.name:
            dz += w * 0.075
        dx = w * sign * (0.218 + 0.045 * np.sin(10 * y + 22 * z))
        dy = -sign * w * (0.076 + 0.045 * np.sin(20 * x + 12 * z))
        p = local + np.array([dx, dy, dz]).T @ np.linalg.inv(M[:3, :3]).T
        key.data.foreach_set("co", np.ascontiguousarray(p, dtype="f").ravel())


def ground():
    for o, hub, rest, ids, key in rubber:
        M = np.array(o.matrix_world)
        xyz = rest[ids] @ M[:3, :3].T + M[:3, 3]
        H = np.array(hub.matrix_world)
        rel = xyz - H[:3, 3]
        axis = H[:3, 1]
        axis = axis / np.linalg.norm(axis)
        radial = rel - np.outer(rel @ axis, axis)
        radius = np.maximum(0.0001, np.linalg.norm(radial, axis=1))
        target = 0.39 if "black" in hub.name else 0.345
        band = np.clip((radius - 0.72 * target) / (0.20 * target), 0, 1)
        xyz += radial * ((target - radius.max()) * band / radius)[:, None]
        # Global wet road lies at z=0. Avoid the visibly rotating flat spot.
        rise = xyz[:, 2].copy()
        R = H[2, 3] - rise.min()
        delta = R - H[2, 3]
        w = np.clip((0.145 - rise) / 0.15, 0, 1) ** 2
        side = np.tanh(((xyz - H[:3, 3]) @ H[:3, 1]) / 0.038)
        xyz += np.outer(w * side * min(0.022, 0.004 + max(0, delta) * 0.35), H[:3, 1])
        xyz[:, 2] = 0.002 + 0.5 * (rise + np.sqrt(rise * rise + 0.000065))
        p = rest.copy()
        p[ids] = (xyz - M[:3, 3]) @ np.linalg.inv(M[:3, :3]).T
        key.data.foreach_set("co", p.ravel())
        o.data.update()
