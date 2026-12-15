"""Direct staging and checkpointed shot rendering from the previous locked crash take."""

from core import CACHE, OUT, LOG, SOURCE, write, sha
from sequence import COUNT, shots
import argparse, bpy, time, json, math
import photography
import coachwork


def light(s, mode):
    n = s.world.node_tree.nodes
    hdr = CACHE / (mode + ".hdr")
    n["Sky globe"].image = bpy.data.images.load(str(hdr), check_existing=True)
    n["Sky rotation"].inputs["Rotation"].default_value[2] = math.radians(93)
    n["Background"].inputs["Strength"].default_value = 0.51
    sun = bpy.data.lights["Low sun"]
    sun.energy = 0.85
    sun.angle = math.radians(7.5)
    sun.color = (1, 0.795, 0.635)
    bpy.data.objects["Low sun"].rotation_euler = (
        math.radians(52),
        math.radians(-21),
        math.radians(3),
    )
    for l in bpy.data.lights:
        if "reflected skylight" in l.name:
            l.animation_data_clear()
            l.energy = 68 if "black" in l.name else 22
            l.size_y = 0.52
        if l.name.startswith("Glint red"):
            l.energy = 26
    s.view_settings.exposure = 0.45
    return dict(hdri=hdr.name, sha=sha(hdr), exposure=s.view_settings.exposure)


def lens(s):
    for ob in [x for x in s.objects if x.type == "CAMERA"]:
        name = ob.name.split(" / ")[-1]
        cam = ob.data
        cam.dof.aperture_blades = 9
        cam.dof.aperture_ratio = 1.35
        if name in [
            "lead",
            "hunt",
            "escape",
            "shunt",
            "bounce",
            "crush",
            "slide",
            "pivot",
            "roof",
        ]:
            cam.dof.aperture_fstop = 2.35
        if name in ["lead", "hunt", "escape"]:
            cam.lens *= 1.07
        if name == "avenue":
            cam.lens = 32
    s.render.motion_blur_shutter = 0.385


def build(a):
    assert (
        sha(SOURCE)
        == "16be5982aeaacd080be82095105351b2e9cbc821831162d6ced1ac81e6a40767"
    )
    start = time.monotonic()
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    s = bpy.context.scene
    s.frame_set(1)
    s.name = "Aftershock • Pier 7"
    summary = dict(source=sha(SOURCE), blender=bpy.app.version_string)
    summary["light"] = light(s, a.sky)
    import fastback

    summary["fastback"] = fastback.install()
    summary["lead"] = coachwork.finish()
    import folds

    summary["folds"] = folds.reshape()
    summary["fastback"]["fit"] = fastback.fit(s)
    lens(s)
    bpy.context.view_layer.update()
    import importlib.util
    from pathlib import Path

    for module in a.modules:
        print("Invoking", module, flush=True)
        s.frame_set(1)
        spec = importlib.util.spec_from_file_location(
            "aftershock_" + module, Path(__file__).with_name(module + ".py")
        )
        layer = importlib.util.module_from_spec(spec)
        import sys

        sys.modules[spec.name] = layer
        spec.loader.exec_module(layer)
        summary[module] = layer.apply(s)
        bpy.context.view_layer.update()
    s.frame_set(1)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    s.render.resolution_x = 1440
    s.render.resolution_y = 648
    s.cycles.samples = 10
    s.render.filepath = "//aftershock/"
    bpy.ops.file.pack_all()
    src = OUT / (a.build + ".blend")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(src), compress=True)
    summary.update(
        seconds=time.monotonic() - start,
        stats=s.statistics(bpy.context.view_layer),
        external=bpy.utils.blend_paths(absolute=True, packed=False),
        sha=sha(src),
        objects=len(s.objects),
    )
    write(LOG / (a.build + ".json"), summary)
    print("Built", src, summary["stats"], flush=True)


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
    s.cycles.sample_clamp_direct = 18
    s.render.use_motion_blur = True
    s.render.motion_blur_shutter = a.shutter
    s.render.use_persistent_data = True
    s.render.image_settings.compression = 5
    s.render.image_settings.color_depth = "8"
    s.view_settings.look = "AgX - Medium High Contrast"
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
            dest.exists()
            and i in prior
            and all(v == prior[i][k] for k, v in row.items())
            and sha(dest) == prior[i]["sha256"]
        ):
            continue
        start = time.monotonic()
        s.frame_set(i + 1)
        assert s.camera.name == "CAM • Pier / " + name, (i, s.camera.name)
        s.render.filepath = str(dest)
        bpy.ops.render.render(write_still=True)
        row.update(sha256=sha(dest), seconds=round(time.monotonic() - start, 4))
        with log.open("a") as fp:
            print(json.dumps(row), file=fp)
        print("FRAME", i, name, row["seconds"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--build")
    p.add_argument("--sky", default="urban_street_03")
    p.add_argument("--modules", nargs="*", default=[])
    p.add_argument("--scene", default="aftershock")
    p.add_argument("--tag", default="picture")
    p.add_argument("--frames", type=int, nargs="+")
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--end", type=int, default=COUNT)
    p.add_argument("--spp", type=int, default=9)
    p.add_argument("--width", type=int, default=1440)
    p.add_argument("--shutter", type=float, default=0.385)
    a = p.parse_args()
    if a.build:
        build(a)
    else:
        render(a)
