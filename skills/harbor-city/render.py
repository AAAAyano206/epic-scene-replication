"""Sequential Cycles renderer. One process for all frames, checkpointed by output name."""

import argparse
import json
import time
from pathlib import Path

import bpy
import stage
from stage import photo

VIEWS = {
    "skyline": ("day", 48),
    "street": ("day", 48),
    "low": ("wet", 48),
    "detail": ("wet", 48),
    "rain": ("wet", 48),
    "night": ("night", 48),
    "reverse": ("wet", 48),
    "wide": ("wet", 48),
    "count": ("day", 48),
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("blend", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--views", nargs="+", default=[])
    p.add_argument("--frames", nargs="+", type=int, default=[])
    p.add_argument("--width", type=int, default=960)
    p.add_argument("--camera", default="follow")
    p.add_argument("--weather", default="wet")
    p.add_argument("--samples", type=int, default=6)
    p.add_argument("--device", default="GPU")
    p.add_argument(
        "--repaint", help="One actor_id=RRGGBB, for example f-left--01=D1A33D"
    )
    p.add_argument("--clay", action="store_true")
    p.add_argument("--shutter", type=float, default=0.34)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--video", action="store_true")
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--end", type=int, default=144)
    a = p.parse_args()
    a.dest = a.dest.absolute()
    a.dest.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(a.blend.resolve()))
    s = photo.prepare(a.width, a.samples, a.device)
    s.render.use_motion_blur = a.shutter > 0
    s.render.motion_blur_shutter = a.shutter
    if a.video:
        s.cycles.max_bounces = 3
        s.cycles.glossy_bounces = 2
        s.cycles.diffuse_bounces = 1
    if a.repaint:
        actor, hexcolor = a.repaint.split("=")
        import street

        material = bpy.data.materials["Drive." + actor + ".paint"]
        material.node_tree.nodes["Principled BSDF"].inputs[
            "Base Color"
        ].default_value = street.rgb(hexcolor)
    if a.clay:
        import street

        bpy.context.view_layer.material_override = street.mat("Matte study", "A9A8A5")
    if a.views:
        jobs = [(name + ".png", name, *VIEWS[name]) for name in a.views]
    else:
        inds = a.frames or range(a.start, a.end)
        jobs = [("%04d.png" % i, a.camera, a.weather, i) for i in inds]
    if a.video and not a.views and a.camera in VIEWS:
        # Animate the camera too, otherwise motion blur smears the hero instead of the road.
        stage.motion_camera(s, a.camera)
    signature = stage.sha(a.blend)
    index_file = a.dest / "receipts.jsonl"
    previous = (
        {
            entry["name"]: entry
            for entry in map(json.loads, index_file.read_text().splitlines())
        }
        if index_file.is_file()
        else {}
    )
    for fname, style, mode, index in jobs:
        output = a.dest / fname
        if a.resume and output.is_file() and fname in previous:
            old = previous[fname]
            if (
                old["blend_sha256"] == signature
                and old["sha256"] == stage.sha(output)
                and old["width"] == a.width
                and old["samples"] == a.samples
                and old["weather"] == mode
                and old["camera"] == style
                and old["shutter"] == a.shutter
                and old.get("repaint") == a.repaint
                and old.get("clay", False) == a.clay
                and old.get("video", True) == a.video
            ):
                continue
        if s["weather"] != mode:
            photo.weather(mode)
        s.frame_set(index + 1)
        if style in VIEWS and not a.video:
            stage.set_cam(s, style, index / 24)
        else:
            s.camera = bpy.data.objects["CAM • " + style]
        s.render.filepath = str(output)
        t = time.monotonic()
        bpy.ops.render.render(write_still=True)
        entry = dict(
            name=fname,
            frame_from_0=index,
            camera=style,
            weather=mode,
            location=list(s.camera.location),
            matrix=[list(row) for row in s.camera.matrix_world],
            lens_mm=s.camera.data.lens,
            seconds=round(time.monotonic() - t, 4),
            engine=s.render.engine,
            device=s.cycles.device,
            width=s.render.resolution_x,
            height=s.render.resolution_y,
            samples=s.cycles.samples,
            clay=a.clay,
            video=a.video,
            repaint=a.repaint,
            shutter=a.shutter,
            sha256=stage.sha(output),
            blend_sha256=signature,
        )
        with (a.dest / "receipts.jsonl").open("a") as stream:
            print(json.dumps(entry), file=stream)
        print("DELIVERED", fname, entry["seconds"], flush=True)


if __name__ == "__main__":
    main()
