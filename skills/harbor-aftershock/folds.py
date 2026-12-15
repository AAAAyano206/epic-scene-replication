"""Retain contact shortening, use oblique hinge lines instead of periodic corrugation."""

import numpy as np
import build, bpy


def hinge(q, width):
    return np.maximum(0, 1 - np.abs(q) / width)


def reshape():
    # Shape key values and longitudinal closing distance come from the original
    # damage tracks. The front panel kinks up and the bumper tucks beneath it.
    results = {}
    for name in ("silver", "black", "amber"):
        root = bpy.data.objects["Drive." + name]
        total = 0
        for obj in root.children_recursive:
            if obj.type != "MESH" or not obj.data.shape_keys:
                continue
            keys = obj.data.shape_keys.key_blocks
            n = len(obj.data.vertices)
            mat = build.local(obj, root)
            base = np.empty((n, 3), dtype="f")
            keys[0].data.foreach_get("co", base.ravel())
            x, y, z = (base @ mat[:3, :3].T + mat[:3, 3]).T
            for key in keys:
                if key.name not in ("Plastic / bonnet", "Plastic / boot"):
                    continue
                front = key.name.endswith("bonnet")
                side = 1 if front else -1
                d = build.SIZES[name][1] * 0.5 - y * side
                damaged = np.empty_like(base)
                key.data.foreach_get("co", damaged.ravel())
                delta = (damaged - base) @ mat[:3, :3].T
                closing = np.abs(delta[:, 1])
                hood = np.clip((z - (0.56 if name != "black" else 0.66)) / 0.25, 0, 1)
                # Ridge sweeps diagonally away from the struck corner.
                pivot = (
                    (0.54 if front else 0.39)
                    + (0.16 if front else -0.13) * x
                    + 0.063 * np.abs(x + 0.42)
                )
                ridge = hinge(d - pivot, 0.31)
                fold = hinge(d - pivot - 0.27, 0.129)
                lip = hinge(d - 0.15 + 0.08 * x, 0.19)
                rim = np.clip((np.abs(x) - 0.64) / 0.23, 0, 1)
                raised = (
                    0.71 * ridge - 0.16 * fold + 0.092 * lip + 0.10 - 0.073 * x * side
                ) * (1 - 0.36 * rim)
                height = closing * (raised * hood - (1 - hood) * (0.085 + 0.08 * lip))
                delta[:, 2] = height * 0.68 + 0.32 * delta[:, 2]
                delta[:, 0] = 0.40 * delta[:, 0] + 0.60 * closing * (
                    0.104 * np.sign(x) + 0.14 * ridge * rim
                )
                target = base + delta @ np.linalg.inv(mat[:3, :3]).T
                key.data.foreach_set("co", target.astype("f").ravel())
                total += int(np.sum(closing > 0.005))
        results[name] = total
    bpy.context.view_layer.update()
    return results
