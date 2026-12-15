"""Bake one editable take. All impact positions and rotations come from solve.py."""

import argparse, sys, math, json, time, random
import numpy as np
from math import sin, cos, pi
from sequence import (
    ROOT,
    BASE,
    LOG,
    OUT,
    TMP,
    TIMES,
    CARS,
    COUNT,
    SIM,
    shots,
    camera,
    screen,
    sample,
)

sys.path.insert(1, str(ROOT / "skills/harbor-city"))
import bpy
from mathutils import Vector, Quaternion
import street, photography as photo, vehicles

SIZES = {
    "black": (2.0, 4.9, 1.78),
    "silver": (1.9, 4.65, 1.45),
    "bus": (2.5, 10.5, 3.15),
    "red": (1.93, 4.70, 1.32),
    "amber": (1.93, 4.70, 1.32),
}


def clean_tree(o):
    for obj in [o, *o.children_recursive]:
        obj.animation_data_clear()
    o.location = (0, 0, 0)
    o.rotation_mode = "XYZ"
    o.rotation_euler = (0, 0, 0)
    for w in wheels(o):
        w.rotation_euler.x = 0


def wheels(root):
    return [
        o
        for o in root.children_recursive
        if o.get("vehicle_wheel") or o.get("wheel_radius")
    ]


def copycar(source, n, palette):
    root = vehicles._clone_tree(source, n)
    cache = {}
    for o in root.children_recursive:
        if o.type == "MESH":
            for slot in o.material_slots:
                m = slot.material
                if not m:
                    continue
                if m.get("vehicle_role") in ("paint", "paint_dark") or any(
                    k in m.name.lower() for k in ("bodypaint", "carpaint", "body paint")
                ):
                    if m not in cache:
                        nm = m.copy()
                        bs = nm.node_tree.nodes.get("Principled BSDF")
                        if bs:
                            for l in list(bs.inputs["Base Color"].links):
                                nm.node_tree.links.remove(l)
                            bs.inputs["Base Color"].default_value = street.rgb(palette)
                        cache[m] = nm
                    slot.link = "OBJECT"
                    slot.material = cache[m]
    return root


def rig(scene):
    for name, start, end, t0, t1 in shots():
        last = None
        for i in range(start - 1, end + 1):
            u = (i - start) / (end - start)
            t = t0 + u * (t1 - t0)
            eye, target, mm, tilt, fstop = camera(name, t, u)
            # Local impulse decay, common to every view, proportional to proximity.
            pulse = sum(
                math.exp(-(t - e["at"]) * 13) * min(1, e["impulse"] / 17000)
                for e in SIM["events"]
                if t >= e["at"]
            )
            eye = Vector(eye)
            target = Vector(target)
            aim = target - eye
            shake = 0.008 + 0.037 * pulse
            target += Vector([sin(i * 0.67), cos(i * 0.96), sin(i * 0.85)]) * shake
            o = photo.camera("Pier / " + name, eye, target, mm, aim.length, fstop)
            o.rotation_mode = "QUATERNION"
            q = (target - eye).to_track_quat("-Z", "Y") @ Quaternion(
                (0, 0, 1), math.radians(tilt + 0.30 * pulse * sin(i * 0.86))
            )
            if last and last.dot(q) < 0:
                q.negate()
            o.rotation_quaternion = q
            last = q
            o.keyframe_insert("location", frame=i + 1)
            o.keyframe_insert("rotation_quaternion", frame=i + 1)
            o.data.dof.keyframe_insert("focus_distance", frame=i + 1)
        m = scene.timeline_markers.new(name, frame=start + 1)
        m.camera = o


def local(o, root):
    return np.array(root.matrix_world.inverted() @ o.matrix_world)


