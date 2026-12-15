"""Fit the six new LOD0 cars, paint and wheels. Body time uses signed wheel hinges."""

import math
import numpy as np
import bpy
from mathutils import Vector, Quaternion, Matrix
from reel import CONTROL, TIMES, COUNT, frame, old
from lenses import linear
from coachwork import solid, varnish, rubber, glazing, lamp, shader
import motors, build
from street import Batch

PALETTE = {
    "a0": (0.63, 0.61, 0.53),
    "a1": (0.015, 0.077, 0.187),
    "a2": (0.35, 0.021, 0.013),
    "b0": (0.092, 0.232, 0.223),
    "b1": (0.43, 0.39, 0.348),
    "b2": (0.246, 0.041, 0.02),
}


def sync_background(s, take):
    # Preserve the original plate and bay clearances at the first contact.
    from press import key

    mount = bpy.data.objects["Pressed number plate"].parent
    home = mount.location.y
    key(
        mount,
        "location",
        1,
        [
            (0, home),
            (135, home),
            (136, home - 0.004),
            (137, home - 0.076),
            (139, home - 0.12),
        ],
    )
    root = s.objects["Drive.silver"]
    bay = s.objects["Drive.silver.bays"]
    step = (
        root.matrix_world.inverted()
        @ bay.parent.matrix_world
        @ bay.matrix_parent_inverse
    ).to_3x3().inverted() @ Vector((0, 0.021, 0))
    for j, v in enumerate(step):
        x = bay.location[j]
        key(
            bay,
            "location",
            j,
            [
                (0, x),
                (136, x),
                (138, x + v),
                (144, x + v),
                (147, x + 2.2 * v),
                (151, x + 2.2 * v),
                (156, x),
            ],
        )
    for obj in root.children_recursive:
        if obj.name.startswith("Damage / silver front lamp cavity"):
            key(obj, "location", 1, [(144, 0.42), (145, 0.304), (147, 0.202), (149, 0)])
    plate = s.objects["Drive.bus.rear-plate"]
    origin = plate.location.copy()
    step = (
        s.objects["Drive.bus"].matrix_world.inverted()
        @ plate.parent.matrix_world
        @ plate.matrix_parent_inverse
    ).to_3x3().inverted() @ Vector((0, 0.045, 0))
    for j, v in enumerate(step):
        x = origin[j]
        key(
            plate,
            "location",
            j,
            [(0, x), (143, x), (147, x + v), (151, x + v), (155, x)],
        )
    removed = set()
    for spec in take.specs.values():
        r = s.objects[spec["scene_root"]]
        removed.update([r, *r.children_recursive])
    if CONTROL:
        r = s.objects["Approach.0.1"]
        removed.update([r, *r.children_recursive])
    bpy.data.batch_remove(ids=removed)
    # Trailing cars stay behind the new impact group. Move whole strings to
    # retain their individual braking, lane choice, suspension and wheel keys.
    for obj in s.objects:
        shift = 0
        if obj.name.startswith("Approach.0.") and not obj.parent:
            shift = -67
        if (
            obj.name.startswith("Queue.")
            and not obj.parent
            and int(obj.name.split(".")[1]) >= 18
        ):
            shift = 32
        if not shift:
            continue
        for fc in obj.animation_data.action.fcurves:
            if fc.data_path == "location" and fc.array_index == 1:
                for keypt in fc.keyframe_points:
                    keypt.co.y += shift
                fc.update()
    # Keys for retained background, primary glass, extras and motion props.
    count = 0
    for act in bpy.data.actions:
        if not act.users:
            continue
        for fc in act.fcurves:
            points = fc.keyframe_points
            if not points or points[-1].co.x < 291:
                continue
            a = np.empty(len(points) * 2, dtype="f")
            points.foreach_get("co", a)
            orig = a[::2] - 1
            new = np.interp(
                np.interp(orig, np.arange(len(old.TIMES)), old.TIMES),
                TIMES,
                np.arange(COUNT),
            )
            new = np.where(orig > 383, frame(old.TIMES[-1]) + orig - 383, new)
            a[::2] = np.where(orig >= 290, new, orig) + 1
            points.foreach_set("co", a)
            fc.update()
            count += 1
    s.frame_set(1)
    return count


