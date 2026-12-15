"""Conform the approved cuts to one editable, packed Blender camera timeline."""

from reel import OUT, LOG, sha, read, write, COUNT, shot
import bpy
import numpy as np
import photography

PREFIX = "CAM / Cascade / "
CONTROL_FRAMES = (*range(393, 422), 460)


def view(cam):
    optical = cam.data
    return np.array(
        [
            *[v for row in cam.matrix_world for v in row],
            optical.lens,
            optical.sensor_width,
            optical.dof.focus_distance,
            optical.dof.aperture_fstop,
            optical.dof.aperture_ratio,
            optical.clip_start,
            optical.clip_end,
            optical.shift_x,
            optical.shift_y,
        ],
        dtype=np.float64,
    )


def open_scene(name):
    p = OUT / (name + ".blend")
    assert sha(p) == read(LOG / (name + ".json"))["sha"]
    bpy.ops.wm.open_mainfile(filepath=str(p))
    return bpy.context.scene


def evaluation(s, frames):
    result = {}
    for i in frames:
        s.frame_set(i + 1)
        assert s.camera.name == PREFIX + shot(i)
        result[i] = view(s.camera)
    return result


def build():
    rows = read(LOG / "frames.json")
    assert len(rows) == COUNT and all(i == r["frame"] for i, r in enumerate(rows))
    unit = [i for i, r in enumerate(rows) if r["folder"] == "additional"]
    refs = evaluation(open_scene("unit"), unit) if unit else {}
    control = evaluation(open_scene("control-locked"), CONTROL_FRAMES)
    s = open_scene("locked")
    master = evaluation(
        s, sorted(set(range(COUNT)).difference(unit).union(CONTROL_FRAMES))
    )
    err = max(float(np.max(np.abs(control[i] - master[i]))) for i in control)
    assert err < 0.00001, err
    target = [refs[i] if i in refs else master[i] for i in range(COUNT)]
    cams = {("master", shot(i)): s.objects[PREFIX + shot(i)] for i in range(COUNT)}
    if unit:
        # One animated camera can cover two consecutive original cuts.
        # Retain both animation blocks if the source had two cameras.
        names = sorted({shot(i) for i in unit})
        with bpy.data.libraries.load(str(OUT / "unit.blend"), link=False) as (
            _,
            loaded,
        ):
            loaded.objects = [PREFIX + n for n in names]
        for n, ob in zip(names, loaded.objects):
            assert ob.type == "CAMERA"
            s.collection.objects.link(ob)
            ob.name = "CAM / Additional / " + n
            # Appending creates a reuse hint to unit.blend even without a
            # library link. Localize the optics and discard that weak path.
            original = ob.data
            ob.data = original.copy()
            ob.data.name = ob.name
            if not original.users:
                bpy.data.cameras.remove(original)
            cams[("additional", n)] = ob
    s.timeline_markers.clear()
    s = photography.prepare(1280, 6, "GPU")
    s.render.resolution_y = 576
    s.frame_end = COUNT
    s.cycles.max_bounces = 3
    s.cycles.diffuse_bounces = 1
    s.cycles.glossy_bounces = 2
    s.cycles.transmission_bounces = 3
    s.cycles.volume_bounces = 0
    s.cycles.volume_step_rate = 2
    s.cycles.sample_clamp_direct = 20
    s.render.image_settings.compression = 5
    s.render.image_settings.color_depth = "8"
    s.render.use_motion_blur = True
    s.render.filepath = "//conformed/"
    s.frame_set(1)
    cuts = []
    previous = None
    for i, r in enumerate(rows):
        key = (r["folder"], shot(i))
        if key != previous:
            ob = cams[key]
            m = s.timeline_markers.new(r["camera"], frame=i + 1)
            m.camera = ob
            s.render.motion_blur_shutter = r["shutter"]
            s.keyframe_insert("render.motion_blur_shutter", frame=i + 1)
            cuts.append(
                dict(at=i, label=r["camera"], camera=ob.name, shutter=r["shutter"])
            )
        previous = key
    if s.animation_data:
        for fc in s.animation_data.action.fcurves:
            if fc.data_path == "render.motion_blur_shutter":
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"
    s.frame_set(1)
    bpy.context.preferences.filepaths.save_version = 0
    path = OUT / "final.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path))
    s = bpy.context.scene
    max_dev = 0.0
    for i, r in enumerate(rows):
        s.frame_set(i + 1)
        max_dev = max(max_dev, float(np.max(np.abs(view(s.camera) - target[i]))))
        assert abs(s.render.motion_blur_shutter - r["shutter"]) < 1.0e-5, i
    assert max_dev < 0.0001, max_dev
    external = bpy.utils.blend_paths(absolute=True, packed=False)
    assert not external, external
    result = dict(
        sha=sha(path),
        frames=COUNT,
        cuts=cuts,
        external=external,
        max_camera_deviation=max_dev,
        control_frames=CONTROL_FRAMES,
        max_control_camera_deviation=err,
        sources={r["folder"]: r["source_sha"] for r in rows},
    )
    write(LOG / "final.json", result)
    print("CONFORM", len(cuts), "markers", max_dev, err, result["sha"])


if __name__ == "__main__":
    build()