def morph(root, car, path):
    # Map each plastic slide to the outer panels and the matching fixtures.
    # All meshes use common root-space coordinates, including glass and trim.
    w, l, h = SIZES[car]
    skip = {ob for o in wheels(root) for ob in [o, *o.children_recursive]}
    curves = {}
    for side in [1, -1, 0]:
        if side == 0 and car != "black":
            continue
        if car == "bus":
            if side != -1:
                continue
            vals = np.clip((TIMES - SIM["events"][1]["at"]) / 0.065, 0, 1) * 0.135
        elif side == 0:
            vals = 0.066 * np.clip(
                (TIMES - SIM["events"][5]["at"]) / 0.08, 0, 1
            ) + 0.062 * np.clip((TIMES - SIM["events"][7]["at"]) / 0.067, 0, 1)
        else:
            vals = np.maximum.accumulate(
                np.clip(path[:, 10 if side == 1 else 11], 0, 0.46)
            )
        if vals.max() < 0.03:
            continue
        mode = {1: "bonnet", -1: "boot", 0: "roof"}[side]
        curves[mode] = dict(max_m=float(vals.max()), affected=0, vertices=0)
        for o in root.children_recursive:
            if o in skip or o.type != "MESH" or not len(o.data.vertices):
                continue
            mat = local(o, root)
            raw = np.empty(len(o.data.vertices) * 3, dtype="f")
            o.data.vertices.foreach_get("co", raw)
            p = raw.reshape(-1, 3) @ mat[:3, :3].T + mat[:3, 3]
            x, y, z = p.T
            if side == 0:
                f = np.clip((z - h + 0.64) / 0.62, 0, 1) ** 1.67
                delta = np.stack(
                    [
                        f * 0.038 * np.sin(8 * y),
                        f * 0.02 * np.sin(x * 15),
                        -f * (0.9 + 0.18 * np.sin(y * 16 + x * 5)),
                    ],
                    1,
                )
            else:
                d = l * 0.5 - side * y
                region = 1.4 if car != "bus" else 1.05
                f = np.clip((region - d) / region, 0, 1)
                if car == "bus":
                    f *= np.clip((2.2 - z) / 0.9, 0, 1)
                crease = (
                    np.sin(13 * y + x * 3 + np.sin(4 * x)) * 0.6
                    + np.sin(29 * y + x * 7 + 5 * z) * 0.28
                    + np.sin(24 * x + 6 * z) * 0.12
                )
                delta = np.stack(
                    [
                        f * (0.11 * np.sign(x) + 0.13 * crease),
                        -side * f * (1 + 0.086 * crease),
                        f * (0.2 + 0.255 * crease + 0.15 * np.cos(x * 7)),
                    ],
                    1,
                )
            if not np.any(f > 0.016):
                continue
            if o.data.users > 1:
                o.data = o.data.copy()
            if not o.data.shape_keys:
                o.shape_key_add(name="Undamaged", from_mix=False)
            k = o.shape_key_add(name="Plastic / " + mode, from_mix=False)
            coords = (
                raw.reshape(-1, 3) + vals.max() * delta @ np.linalg.inv(mat[:3, :3]).T
            )
            k.data.foreach_set("co", coords.astype("f").flatten())
            curves[mode]["affected"] += 1
            curves[mode]["vertices"] += int((f > 0.016).sum())
            norm = vals / vals.max()
            for i in range(len(vals)):
                if (
                    i not in (0, len(vals) - 1)
                    and abs(norm[i] - norm[i - 1]) < 0.0001
                    and abs(norm[i] - norm[i + 1]) < 0.0001
                ):
                    continue
                k.value = float(norm[i])
                k.keyframe_insert("value", frame=i + 1)
    return curves


def keybody(root, car, path):
    root.rotation_mode = "QUATERNION"
    ws = wheels(root)
    print("WHEELS", car, [o.name for o in ws], flush=True)
    assert len(ws) == 4
    specs = []
    for o in ws:
        a = local(o, root)
        idx = (2 if a[1, 3] > 0 else 0) + (1 if a[0, 3] > 0 else 0)
        radius = float(o.get("wheel_radius", o.get("radius", 0.35)))
        specs.append((o, idx, radius))
    # Center velocity projected onto each car's forward direction. After release
    # get deltas from the four unconstrained wheel hinges instead.
    pos = path[:, :3].copy()
    last = None
    measured = json.loads((LOG / "contact-preliminary.json").read_text())
    spins = [0.0] * 4
    for i, p in enumerate(path):
        q = Quaternion(p[3:7])
        if last and q.dot(last) < 0:
            q.negate()
        last = q
        shift = 0.0018
        if car == "black" and p[-1] < 0:
            shift -= 0.105 * (-p[-1]) ** 4
        if car == "black" and i >= 200:
            # The solver uses a rectangular cabin. Match the rounded visible mesh
            # at the actual ground strikes and after it has come to rest.
            gap = measured[str(i)][car][0]
            strength = max(max(0, 1 - abs(i - center) / 5) for center in [243, 262])
            if i >= 308:
                strength = 1
            elif i >= 305:
                strength = (i - 305) / 3
            shift += (0.001 - gap) * strength
        root.location = (p[0], p[1], p[2] + shift)
        root.rotation_quaternion = q
        root.keyframe_insert("location", frame=i + 1)
        root.keyframe_insert("rotation_quaternion", frame=i + 1)
        for j, (o, k, radius) in enumerate(specs):
            if i > 0 and (car == "red" or TIMES[i - 1] < 0):
                spins[j] -= float(np.linalg.norm(pos[i] - pos[i - 1])) / radius
            elif i > 0:
                spins[j] += (
                    (p[12 + k] - path[i - 1, 12 + k])
                    * {"black": 0.39, "amber": 0.4, "silver": 0.34, "bus": 0.49}[car]
                    / radius
                )
            o.rotation_euler.x = spins[j]
            o.keyframe_insert("rotation_euler", index=0, frame=i + 1)


