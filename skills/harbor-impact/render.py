"""Checkpointed Cycles frames. Render cut cameras with independent shutter keys."""

import sys, time, json, hashlib, argparse
from sequence import ROOT, LOG, OUT, COUNT, TMP, shots

sys.path.insert(1, str(ROOT / "skills/harbor-city"))
import bpy
import photography as photo


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


p = argparse.ArgumentParser()
p.add_argument("--probe", action="store_true")
p.add_argument("--pickup", action="store_true")
p.add_argument("--tag", default="take")
p.add_argument("--frames", nargs="+", type=int)
p.add_argument("--width", type=int, default=1280)
p.add_argument("--spp", type=int, default=7)
p.add_argument("--shutter", type=float, default=0.42)
p.add_argument("--resume", action="store_true")
p.add_argument("--start", default=0, type=int)
p.add_argument("--end", default=COUNT, type=int)
p.add_argument("--cpu", action="store_true")
a = p.parse_args()
src = TMP / "probe.blend" if a.probe else OUT / "breakaway.blend"
if a.pickup:
    src = OUT / "breakaway-final.blend"
    assert a.tag == "pickups"
    recipe = json.loads((LOG / "pickup.json").read_text())
    assert sha(src) == recipe["final"]
    if not a.frames:
        a.frames = recipe["rerender"]
    assert set(a.frames) <= set(recipe["rerender"])
sig = sha(src)
folder = OUT / a.tag
folder.mkdir(parents=True, exist_ok=True)
log = folder / "receipts.jsonl"
bpy.ops.wm.open_mainfile(filepath=str(src))
s = photo.prepare(a.width, a.spp, "CPU" if a.cpu else "GPU")
s.render.resolution_y = round(a.width * 0.225) * 2
s.frame_end = COUNT
s.cycles.max_bounces = 3
s.cycles.diffuse_bounces = 1
s.cycles.transmission_bounces = 3
s.cycles.glossy_bounces = 2
s.cycles.volume_bounces = 0
s.cycles.volume_step_rate = 2
s.cycles.use_denoising = True
s.cycles.sample_clamp_direct = 18
s.render.use_motion_blur = a.shutter > 0
s.render.motion_blur_shutter = a.shutter
s.render.use_persistent_data = True
s.render.image_settings.compression = 7
prior = (
    {e["frame"]: e for e in map(json.loads, log.read_text().splitlines())}
    if log.exists()
    else {}
)
for i in a.frames or range(a.start, a.end):
    name = next(n for n, f, l, *_ in shots() if f <= i < l)
    dest = folder / f"{i:04d}.png"
    row = dict(
        frame=i,
        camera=name,
        source_sha=sig,
        width=a.width,
        spp=a.spp,
        shutter=a.shutter,
    )
    if (
        a.resume
        and dest.exists()
        and i in prior
        and all(v == prior[i][k] for k, v in row.items())
        and sha(dest) == prior[i]["sha256"]
    ):
        continue
    t0 = time.monotonic()
    s.frame_set(i + 1)
    cam = bpy.data.objects["CAM • Pier / " + name]
    assert s.camera == cam, (i, name, s.camera.name)
    s.render.filepath = str(dest)
    bpy.ops.render.render(write_still=True)
    row.update(sha256=sha(dest), seconds=round(time.monotonic() - t0, 4))
    with log.open("a") as fp:
        print(json.dumps(row), file=fp)
    print("FRAME", i, name, row["seconds"], flush=True)
