from pathlib import Path

import bpy
import numpy as np

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.spz_import(
    filepath=str(
        next(Path(".runtime/atlas-jobs/windows-splat").glob("*.spz")).resolve()
    )
)
pc = bpy.context.scene.objects[0].data
attrs = []
for name, k, n in [
    ("position", "vector", 3),
    ("scale", "vector", 3),
    ("rotation", "value", 4),
    ("radiance:base", "vector", 4),
]:
    a = pc.attributes[name]
    data = np.empty((len(a.data), n), "f")
    a.data.foreach_get(k, data.ravel())
    attrs.append(data)
    print(name, np.percentile(data[::100], (1, 50, 99), axis=0))
np.column_stack(attrs).tofile(".runtime/atlas-splat/points.bin")