def lightcars(roots):
    for car, root in roots.items():
        w, l, h = SIZES[car]
        if car == "bus":
            continue
        for side in (-1, 1):
            light = street.point(
                "Glint " + car,
                (side * w * 0.346, l * 0.5 + 0.12, 0.48),
                11.0,
                (0.69, 0.82, 1.0),
                0.14,
            )
            light.parent = root
            light.visible_glossy = False
            stop = street.point(
                "Braking " + car,
                (side * w * 0.36, -l * 0.5 - 0.085, 0.63),
                3.0,
                (1.0, 0.018, 0.002),
                0.13,
            )
            stop.parent = root
            stop.visible_glossy = False
            for i in [0, 85, 98, 127, 140, 155, 171, 185, 197, 210, 310]:
                stop.data.energy = (
                    21.0
                    if (car == "black" and 98 <= i < 141)
                    or (car == "silver" and i < 146)
                    or (car == "amber" and 155 <= i < 197)
                    or (car == "red" and 85 <= i < 115)
                    else 1.1
                )
                stop.data.keyframe_insert("energy", frame=i + 1)


def extras(roots):
    # North and south queues stay clear of the impact zone. Stopping distances
    # affect the queue behind the pursuit, not the solver's four bodies.
    rng = random.Random(30)
    parked = [-102, -82, -65, -51, -19, -12, 6, 12, 24, 32, 68, 80, 106]
    # Re-use actual assets for passing traffic. Link rather than remesh each body.
    for i in range(30):
        lane = i // 15
        n = i % 15
        car = "silver" if (i % 3 != 1) else "black"
        col = rng.choice(
            [
                "6C756D",
                "315768",
                "C59A62",
                "CAC7BA",
                "284258",
                "677887",
                "6C4741",
                "294842",
                "D6D1BD",
            ]
        )
        root = copycar(roots[car], "Queue.%02d" % i, col)
        root.rotation_euler.z = pi
        x = -5.46 if lane == 0 else -1.76
        root.location.x = x + rng.uniform(-0.15, 0.15)
        offset = 6.72 * n + lane * 3 + rng.uniform(-0.45, 0.45)
        v = 9.1 + lane * 0.64
        root.location.z = 0.002
        # Leave an actual gap at the accident. Avoid putting an oncoming car
        # between a tracking camera and the hero at the selected crossing.
        ws = wheels(root)
        for frame in range(0, COUNT + 5, 5):
            t = TIMES[min(COUNT - 1, frame)]
            if n < 4 and lane == 0:
                y = -33 - 11 * (3 - n) - v * (t + 2.5) - 8 * lane
            else:
                h = min(1.65, max(0, t - 0.35))
                y = (
                    74
                    + offset
                    - (4 - lane * 4) * 6.72
                    - v * (min(t, 0.35) + h - h * h / 3.3)
                )
            root.location.y = y
            root.keyframe_insert("location", frame=frame + 1)
            for w in ws:
                w.rotation_euler.x = y / w.get("wheel_radius", 0.36)
                w.keyframe_insert("rotation_euler", index=0, frame=frame + 1)
    for lane in (0, 1):
        for i in range(8):
            c = "black" if (i + lane) % 3 == 0 else "silver"
            root = copycar(
                roots[c],
                "Approach.%d.%d" % (lane, i),
                rng.choice(["5D6166", "223143", "BE7234", "D3D5D6", "4F6B5D"]),
            )
            root.location.x = 1.79 + 3.6 * lane + rng.uniform(-0.13, 0.13)
            root.location.z = 0.002
            ws = wheels(root)
            for frame in range(0, COUNT + 4, 4):
                t = TIMES[min(COUNT - 1, frame)]
                stop = 4.14 + i * 0.21 + 0.18 * lane
                dt = max(0, stop - t)
                y = (
                    19.9
                    - 6.98 * i
                    - 2.35 * lane
                    - 2.68 * min(dt, 5.0) ** 2
                    - 26.8 * max(0, dt - 5.0)
                )
                root.location.y = y
                root.keyframe_insert("location", frame=frame + 1)
                for w in ws:
                    w.rotation_euler.x = -y / w.get("wheel_radius", 0.36)
                    w.keyframe_insert("rotation_euler", index=0, frame=frame + 1)
    for i, y in enumerate(parked):
        root = copycar(
            roots["black" if i % 3 == 0 else "silver"],
            "Idle.%02d" % i,
            rng.choice(["CFC7B9", "364854", "B39267", "326556", "43484F"]),
        )
        root.location = (-8.94, y, 0.001)
        root.rotation_euler.z = pi + 0.023 * sin(i)


