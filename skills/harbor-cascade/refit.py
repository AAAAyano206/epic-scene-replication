"""Correct loaded rear assemblies and fit wet-weather storefronts on the full take."""

from reel import CONTROL, Take, sha, read, write, LOG, OUT
import bpy, numpy as np, time, random
import build
from street import Batch
from coachwork import solid, glazing, shader


def retract(s, take):
    counts = {}
    for k in ("amber", "a1", "b1", "b0"):
        if k == CONTROL:
            continue
        r = s.objects["Drive." + k]
        wheels = {ob for w in build.wheels(r) for ob in [w, *w.children_recursive]}
        path = take.paths[k]
        # Only move material behind the rear seat. Use the permanent
        # aft slider travel of this body from the joint solve.
        limit = 0.46 if k == "amber" else 0.54
        travel = np.maximum.accumulate(np.clip(path[:, 11], 0, limit))
        travel = np.clip((travel - 0.022) / (limit - 0.022), 0, 1)
        start = int(np.argmax(travel > 0.005))
        counts[k] = [start, 0]
        for o in r.children_recursive:
            if o.type != "MESH" or o in wheels:
                continue
            if k != "amber" and not any(
                t in o.name
                for t in [
                    "exhaust",
                    "interior",
                    "mount",
                    "undertray",
                    "underbody",
                    "chassis",
                ]
            ):
                continue
            mat = build.local(o, r)
            p = np.empty((len(o.data.vertices), 3), dtype="f")
            o.data.vertices.foreach_get("co", p.ravel())
            x, y, z = (p @ mat[:3, :3].T + mat[:3, 3]).T
            if y.min() > -1.26:
                continue
            if o.data.users > 1:
                o.data = o.data.copy()
            if not o.data.shape_keys:
                o.shape_key_add(name="Undamaged", from_mix=False)
            if k == "amber":
                zone = np.clip((-y - 1.05) / 1.30, 0, 1)
                # The bonnet is already crushed. The fastback hits the SUV
                # tail first while reversing, driving the left rail in deeper.
                dy = zone * (0.59 + 0.12 * np.clip(-x, -1, 1))
                side = np.clip((-x - 0.36) / 0.59, 0, 1) * np.clip(
                    (-y + 0.24) / 1.69, 0, 1
                )
                dx = side * 0.185 - 0.125 * np.clip((x - 0.54) / 0.41, 0, 1) * zone
                ridge = np.maximum(0, 1 - np.abs(y + 1.84 - 0.12 * x) / 0.26)
                dz = (0.21 * ridge - 0.054 * zone) * np.clip((z - 0.42) / 0.36, 0, 1)
            else:
                zone = np.clip((-y - 1.11) / 1.18, 0, 1)
                dy = zone * 0.66
                dz = -zone * 0.075
                dx = zone * (-0.041 * x)
            d = np.stack((dx, dy, dz), axis=1)
            target = p + d @ np.linalg.inv(mat[:3, :3]).T
            key = o.shape_key_add(name="Aft / loaded assembly", from_mix=False)
            key.data.foreach_set("co", target.astype("f").ravel())
            for i in range(start - 1, len(travel)):
                if (
                    i > start
                    and abs(travel[i] - travel[i - 1]) < 1e-5
                    and (i == len(travel) - 1 or abs(travel[i + 1] - travel[i]) < 1e-5)
                ):
                    continue
                key.value = travel[i]
                key.keyframe_insert("value", frame=i + 1)
            for fc in key.id_data.animation_data.action.fcurves:
                if "Aft / loaded assembly" in fc.data_path:
                    for pt in fc.keyframe_points:
                        pt.interpolation = "LINEAR"
            counts[k][1] += 1
    return counts


