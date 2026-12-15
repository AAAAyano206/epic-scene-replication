"""Blender -b tracking.blend -P render.py -- tag width samples first last stride."""

import hashlib
import json
import os
import sys
import time
from pathlib import Path

import bpy

s = bpy.context.scene
args = sys.argv[sys.argv.index("--") + 1 :]
folder = Path(args[0])
folder.mkdir(exist_ok=True, parents=True)
w, spp, first, last, stride = map(int, args[1:6])
p = bpy.context.preferences.addons["cycles"].preferences
p.compute_device_type = "OPTIX"
devices = p.get_devices_for_type("OPTIX")
for dev in devices:
    dev.use = dev.type == "OPTIX"
assert len([d for d in devices if d.use]) == 1, devices
s.cycles.device = "GPU"
s.render.resolution_x = w
s.render.resolution_y = w // 2
s.cycles.samples = spp
s.cycles.use_adaptive_sampling = False
s.cycles.use_denoising = True
s.cycles.denoiser = "OPENIMAGEDENOISE"
s.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
s.cycles.use_denoising_gpu = True
s.cycles.use_animated_seed = False
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_depth = "8"
s.render.use_persistent_data = True
if "SHUTTER" in os.environ:
    s.render.motion_blur_shutter = float(os.environ["SHUTTER"])
hashfile = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
sig = hashfile(bpy.data.filepath)
for f in range(first, last + 1, stride):
    start = time.monotonic()
    dest = (folder / f"{f:04}.png").resolve()
    s.frame_set(f + 1)
    s.render.filepath = str(dest)
    bpy.ops.render.render(write_still=True)
    info = dict(
        index=f,
        seconds=round(time.monotonic() - start, 4),
        width=w,
        spp=spp,
        sha256=hashfile(dest),
        scene=sig,
        shutter=s.render.motion_blur_shutter,
    )
    with (folder / f"receipt-{first}.jsonl").open("a") as fp:
        print(json.dumps(info), file=fp)
    print("REC", f, info["seconds"], flush=True)