def variant(s, k, spec, take):
    kind = "black" if spec["model"] == "suv" else "silver"
    motors._SPECS[k] = dict(
        motors._SPECS[kind],
        name="Drive." + k,
        color=(*PALETTE[k], 1),
        size=tuple(spec[d] for d in ["width", "length", "height"]),
    )
    r = motors.make(k)
    bpy.context.view_layer.update()
    r["livery"] = list(PALETTE[k])
    for w in list(build.wheels(r)):
        tr = w.matrix_world.copy()
        pivot = bpy.data.objects.new(k + " / Hub " + w.get("wheel_label", ""), None)
        s.collection.objects.link(pivot)
        pivot.parent = r
        pivot.location = tr.translation
        pivot["wheel_radius"] = pivot.location.z
        pivot["vehicle_wheel"] = True
        del w["vehicle_wheel"], w["wheel_radius"]
        w.parent = pivot
        w.matrix_parent_inverse.identity()
        w.matrix_basis = tr
        w.location = (0, 0, 0)
        w.scale.y = w.scale.z
    mats = {}
    t0 = take.hits(k)[0]["at"]
    for o in r.children_recursive:
        if o.type != "MESH":
            continue
        for slot in o.material_slots:
            m = slot.material
            if not m or not m.use_nodes:
                continue
            role = m.get("vehicle_role", "")
            if not role or m.name.startswith(("mirror", "lens")):
                continue
            if m not in mats:
                new = m.copy()
                new.name = "Cascade / " + k + " / " + m.name
                mats[m] = new
                if role.startswith("paint"):
                    varnish(new, PALETTE[k], 0.43 if k in ["a0", "a2"] else 0.61, r)
                if role == "glass":
                    glazing(new, (0.54, 0.625, 0.677))
                if role == "rubber":
                    rubber(new)
                if role in ("headlight", "taillight"):
                    tail = role == "taillight"
                    lamp(new, r, "tail" if tail else "head")
                    new.node_tree.animation_data_clear()
                    v = shader(new)[1].inputs["Emission Strength"]
                    for at, bright in [
                        (t0 - 0.65, 1.5 if tail else 7.5),
                        (t0 - 0.41, 9 if tail else 7.5),
                        (t0, 9 if tail else 7.5),
                        (t0 + 0.07, 0.22 if not tail else 4.7),
                        (t0 + 0.13, 0.48 if not tail else 5),
                    ]:
                        v.default_value = bright
                        v.keyframe_insert("default_value", frame=frame(at) + 1)
            slot.link = "OBJECT"
            slot.material = mats[m]
    source = s.objects["Driver • " + kind]
    driver = source.copy()
    driver.name = "Cascade occupant " + k
    driver.data = source.data.copy()
    if driver.data.shape_keys:
        driver.shape_key_clear()
    driver.animation_data_clear()
    s.collection.objects.link(driver)
    driver.parent = r
    driver.matrix_parent_inverse.identity()
    driver.matrix_basis = (
        s.objects["Drive." + kind].matrix_world.inverted() @ source.matrix_world
    )
    driver.rotation_mode = "XYZ"
    orig = driver.rotation_euler.x
    # Short restrained movement about the seat, bounded by the windscreen.
    for dt, pitch in [(-0.032, 0), (0.086, -0.112), (0.21, 0.034), (0.44, -0.018)]:
        driver.rotation_euler.x = orig + pitch
        driver.keyframe_insert("rotation_euler", index=0, frame=frame(t0 + dt) + 1)
    bpy.context.view_layer.update()
    return r, kind


def get_cloud(s, r):
    from panel_check import triangles

    s.frame_set(309)
    shapes = triangles(r, bpy.context.evaluated_depsgraph_get())
    xyz = np.vstack(
        [
            v[2]
            for v in shapes
            if not v[0].startswith(("Smoke", "Spray", "Walker", "Glint", "Damage /"))
        ]
    )
    inv = np.asarray(r.matrix_world.inverted())
    local = xyz @ inv[:3, :3].T + inv[:3, 3]
    return local[
        (np.abs(local[:, 0]) < 1.10)
        & (np.abs(local[:, 1]) < 2.57)
        & (local[:, 2] > -0.01)
        & (local[:, 2] < 1.83)
    ]