def pieces():
    spec = json.loads((LOG / "debris.json").read_text())
    poses = np.load(OUT / "debris.npz")["trajectory"]
    rng = random.Random(43)
    colors = [
        street.mat(*p)
        for p in [
            ("Oxide", "1F2023", 0.24, 0.68),
            ("Nickel", "AEB7BE", 0.23, 0.93),
            ("Lens", "D12F0B", 0.18, 0.46, 0.45),
            ("Window", "77BFCD", 0.11, 0.81),
            ("PE", "0B1013", 0.53, 0.14),
        ]
    ]
    for i, s in enumerate(spec["specs"]):
        L = s["length"]
        batch = street.Batch()
        c = colors[s["kind"]]
        skew = rng.uniform(-0.32, 0.28)
        xy = [(-0.49, -0.18), (-0.23, 0.17), (0.49, 0.2), (0.42, -0.08), (skew, -0.19)]
        batch.v = [
            (x * L, y * L, z + L * (x * y) * 0.5)
            for z in (-0.004, 0.004)
            for x, y in xy
        ]
        for face in [(0, 1, 2, 3, 4), (9, 8, 7, 6, 5)] + [
            (j, (j + 1) % 5, 5 + (j + 1) % 5, 5 + j) for j in range(5)
        ]:
            batch.face(face, c)
        o = batch.finish("Shatter %03d" % i)
        o.rotation_mode = "QUATERNION"
        begin = int(np.searchsorted(TIMES, s["at"]))
        o.scale = (0.00001,) * 3
        o.keyframe_insert("scale", frame=begin)
        o.scale = (1.0,) * 3
        o.keyframe_insert("scale", frame=begin + 1)
        for f in range(begin, COUNT):
            if TIMES[f] > s["at"] + 2.6 and f % 4 and f != COUNT - 1:
                continue
            j = min(len(poses) - 1, max(math.ceil(s["at"] * 96), round(TIMES[f] * 96)))
            p = poses[j, i]
            assert p[2] < 16
            o.location = p[:3]
            o.rotation_quaternion = p[3:]
            o.keyframe_insert("location", frame=f + 1)
            o.keyframe_insert("rotation_quaternion", frame=f + 1)


