"""Bake the original street geometry at the prior low camera and an unseen dolly."""

import os

os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
import importlib.util
import json
from itertools import chain
from pathlib import Path
from time import monotonic

import bpy
import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT = REPO / ".runtime/harbor/atlas"


def module(path):
    spec = importlib.util.spec_from_file_location("harbor_" + path.stem, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


s = module(REPO / "research/2026-12-18-atlas/street-depth.py")
new = module(HERE / "new-camera.py")


def run():
    state = np.load(s.SWITCHYARD / "physics/state.npz")["state"]
    ev = s.actual_events()
    scene, cam = s.configure_scene(OUT)
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    data = {}
    for name in ("low", "dolly"):
        root = OUT / name
        root.mkdir(exist_ok=True)
        rigs = [
            s.camera(state, f / 24, ev, "witness")
            if name == "low"
            else new.harbor_dolly(state, f / 24)
            for f in range(1224, 1320)
        ]
        data[name] = rigs
        (root / "poses.json").write_text(
            json.dumps(
                [s.camera_record(i + 1224, rig, name) for i, rig in enumerate(rigs)]
            )
        )
    ts = monotonic()
    # The original 6 low-angle frames are re-used as texture sources in variant 2.
    first = [0, 14, 28, 49, 72, 95]
    for name, i in chain(
        (("low", i) for i in first),
        (
            (name, i)
            for i in range(96)
            for name in ("dolly", "low")
            if name != "low" or i not in first
        ),
    ):
        root = OUT / name
        if (root / f"z{i:02}.png").exists():
            continue
        fr = 1224 + i
        scene.frame_set(fr)
        s.set_blender_camera(cam, data[name][i])
        bpy.context.view_layer.update()
        bpy.ops.render.render()
        mask_path = s.locate(OUT / "raw-mask", "m", fr)
        depth_path = s.locate(OUT / "raw-depth", "z", fr)
        mask = cv2.imread(str(mask_path), 0)
        Z = s.planar_depth(s.read_blender_exr(depth_path), {})
        assert mask.shape == Z.shape == (720, 1280)
        assert cv2.imwrite(
            str(root / f"m{i:02}.png"), (mask > 127).astype("uint8") * 255
        )
        assert cv2.imwrite(str(root / f"z{i:02}.png"), s.log_encode(Z))
        mask_path.unlink()
        depth_path.unlink()
        print(name, i, round(monotonic() - ts, 1), flush=True)


if __name__ == "__main__":
    run()
