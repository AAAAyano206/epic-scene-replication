"""Checkpointed OptiX renderer. One process must see exactly one GPU."""

import argparse, hashlib, json, sys, time
from pathlib import Path
import bpy


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


parser = argparse.ArgumentParser()
parser.add_argument("folder", type=Path)
parser.add_argument("--camera", choices=("main", "wheel", "structure", "overhead"), default="main")
parser.add_argument("--width", type=int, default=1920)
parser.add_argument("--samples", type=int, default=64)
parser.add_argument("--first", type=int, default=1)
parser.add_argument("--last", type=int, default=337)
parser.add_argument("--stride", type=int, default=1)
parser.add_argument("--shutter", type=float, default=0.42)
parser.add_argument("--resume", action="store_true")
a = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
s = bpy.context.scene
s.render.engine = "CYCLES"
s.camera = bpy.data.objects["CAM " + a.camera]
exec(compile(Path(__file__).with_name("wharf.py").read_text(), "wharf.py", "exec"), {})
response = {}
exec(compile(Path(__file__).with_name("response.py").read_text(), "response.py", "exec"), response)
if a.camera == "wheel":
    exec(compile(Path(__file__).with_name("axle.py").read_text(), "axle.py", "exec"), {})
s.render.resolution_x = a.width
s.render.resolution_y = round(a.width * 4 / 7)
s.render.resolution_percentage = 100
s.render.use_motion_blur = a.shutter > 0
s.render.motion_blur_shutter = a.shutter
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_depth = "16"
s.render.image_settings.color_mode = "RGB"
s.render.image_settings.compression = 7
s.render.use_persistent_data = True
s.cycles.device = "GPU"
s.cycles.samples = a.samples
s.cycles.use_adaptive_sampling = True
s.cycles.adaptive_threshold = 0.012
s.cycles.max_bounces = 8
s.cycles.diffuse_bounces = 3
s.cycles.glossy_bounces = 5
s.cycles.transmission_bounces = 8
s.cycles.transparent_max_bounces = 12
s.cycles.volume_bounces = 1
s.cycles.sample_clamp_indirect = 6
s.cycles.use_denoising = True
s.cycles.denoiser = "OPENIMAGEDENOISE"
s.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
s.cycles.use_denoising_gpu = True
s.cycles.use_animated_seed = True
p = bpy.context.preferences.addons["cycles"].preferences
p.compute_device_type = "OPTIX"
devices = p.get_devices_for_type("OPTIX")
for device in devices:
    device.use = device.type == "OPTIX"
usable = [device for device in devices if device.use]
if len(usable) != 1:
    raise RuntimeError(f"expected one visible OptiX GPU, got {usable}")
a.folder.mkdir(parents=True, exist_ok=True)
receipt = a.folder / f"receipt-{a.camera}-{a.first:04d}.jsonl"
scene_sha = sha(bpy.data.filepath)
prior = (
    {row["frame"]: row for row in map(json.loads, receipt.read_text().splitlines())}
    if a.resume and receipt.is_file()
    else {}
)
for frame in range(a.first, a.last + 1, a.stride):
    output = a.folder / f"{frame:04d}.png"
    row = {
        "frame": frame,
        "camera": a.camera,
        "width": a.width,
        "samples": a.samples,
        "shutter": a.shutter,
        "scene_sha256": scene_sha,
    }
    if (
        a.resume
        and frame in prior
        and output.is_file()
        and all(prior[frame].get(k) == v for k, v in row.items())
        and prior[frame].get("sha256") == sha(output)
    ):
        continue
    started = time.monotonic()
    s.frame_set(frame)
    response["ground"]()
    s.render.filepath = str(output.resolve())
    bpy.ops.render.render(write_still=True)
    row.update(seconds=round(time.monotonic() - started, 4), sha256=sha(output))
    with receipt.open("a") as stream:
        stream.write(json.dumps(row) + "\n")
    print("FRAME", frame, a.camera, row["seconds"], flush=True)