def sparks():
    rng = random.Random(861)
    amber = street.mat("Hot metal", "FF791C", 0.3, 0.03, 24.0)
    gold = street.mat("Orange", "FFB248", 0.3, 0.04, 42.0)
    for index in (0, 2, 5, 7, 10):
        e = SIM["events"][index]
        for i in range(24 if index in (5, 10) else 14):
            b = street.Batch()
            b.tube(
                (0, 0, 0),
                (0, 0, rng.uniform(0.055, 0.225)),
                rng.uniform(0.002, 0.009),
                rng.choice([amber, gold]),
                4,
                r2=0.0015,
            )
            o = b.finish("Incandescent")
            o.rotation_mode = "QUATERNION"
            start = e["at"] + rng.uniform(0, 0.12)
            pos = Vector(e["point"])
            pos.z = max(0.045, pos.z)
            vel = Vector(
                (rng.uniform(-6.2, 5.1), rng.uniform(-4, 11), rng.uniform(1.05, 4.75))
            )
            born = int(np.searchsorted(TIMES, start))
            life = rng.uniform(0.16, 0.45)
            o.scale = (0.00001,) * 3
            o.keyframe_insert("scale", frame=born)
            for f in range(born, COUNT):
                dt = TIMES[f] - start
                o.location = pos + vel * dt + Vector((0, 0, -4.905 * dt**2))
                o.rotation_quaternion = (vel - Vector((0, 0, 9.81 * dt))).to_track_quat(
                    "Z", "Y"
                )
                scale = max(0.00001, 1 - dt / life)
                if o.location.z < 0.01:
                    scale = 0.00001
                o.scale = (scale,) * 3
                for prop in ("scale", "location", "rotation_quaternion"):
                    o.keyframe_insert(prop, frame=f + 1)
                if scale < 0.001:
                    break


def smoke():
    from incident import _volume_material

    m = _volume_material("Fracture / dust", (0.42, 0.445, 0.462, 1))
    for n in m.node_tree.nodes:
        if n.type == "MATH":
            n.inputs[1].default_value = 2.65
    rng = random.Random(441)
    for index in [0, 1, 2, 5, 7, 10]:
        e = SIM["events"][index]
        for i in range(4):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1)
            o = bpy.context.object
            o.name = "Mist cloud"
            o.data.materials.append(m)
            birth = e["at"] + i * 0.04
            a = np.array(e["point"])
            a[2] = max(0.16, a[2])
            rate = np.array(
                [rng.uniform(-2.8, 2.8), rng.uniform(0.7, 4.2), rng.uniform(0.4, 1.7)]
            )
            for age, r in [
                (0, 0.001),
                (0.12, 0.48),
                (0.45, 1.05),
                (0.84, 1.36),
                (1.32, 1.15),
                (1.98, 0.001),
            ]:
                frame = screen(birth + age) * 24 + 1
                o.location = a + rate * age**0.7
                o.scale = (r * 1.2, r * 1.05, r * 0.69)
                o.keyframe_insert("location", frame=frame)
                o.keyframe_insert("scale", frame=frame)


def rectify(roots):
    bus = roots["bus"]
    if (
        abs(bus.rotation_euler.z) > 0.1
        or bus.rotation_mode == "QUATERNION"
        or any(abs(v - 1) > 0.001 for v in bus.scale)
    ):
        bus.name = "Coach / adapted"
        r = bpy.data.objects.new("Drive.bus", None)
        bpy.context.collection.objects.link(r)
        bus.parent = r
        roots["bus"] = r
    bpy.context.view_layer.update()
    for car in ("black", "silver", "bus"):
        r = roots[car]
        for w in wheels(r):
            # Spin in a clean frame *outside* the non-uniform scale of the source.
            # A lateral roll must not alternate between the two ellipse radii.
            wm = w.matrix_world.copy()
            new = bpy.data.objects.new(car + " / contact wheel", None)
            bpy.context.collection.objects.link(new)
            new.parent = r
            ctr = wm.translation
            new.location = ctr
            new["wheel_radius"] = float(ctr.z)
            new["vehicle_wheel"] = True
            for key in ("vehicle_wheel", "wheel_radius"):
                if key in w:
                    del w[key]
            w.parent = new
            w.matrix_parent_inverse.identity()
            w.matrix_basis = wm
            w.location = (0, 0, 0)
            # Measure Y/Z tyre outside radii from actual vertices, not corners.
            points = []
            for item in [w, *w.children_recursive]:
                if item.type != "MESH":
                    continue
                raw = np.empty(len(item.data.vertices) * 3, "f")
                item.data.vertices.foreach_get("co", raw)
                a = np.array(item.matrix_world)
                points.append(
                    raw.reshape(-1, 3) @ a[:3, :3].T + a[:3, 3] - np.array(ctr)
                )
            pts = np.vstack(points)
            ry, rz = np.max(np.abs(pts[:, 1:]), axis=0)
            w.scale.y *= ctr.z / ry
            w.scale.z *= ctr.z / rz
            print("RADIUS", car, w.name, ry, rz, "radius", ctr.z)
    bpy.context.view_layer.update()


