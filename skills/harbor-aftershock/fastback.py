"""Period steel fastback. Reuse the physics of the trailing coupe and refit visible contact."""

from core import CACHE, sha, PREV, read
from sequence import TIMES, sample
import bpy, numpy as np
import build, motors
from panel_check import triangles, measure


def install():
    source = CACHE / "muscle-car-import.glb"
    model = CACHE / "muscle-car.glb"
    motors._SPECS["amber"] = dict(
        name="donor",
        file=source,
        color=(0.63, 0.244, 0.012, 1),
        size=(2.14, 4.7, 1.31),
        source="https://tevy.dev/models/muscle-car/v1/lod0.glb",
        source_sha256=sha(model),
        source_triangles=54908,
    )
    actor = bpy.data.objects["Drive.amber"]
    old = next(o for o in actor.children if "asset" in o.name)
    bpy.data.batch_remove(ids={old, *old.children_recursive})
    donor = motors.make("amber")
    # Wheel axes are above the nonuniform importer transform.
    bpy.context.view_layer.update()
    for o in list(build.wheels(donor)):
        base = o.matrix_world.copy()
        pivot = bpy.data.objects.new("Sport / wheel", None)
        bpy.context.collection.objects.link(pivot)
        pivot.parent = donor
        pivot.location = base.translation
        pivot["wheel_radius"] = float(pivot.location.z)
        pivot["vehicle_wheel"] = True
        for k in ["vehicle_wheel", "wheel_radius"]:
            del o[k]
        o.parent = pivot
        o.matrix_parent_inverse.identity()
        o.matrix_basis = base
        o.location = (0, 0, 0)
        o.scale.y *= o.scale.z / o.scale.y
    bpy.context.view_layer.update()
    for o in list(donor.children):
        o.parent = actor
    bpy.data.objects.remove(donor, do_unlink=True)
    bpy.context.view_layer.update()
    path = np.array([sample("amber", t) for t in TIMES])
    for ob in actor.children_recursive:
        if ob.type != "MESH":
            continue
        ob.pass_index = 5
        for slot in ob.material_slots:
            if not slot.material:
                continue
            if "stripe" in slot.material.name.lower():
                b = slot.material.node_tree.nodes.get("Principled BSDF")
                if b:
                    b.inputs["Base Color"].default_value = (0.012, 0.015, 0.014, 1)
                    b.inputs["Roughness"].default_value = 0.34
    # Only imported vehicle parts receive the compression. Driver and spray unaffected.
    skip = [o for o in actor.children if o.name.startswith(("Spray", "Driver"))]
    for ob in skip:
        ob.parent = None
    bpy.context.view_layer.update()
    bend = build.morph(actor, "amber", path)
    for ob in skip:
        ob.parent = actor
    for wheel in build.wheels(actor):
        radius = wheel["wheel_radius"]
        spin = 0.0
        col = (2 if wheel.location.y > 0 else 0) + (1 if wheel.location.x > 0 else 0)
        for i, t in enumerate(TIMES):
            if i > 0:
                if TIMES[i - 1] < 0:
                    spin -= np.linalg.norm(path[i, :3] - path[i - 1, :3]) / radius
                else:
                    spin += (path[i, 12 + col] - path[i - 1, 12 + col]) * 0.4 / radius
            wheel.rotation_euler.x = spin
            wheel.keyframe_insert("rotation_euler", index=0, frame=i + 1)
        for fc in wheel.animation_data.action.fcurves:
            for pt in fc.keyframe_points:
                pt.interpolation = "LINEAR"
    return dict(source_sha256=sha(model), converted=sha(source), compression=bend)


def fit(scene):
    from longitudinal import translated

    actor = bpy.data.objects["Drive.amber"]
    black = bpy.data.objects["Drive.black"]
    axis = next(
        fc
        for fc in actor.animation_data.action.fcurves
        if fc.data_path == "location" and fc.array_index == 1
    )
    source = read(PREV / "logs/pickup.json")["shifts"]["Drive.amber"]["Y"]
    curve = {
        i: axis.evaluate(i + 1) - source["offset_m"][i - source["first"]]
        for i in range(181, 196)
    }
    for i, raw in curve.items():
        actor.location.y = raw
        actor.keyframe_insert("location", index=1, frame=i + 1)
    report = {}
    for i in range(186, 191):
        scene.frame_set(i + 1)
        g = bpy.context.evaluated_depsgraph_get()
        a = triangles(actor, g)
        b = triangles(black, g)
        lo, hi = -0.42, 0.60
        assert not measure(translated(a, lo), b) and measure(translated(a, hi), b), (
            i,
            lo,
            hi,
        )
        for _ in range(10):
            mid = (lo + hi) / 2
            if measure(translated(a, mid), b):
                hi = mid
            else:
                lo = mid
        report[i] = lo - 0.003
    for i in range(181, 186):
        report[i] = report[186] * (1 - np.cos(np.pi * (i - 180) / 6)) / 2
    for i in range(191, 196):
        report[i] = report[190] * (1 + np.cos(np.pi * (i - 190) / 6)) / 2
    for i, k in sorted(report.items()):
        actor.location.y = curve[i] + k
        actor.keyframe_insert("location", index=1, frame=i + 1)
    for p in axis.keyframe_points:
        p.interpolation = "LINEAR"
    scene.frame_set(1)
    return report
