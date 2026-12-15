"""Count one first-hit object ID per pixel for each extra. Geometry can occlude a projected centre."""

import argparse
import sys
import time
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harbor-city"))
import photography
import stage

p = argparse.ArgumentParser()
p.add_argument("--device", default="GPU")
p.add_argument("--samples", type=int, default=5)
args = p.parse_args()
base = stage.TRANSFER
target = base / "shots/promenade"
target.mkdir(parents=True, exist_ok=True)
out = []
for variant, frames in [("crowd-initial", [48]), ("promenade", [0, 48, 96, 143])]:
    source = base / "outputs" / (variant + ".blend")
    bpy.ops.wm.open_mainfile(filepath=str(source))
    s = photography.prepare(1440, args.samples, args.device)
    s.render.use_motion_blur = False
    s.cycles.max_bounces = 3
    s.cycles.diffuse_bounces = 1
    s.cycles.glossy_bounces = 2
    if args.device == "CPU":
        s.render.threads_mode = "FIXED"
        s.render.threads = 3
    groups = next(
        c
        for c in bpy.data.collections
        if c.name.startswith("TRANSFER") and len(c.objects) > 100
    )
    roots = [x for x in groups.objects if x.type == "EMPTY" and not x.parent]
    assert len(roots) == 110, len(roots)
    for obj in s.objects:
        obj.pass_index = 0
    for i, root in enumerate(sorted(roots, key=lambda x: x.name), start=1):
        for child in root.children_recursive:
            child.pass_index = i
    # Both scenes carry their own active camera.
    assert s.camera.name.startswith("CAM • crowd"), s.camera.name
    layer = bpy.context.view_layer
    layer.use_pass_object_index = True
    s.use_nodes = True
    nt = s.node_tree
    nt.nodes.clear()
    layer_node = nt.nodes.new("CompositorNodeRLayers")
    composite = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(layer_node.outputs["Image"], composite.inputs["Image"])
    mask = nt.nodes.new("CompositorNodeOutputFile")
    mask.format.file_format = "OPEN_EXR"
    mask.format.color_depth = "32"
    mask.base_path = str(base / "outputs/masks")
    mask.file_slots[0].path = variant + "-"
    nt.links.new(layer_node.outputs["IndexOB"], mask.inputs[0])
    for frame in frames:
        s.frame_set(frame + 1)
        path = target / (variant + "-%04d.png" % frame)
        s.render.filepath = str(path)
        start = time.monotonic()
        bpy.ops.render.render(write_still=True)
        cost = time.monotonic() - start
        img = bpy.data.images.load(
            str(Path(mask.base_path) / (variant + "-%04d.exr" % (frame + 1)))
        )
        arr = np.empty(img.size[0] * img.size[1] * img.channels, dtype="f")
        img.pixels.foreach_get(arr)
        counts = np.bincount(arr[:: img.channels].round().astype(int), minlength=111)[
            1:
        ]
        assert len(counts) == 110 and counts.max() > 10
        entry = dict(
            scene=variant,
            camera=s.camera.name,
            frame=frame,
            device=args.device,
            samples=args.samples,
            visible=int((counts > 0).sum()),
            at_least_50px=int((counts >= 50).sum()),
            pixels=counts.tolist(),
            sha256=stage.sha(path),
            source_hash=stage.sha(source),
            seconds=round(cost, 3),
        )
        out.append(entry)
        print(
            "CROWD",
            variant,
            frame,
            entry["visible"],
            entry["at_least_50px"],
            flush=True,
        )
        stage.writej(base / "logs/crowd-visibility.json", out)