def motion(s, r, k, take, extra):
    path = take.paths[k]
    s.frame_set(1)
    start = 0 if extra else 307
    if k == "red":
        start = 307
    r.rotation_mode = "QUATERNION"
    wheels = build.wheels(r)
    data = []
    for w in wheels:
        xyz = (r.matrix_world.inverted() @ w.matrix_world).translation
        corner = 2 * int(xyz.y > 0) + int(xyz.x > 0)
        radius = float(w.get("wheel_radius", w.get("radius", 0.34)))
        rad = (
            take.specs[k]["wheel_radius"]
            if extra
            else dict(black=0.39, silver=0.34, amber=0.4, bus=0.49, red=0.358)[k]
        )
        prev = 0.0
        if not extra and w.animation_data:
            fc = next(
                (
                    fc
                    for fc in w.animation_data.action.fcurves
                    if fc.data_path == "rotation_euler" and fc.array_index == 0
                ),
                None,
            )
            if fc:
                prev = fc.evaluate(start)
        if extra or k != "red":
            data.append([w, corner, radius, rad, prev])
        elif w.animation_data:
            data.append([w, corner, radius, rad, prev])
    cloud = get_cloud(s, r) if k == "black" else None
    prev_q = None
    if start:
        s.frame_set(start)
        prev_q = r.rotation_quaternion.copy()
    offsets = []
    for i in range(start, COUNT):
        p = path[i]
        q = Quaternion(p[3:7])
        if prev_q and prev_q.dot(q) < 0:
            q.negate()
        prev_q = q.copy()
        z = p[2] + 0.0018
        if cloud is not None:
            lowest = float((cloud @ np.array(q.to_matrix()[2])).min())
            gap = z + lowest
            # The solver cabin has square shoulders. Use the support of the
            # curved roof, preserving airborne and second-rebound intervals.
            support = 0.001 - lowest
            up = p[-1]
            if up < -0.62:
                target = max(support, z - 0.10 * (-up) ** 4)
                if gap < 0.17:
                    target = support
                z = target
            else:
                z = max(z, support)
            offsets.append([i, round(z - p[2], 4), round(z + lowest, 4)])
        r.location = (*p[:2], z)
        r.rotation_quaternion = q
        for prop in ["location", "rotation_quaternion"]:
            r.keyframe_insert(prop, frame=i + 1)
        for d in data:
            w, index, radius, rad, theta = d
            if i:
                if k == "red":
                    theta -= (
                        float(np.linalg.norm(path[i, :2] - path[i - 1, :2])) / radius
                    )
                else:
                    theta += (p[12 + index] - path[i - 1, 12 + index]) * rad / radius
            d[-1] = theta
            w.rotation_euler.x = theta
            w.keyframe_insert("rotation_euler", index=0, frame=i + 1)
    linear(r)
    for w in wheels:
        linear(w)
    s.frame_set(1)
    return dict(actor=k, wheels=len(wheels), start=start, ground=offsets)


def special(s):
    # Machine-turned rims, valve details, brake rotor and asymmetric pads.
    alloy = solid("Diamond cut lip", (0.54, 0.56, 0.6), 0.23, 0.91)
    rotor = solid("Radial lathe", (0.15, 0.152, 0.156), 0.34, 0.86)
    dark = solid("Pad shadow", (0.012, 0.013, 0.015), 0.46, 0.3)
    tire = solid("Shoulder", (0.025, 0.027, 0.028), 0.7)
    red = solid("Heat proof red", (0.36, 0.027, 0.01), 0.37, 0.25)
    for k in ["black", "silver", "a1", "b1"]:
        if k == CONTROL:
            continue
        r = s.objects["Drive." + k]
        for w in build.wheels(r):
            tr = r.matrix_world.inverted() @ w.matrix_world
            hub = tr.translation
            side = 1 if hub.x > 0 else -1
            R = hub.z
            geom = Batch()

            def loc(x, rad, a):
                return (x * side, rad * math.sin(a), rad * math.cos(a))

            for j in range(64):
                a = j * math.tau / 64
                b = (j + 1) * math.tau / 64
                for x, rad, thick, m in [
                    (0.116, R * 0.715, 0.004, alloy),
                    (0.112, R * 0.84, 0.003, tire),
                    (0.114, R * 0.884, 0.002, tire),
                    (0.116, R * 0.218, 0.003, alloy),
                ]:
                    geom.tube(loc(x, rad, a), loc(x, rad, b), thick, m, 5)
                if j % 2 == 0:
                    geom.tube(
                        loc(0.067, R * 0.53, a), loc(0.076, R * 0.53, a), 0.008, dark, 5
                    )
            geom.tube((side * 0.06, 0, 0), (side * 0.067, 0, 0), R * 0.58, rotor, 48)
            for j in range(5):
                pt = loc(0.123, R * 0.15, j * math.tau / 5)
                geom.tube(pt, (pt[0] + side * 0.013, *pt[1:]), 0.012, alloy, 6)
            new = geom.finish("CNC / " + k)
            new.parent = w
            new.matrix_parent_inverse = tr.inverted() @ Matrix.Translation(hub)
            if k == "black" and side > 0 and hub.y < 0:
                # The trailing coupe rips the outer rim trim off the rear wheel.
                new.hide_render = False
                new.keyframe_insert("hide_render", frame=186)
                new.hide_render = True
                new.keyframe_insert("hide_render", frame=187)
            # The caliper remains on the hub carrier as the disc spins.
            cal = Batch()
            cal.orb(
                (hub.x + 0.07 * side, hub.y + 0.137, hub.z),
                (0.02, 0.051, 0.083),
                red,
                12,
                8,
            )
            c = cal.finish("Brake / " + k)
            c.parent = r
    return 12 if CONTROL else 16