def world(probe):
    bpy.ops.wm.open_mainfile(
        filepath=str(BASE.parent / "2026-12-14-harbor-city/outputs/port.blend")
    )
    s = bpy.context.scene
    s.name = "Quayside • Breakaway"
    s.frame_set(1)
    s.timeline_markers.clear()
    roots = {"red": bpy.data.objects["Drive.red"]}
    kill = []
    for o in list(s.objects):
        if (
            o.type == "CAMERA"
            or o.name.startswith("Stop reflection")
            or (
                not o.parent
                and o != roots["red"]
                and o.name.startswith(("Drive.", "Park.", "__vehicle-template"))
            )
        ):
            kill.extend([o, *o.children_recursive])
    bpy.data.batch_remove(ids=set(kill))
    clean_tree(roots["red"])
    for m in bpy.data.materials:
        if m.node_tree and m.name.startswith("Drive.red"):
            m.node_tree.animation_data_clear()
            if m.name.endswith("taillight"):
                m.node_tree.nodes["Principled BSDF"].inputs[
                    "Emission Strength"
                ].default_value = 8
    bpy.context.view_layer.update()
    roots["amber"] = copycar(roots["red"], "Drive.amber", "F3A729")
    if probe:
        for c, k, col in [
            ("black", "suv", "181920"),
            ("silver", "sedan", "CCCCCD"),
            ("bus", "bus", "065258"),
        ]:
            roots[c] = vehicles.make(k, col, "Drive." + c, True)
    else:
        import motors, coach

        roots.update(
            black=motors.make("black"), silver=motors.make("silver"), bus=coach.make()
        )
        rectify(roots)
    bpy.context.view_layer.update()
    print(
        "PRODUCTION ASSETS",
        [(car, len(r.children_recursive)) for car, r in roots.items()],
        flush=True,
    )
    extras(roots)
    bpy.context.view_layer.update()
    if not probe:
        import finish_set

        finish_set.dress(roots)
        finish_set.cabin(roots)
        bpy.context.view_layer.update()
    effects = {}
    for n, car in enumerate(["red", *CARS]):
        r = roots[car]
        r["actor"] = car
        for o in r.children_recursive:
            o.pass_index = n + 1
        path = np.array([sample(car, t) for t in TIMES])
        if car != "red":
            effects[car] = morph(r, car, path)
        keybody(r, car, path)
    lightcars(roots)
    print("SHAPES", effects, flush=True)
    pieces()
    sparks()
    if not probe:
        smoke()
    rig(s)
    for action in bpy.data.actions:
        for fc in action.fcurves:
            for p in fc.keyframe_points:
                p.interpolation = "LINEAR"
    s.frame_end = COUNT
    s.frame_start = 1
    s.render.fps = 24
    s.render.resolution_x = 1280
    s.render.resolution_y = 576
    s.render.resolution_percentage = 100
    s.render.motion_blur_shutter = 0.4
    s.render.use_motion_blur = True
    s.cycles.samples = 5
    s.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.49
    s.view_settings.exposure = 0.95
    bpy.data.lights["Low sun"].energy = 1.3
    for l in bpy.data.lights:
        if l.name.startswith("Wharf lantern"):
            l.energy = 205
    s.camera = bpy.data.objects["CAM • Pier / avenue"]
    s.frame_set(1)
    s.render.filepath = "//rushes/take-"
    bpy.context.view_layer.update()
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.ops.file.pack_all()
    dest = TMP / "probe.blend" if probe else OUT / "breakaway.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True)
    return dict(
        probe=probe,
        blender=bpy.app.version_string,
        objects=len(s.objects),
        cameras=len(bpy.data.cameras),
        stats=s.statistics(bpy.context.view_layer),
        morphs=effects,
        output=str(dest),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe", action="store_true")
    a = parser.parse_args()
    t = time.monotonic()
    r = world(a.probe)
    r["seconds"] = time.monotonic() - t
    (LOG / ("probe.json" if a.probe else "build.json")).write_text(
        json.dumps(r, indent=2)
    )
    print(r)
