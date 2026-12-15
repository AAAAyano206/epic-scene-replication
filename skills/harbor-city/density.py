"""Use Cycles' first-hit object pass to separate scene count from image visibility."""

import math
import time

import bpy
import numpy as np
import photography
import stage

d = stage.TRANSFER
src = d / "outputs/density.blend"
bpy.ops.wm.open_mainfile(filepath=str(src))
s = photography.prepare(1600, 5)
s.render.use_motion_blur = False
s.cycles.max_bounces = 2
s.cycles.diffuse_bounces = 1
s.frame_set(49)
photography.weather("day")
actors = {ob["actor"]: ob for ob in s.objects if ob.get("actor")}
assert len(actors) == 120
mask_dir = d / "outputs/masks"
mask_dir.mkdir(parents=True, exist_ok=True)
s.use_nodes = True
layer = bpy.context.view_layer
layer.use_pass_object_index = True
nt = s.node_tree
nt.nodes.clear()
inputs = nt.nodes.new("CompositorNodeRLayers")
composite = nt.nodes.new("CompositorNodeComposite")
nt.links.new(inputs.outputs["Image"], composite.inputs["Image"])
mask = nt.nodes.new("CompositorNodeOutputFile")
mask.format.file_format = "OPEN_EXR"
mask.format.color_depth = "32"
mask.base_path = str(mask_dir)
nt.links.new(inputs.outputs["IndexOB"], mask.inputs[0])
cam = photography.camera("Census", (0, 0, 193), (0, 0, 0), 20)
cam.rotation_euler = (0, 0, math.pi / 2)
names = [v["id"] for v in stage.traffic_for(s, 0)]
out = []
for n, kind in [
    (20, "overhead"),
    (50, "overhead"),
    (100, "overhead"),
    (120, "overhead"),
    (120, "follow"),
]:
    for idx, name in enumerate(names):
        for ob in actors[name].children_recursive:
            ob.hide_render = idx >= n
    stem = f"{kind}-{n}"
    s.camera = cam if kind == "overhead" else bpy.data.objects["CAM • follow"]
    path = d / "shots" / (stem + ".png")
    mask.file_slots[0].path = stem + "-"
    s.render.filepath = str(path)
    start = time.monotonic()
    bpy.ops.render.render(write_still=True)
    cost = time.monotonic() - start
    img = bpy.data.images.load(str(mask_dir / (stem + "-0049.exr")))
    arr = np.empty(img.size[0] * img.size[1] * img.channels, dtype="f")
    img.pixels.foreach_get(arr)
    counts = np.bincount(arr[:: img.channels].round().astype(int), minlength=121)
    assert len(counts) == 121 and not counts[n + 1 :].any()
    pixels = {name: int(counts[j + 1]) for j, name in enumerate(names[:n])}
    assert max(pixels.values()) > 10
    record = dict(
        camera=kind,
        cars=n,
        sample=48,
        exposed=sum(p > 0 for p in pixels.values()),
        over_100px=sum(p >= 100 for p in pixels.values()),
        pixels=pixels,
        seconds=round(cost, 4),
        image_sha256=stage.sha(path),
        blend_sha256=stage.sha(src),
    )
    out.append(record)
    print("COUNT", stem, record["exposed"], record["over_100px"], flush=True)
    stage.writej(d / "logs/visibility.json", out)
