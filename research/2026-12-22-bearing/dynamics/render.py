#!/usr/bin/env python3
"""Render the locked Bearing feedback pose with the inherited Axle camera."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import sys
import time

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNTIME = ROOT / ".runtime/bearing-motion"
AXLE = ROOT / "research/2026-12-22-axle"
HIT = 6433 * 5
FRAMES = 480

spec = importlib.util.spec_from_file_location("bearing_axle_base", AXLE / "structure/render.py")
if spec is None or spec.loader is None:
    raise RuntimeError("cannot load Axle renderer")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
base.OUTPUT = HERE
base.SCRATCH = RUNTIME
base.CACHE_PATH = RUNTIME / "buckle-feedback.npz"
base.STRUCTURE_PATH = RUNTIME / "structure-feedback.npz"
base.EVENT_START = json.loads((HERE / "solve.json").read_text())["secondary_glass_event_frame_for_render"]
base.coupling.RUNTIME = RUNTIME / "view"
base.r.RUNTIME = base.coupling.RUNTIME
ROOT = base.ROOT
r = base.r
coupling = base.coupling
prepare_runtime = base.prepare_runtime
prepare_project = base.prepare_project
delay_secondary_events = base.delay_secondary_events


def corrected_world(original_init, *args, **kwargs):
    from setup import apply

    world, scene = original_init(*args, **kwargs)
    apply(world)
    delay_secondary_events(world["events"])
    return world, scene


def main() -> None:
    started = time.monotonic()
    prepare_runtime()
    project_root = prepare_project()
    os.environ.update(RIVET_ASSETS=str(coupling.RUNTIME / "assets-root"), TAURUS="1", BUCKLE="1")
    sys.path.insert(0, str(r.SOURCE_STAGE))
    import project
    project.D = project_root
    import fixtures
    import production

    def markers(items, tick):
        del items, tick
        for y in (12.0, 24.0, 36.0, 48.0, 60.0):
            yield np.array([12.06, y, 0.492]), np.eye(3)

    fixtures.objects = markers
    original_init = production.init
    production.init = lambda *args, **kwargs: corrected_world(original_init, *args, **kwargs)
    fourway = base.importlib.util.module_from_spec(
        base.importlib.util.spec_from_file_location(
            "bearing_fourway", ROOT / "research/2026-12-21-fourway/plate/build.py"
        )
    )
    fourway.__spec__.loader.exec_module(fourway)
    from production import draw, init

    world, scene = init(samples=4)
    capture = fourway.install_measurement_bank(scene)
    scene.record = True
    scene.has_bank = True
    scene.prog["exportPass"] = 0
    scene.floor["exportPass"] = 0
    encoder = base.encoder(HERE / "base-120.mp4", 120)
    try:
        for relative in range(FRAMES):
            physical = HIT + relative
            cg = draw(world, scene, physical)
            ids = fourway.decode_ids(scene.mask, scene.cable)
            ids = fourway.add_debris_ids(ids, world, scene, physical)
            frame = fourway.composite(fourway.grade_plate(fourway.load_plate(relative)), cg, ids)
            encoder.stdin.write(np.ascontiguousarray(frame).tobytes())
            if relative % 60 == 0:
                print(f"render {relative:03d}/{FRAMES}", flush=True)
    finally:
        encoder.stdin.close()
        code = encoder.wait()
        capture.release()
        if code:
            raise RuntimeError(code)
    report = json.loads((HERE / "solve.json").read_text())
    report.update({
        "native_frames": 480,
        "native_fps": 120,
        "dimensions": [1344, 624],
        "renderer": scene.ctx.info.get("GL_RENDERER", "unknown"),
        "render_elapsed_seconds": round(time.monotonic() - started, 3),
        "base_120_sha256": base.sha256(HERE / "base-120.mp4"),
    })
    (HERE / "render.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    if "--controls" in sys.argv:
        from controls import main as controls_main
        controls_main()
    else:
        main()