def dress(s):
    rng = random.Random(93343)
    # Multiple layers of merchandise behind a reflective display pane.
    glass = solid("Boutique window", (0.036, 0.047, 0.059), 0.135, 0.36, 0.85)
    glazing(glass, (0.72, 0.769, 0.813), 0.065)
    oak = solid("Oak shelves", (0.089, 0.043, 0.025), 0.46)
    iron = solid("Satin bronze", (0.169, 0.125, 0.071), 0.35, 0.7)
    trim = solid("Window trim", (0.013, 0.022, 0.023), 0.34, 0.54)
    bronze = solid("Proscenium", (0.27, 0.16, 0.068), 0.3, 0.67)
    lamp = solid("Cabinet light", (1, 0.43, 0.13), 0.23, 0.04, 0.38, 6.7)
    books = [
        solid("Binding %d" % i, c, 0.53, 0.04, 0.04, 0.13)
        for i, c in enumerate(
            [
                (0.271, 0.107, 0.037),
                (0.106, 0.12, 0.137),
                (0.58, 0.455, 0.289),
                (0.211, 0.042, 0.032),
                (0.056, 0.156, 0.134),
                (0.183, 0.169, 0.137),
            ]
        )
    ]
    g = Batch()
    num = 0
    for side in (-1, 1):
        for start, end in [(-111, -48), (-24.5, 42.5), (62, 113)]:
            count = round((end - start) / 8.2)
            length = (end - start) / count
            for j in range(count):
                y = start + (j + 0.5) * length
                if y < -75 or y > 99:
                    continue
                for edge in (-1, 1):
                    if rng.random() < 0.3:
                        continue
                    mid = y + edge * length * 0.298
                    w = length * 0.234
                    # Fit books, wines and framed prints to this specific bay.
                    g.box((side * 14.356, mid, 1.701), (0.097, w, 2.29), oak)
                    for a in (-1, 1):
                        g.box(
                            (side * 14.11, mid + a * w * 0.5, 1.681),
                            (0.43, 0.067, 2.44),
                            trim,
                        )
                    g.box((side * 14.115, mid, 2.88), (0.54, w + 0.16, 0.14), trim)
                    g.box((side * 14.012, mid, 2.797), (0.036, w * 0.91, 0.029), lamp)
                    for level in range(4):
                        z = 0.691 + level * 0.51
                        g.box((side * 14.132, mid, z), (0.395, w, 0.043), oak)
                        g.box(
                            (side * 13.927, mid, z + 0.005), (0.019, w, 0.016), bronze
                        )
                        n = rng.randint(4, 10)
                        u = mid - w * 0.437
                        for h in range(n):
                            span = rng.uniform(0.062, 0.152)
                            height = rng.uniform(0.207, 0.396)
                            if u + span > mid + w * 0.44:
                                break
                            m = rng.choice(books)
                            if j % 3 == 0:
                                g.tube(
                                    (side * 14.09, u, z + 0.03),
                                    (side * 14.09, u, z + 0.241),
                                    0.052,
                                    m,
                                    7,
                                )
                                g.tube(
                                    (side * 14.09, u, z + 0.235),
                                    (side * 14.09, u, z + 0.315),
                                    0.044,
                                    m,
                                    7,
                                    0.021,
                                )
                                g.tube(
                                    (side * 14.09, u, z + 0.31),
                                    (side * 14.09, u, z + 0.404),
                                    0.019,
                                    iron,
                                    7,
                                )
                                u += 0.17
                            else:
                                g.box(
                                    (
                                        side * 14.087,
                                        u + span / 2,
                                        z + 0.022 + height / 2,
                                    ),
                                    (0.19, span - 0.005, height),
                                    m,
                                )
                                if h % 2 == 1:
                                    g.box(
                                        (side * 13.988, u + span / 2, z + height * 0.8),
                                        (0.007, span * 0.65, 0.019),
                                        iron,
                                    )
                                u += span
                    g.box((side * 13.873, mid, 1.718), (0.012, w, 2.17), glass)
                    g.box((side * 13.856, mid, 1.718), (0.061, 0.047, 2.24), trim)
                    num += 1
    g.finish("Vitrine / bottles and book bindings")
    # Fresnel reflection should show the opposite facade through highlights.
    for m in bpy.data.materials:
        if m.name.endswith("avenue / glass-warm"):
            b = shader(m)[1]
            b.inputs["Base Color"].default_value = (0.036, 0.046, 0.054, 1)
            b.inputs["Emission Strength"].default_value = 0.053
            b.inputs["Metallic"].default_value = 0.76
    return num


def final():
    t = time.monotonic()
    name = "control" if CONTROL else "cascade"
    lock = "control-locked" if CONTROL else "locked"
    src = OUT / (name + ".blend")
    dst = OUT / (lock + ".blend")
    assert sha(src) == read(LOG / (name + ".json"))["sha"]
    bpy.ops.wm.open_mainfile(filepath=str(src))
    s = bpy.context.scene
    s.frame_set(1)
    report = dict(parent=sha(src), aft=retract(s, Take()), displays=dress(s))
    import lenses

    s.timeline_markers.clear()
    bpy.data.batch_remove(
        ids={
            ob
            for ob in s.objects
            if ob.type == "CAMERA" and ob.name.startswith("CAM / Cascade / ")
        }
    )
    lenses.cameras(s, Take())
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    s.frame_set(1)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(dst), compress=True)
    report.update(
        sha=sha(dst),
        stats=s.statistics(bpy.context.view_layer),
        seconds=time.monotonic() - t,
        external=bpy.utils.blend_paths(absolute=True, packed=False),
    )
    write(LOG / (lock + ".json"), report)
    print(report, flush=True)


if __name__ == "__main__":
    final()
