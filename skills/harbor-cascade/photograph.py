"""Local, recoverable Cycles passes. A frame is reusable only with a matching receipt."""

from reel import OUT, COUNT, sha, shot
import argparse, time, json, bpy
import photography


def render(a):
    src = OUT / (a.scene + ".blend")
    sig = sha(src)
    folder = OUT / a.tag
    folder.mkdir(exist_ok=True)
    log = folder / "receipts.jsonl"
    bpy.ops.wm.open_mainfile(filepath=str(src))
    s = photography.prepare(a.width, a.spp, "GPU")
    s.render.resolution_y = round(a.width * 0.225) * 2
    s.frame_end = COUNT
    s.cycles.max_bounces = 3
    s.cycles.diffuse_bounces = 1
    s.cycles.transmission_bounces = 3
    s.cycles.glossy_bounces = 2
    s.cycles.volume_bounces = 0
    s.cycles.volume_step_rate = 2
    s.cycles.use_denoising = True
    s.cycles.sample_clamp_direct = 20
    s.render.use_motion_blur = True
    s.render.motion_blur_shutter = a.shutter
    s.render.use_persistent_data = True
    s.render.image_settings.compression = 5
    s.render.image_settings.color_depth = "8"
    s.view_settings.look = "AgX - Medium High Contrast"
    prior = (
        {r["frame"]: r for r in map(json.loads, log.read_text().splitlines())}
        if log.exists()
        else {}
    )
    for i in a.frames or range(a.start, a.end):
        name = shot(i)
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
            dest.exists()
            and i in prior
            and all(v == prior[i][k] for k, v in row.items())
            and sha(dest) == prior[i]["sha256"]
        ):
            continue
        start = time.monotonic()
        s.frame_set(i + 1)
        assert s.camera.name == "CAM / Cascade / " + name, (i, s.camera.name, name)
        s.render.filepath = str(dest)
        bpy.ops.render.render(write_still=True)
        row.update(sha256=sha(dest), seconds=round(time.monotonic() - start, 4))
        with log.open("a") as f:
            print(json.dumps(row), file=f)
        print("FRAME", i, name, row["seconds"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--scene", default="cascade")
    p.add_argument("--tag", default="picture")
    p.add_argument("--frames", type=int, nargs="+")
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--end", type=int, default=COUNT)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--spp", type=int, default=6)
    p.add_argument("--shutter", type=float, default=0.385)
    render(p.parse_args())
