"""Compress two decorative parts at visible contact, preserving the solver and lens keys."""

from core import LOG, OUT, read, sha, write
import bpy
from mathutils import Vector
from panel_check import measure, triangles


def key(ob, path, idx, events):
    for f, value in events:
        getattr(ob, path)[idx] = value
        ob.keyframe_insert(path, index=idx, frame=f + 1)
    for fc in ob.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"


def patch():
    out = {}
    for source, name, a, b in [
        ("aftershock", "plate-fix", 135, 150),
        ("corner", "sill-fix", 185, 195),
    ]:
        path = OUT / (source + ".blend")
        parent = sha(path)
        assert parent == read(LOG / (source + ".json"))["sha"]
        bpy.ops.wm.open_mainfile(filepath=str(path))
        s = bpy.context.scene
        s.frame_set(1)
        if name == "plate-fix":
            mount = bpy.data.objects["Pressed number plate"].parent
            assert mount.parent.name == "Grille / bi-xenon reflectors"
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
            root = bpy.data.objects["Drive.silver"]
            bay = bpy.data.objects["Drive.silver.bays"]
            local = (
                root.matrix_world.inverted()
                @ bay.parent.matrix_world
                @ bay.matrix_parent_inverse
            )
            step = local.to_3x3().inverted() @ Vector((0, 0.021, 0))
            for j, v in enumerate(step):
                x = bay.location[j]
                key(
                    bay,
                    "location",
                    j,
                    [(0, x), (136, x), (138, x + v), (143, x + v), (146, x)],
                )
            for obj in root.children_recursive:
                if obj.name.startswith("Damage / silver front lamp cavity"):
                    key(
                        obj,
                        "location",
                        1,
                        [(144, 0.42), (145, 0.304), (147, 0.202), (149, 0.0)],
                    )
            others = "silver"
        else:
            rail = bpy.data.objects["Sill / polished rub strip"]
            key(
                rail,
                "scale",
                0,
                [
                    (0, 1),
                    (185, 1),
                    (186, 0.975),
                    (187, 0.95),
                    (188, 0.899),
                    (190, 0.895),
                    (192, 0.94),
                    (194, 1),
                ],
            )
            others = "amber"
        # Recheck the full correction span, including the two neighboring frames.
        hits = {}
        for i in range(a - 1, b + 1):
            s.frame_set(i + 1)
            g = bpy.context.evaluated_depsgraph_get()
            issue = measure(
                triangles(bpy.data.objects["Drive.black"], g),
                triangles(bpy.data.objects["Drive." + others], g),
            )
            if issue:
                hits[str(i) + "/black"] = issue
            if others == "silver":
                front = measure(
                    triangles(bpy.data.objects["Drive.silver"], g),
                    triangles(bpy.data.objects["Drive.bus"], g),
                )
                if front:
                    hits[str(i) + "/bus"] = front
        s.frame_set(1)
        target = OUT / (name + ".blend")
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
        out[name] = dict(
            source=source,
            source_sha=parent,
            sha=sha(target),
            frames=list(range(a, b)),
            intersections=hits,
            external=bpy.utils.blend_paths(absolute=True, packed=False),
        )
        print(name, hits, flush=True)
    write(LOG / "press.json", out)


if __name__ == "__main__":
    patch()
