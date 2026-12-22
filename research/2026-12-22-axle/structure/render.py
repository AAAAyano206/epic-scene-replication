#!/usr/bin/env python3
"""Render the contact-locked take and aligned control passes in one scene."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import time

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUTPUT = Path(os.environ.get("AXLE_OUTPUT_DIR", HERE)).resolve()
SCRATCH = Path(os.environ.get("AXLE_SCRATCH", ROOT / ".runtime/axle-structure")).resolve()
CACHE_PATH = Path(os.environ.get("AXLE_CACHE_PATH", SCRATCH / "buckle-contact-locked.npz")).resolve()
STRUCTURE_PATH = Path(os.environ.get("AXLE_STRUCTURE_PATH", SCRATCH / "structure-contact-locked.npz")).resolve()
EVENT_START = int(os.environ.get("AXLE_EVENT_START", "211"))
SILVER = HERE.parents[1] / "2026-12-21-silverprint"
sys.path.insert(0, str(SILVER / "light"))
import relight  # noqa: E402

r = relight.r
coupling = relight.coupling
coupling.RUNTIME = SCRATCH / "view"
r.RUNTIME = coupling.RUNTIME
r.PUBLIC = HERE
W, H, FRAMES = 1344, 624, 480
HIT = 6433 * 5


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encoder(path: Path, fps: int, pix: str = "bgr24", crf: int = 14) -> sp.Popen:
    command = [
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
        "-pix_fmt", pix, "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
        "-an", "-c:v", "libx264", "-threads", "2", "-preset", "fast",
        "-bf", "0", "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(path),
    ]
    return sp.Popen(command, stdin=sp.PIPE)


def prepare_runtime() -> Path:
    root = r.prepare_runtime()
    structure = root / "structure.npz"
    if structure.is_symlink() or structure.exists():
        structure.unlink()
    structure.symlink_to(STRUCTURE_PATH)
    buckle = root / "taurus/buckle.npz"
    if buckle.is_symlink() or buckle.exists():
        buckle.unlink()
    buckle.symlink_to(CACHE_PATH)
    return root


def prepare_project() -> Path:
    root = relight.modify()
    road = root / "stage/surface.frag"
    code = road.read_text().replace("specSun*grounded", ".23*specSun*grounded")
    key = " col=vec4(c,1.);"
    assert code.count(key) == 1
    code = code.replace("#version 330", "#version 330\nuniform int exportPass;", 1)
    code = code.replace(
        key,
        " if(exportPass==1)c=vec3(5./255.);\n"
        " if(exportPass==2)c=vec3(0.);\n" + key,
    )
    road.write_text(code)

    shader = root / "stage/print.frag"
    code = shader.read_text()
    assert code.count(key) == 1
    assert code.count("uniform vec3 eye;") == 1
    code = code.replace("uniform vec3 eye;", "uniform vec3 eye,centre;")
    code = code.replace("#version 330", "#version 330\nuniform int exportPass;", 1)
    parts = """
 if(exportPass==1){
   int id=7;
   if(type<4)id=extra>0?12:(type==0?1:(type==1?2:(type==3?3:4)));
   else if(mat==35)id=9;
   else if(mat==39)id=10;
   else if(mat>=40 && mat<=44)id=6;
   else if(mat==26 && w.x>5.55 && w.x<6.4 && w.y>5.9 && w.y<13.6 && w.z<.31)id=8;
   else if(mat==25 && abs(centre.x-12.06)<.002)id=11;
   c=vec3(float(id)/255.);
 }
 if(exportPass==2){
   int part=0;
   if(type==2){
     if(mat==4)part=1;             // tyre carcass and tread
     else if(mat==5)part=2;        // wheel/rim
     else if(mat==3)part=4;        // safety glass
     else if(local.z<-.20)part=3;  // underbody and lower members
     else part=5;                  // remaining body shell
   }
   c=vec3(float(part)/255.);
 }
"""
    shader.write_text(code.replace(key, parts + key))
    return root


def delay_secondary_events(events: np.ndarray) -> dict:
    relative = events[:, 9] - HIT
    affected = (relative >= 177) & (relative < 235)
    old = relative[affected].copy()
    # Inverse of build.py's contact-gated time map.
    relative[affected] = EVENT_START + (relative[affected] - 177) * (234 - EVENT_START) / 57
    events[affected, 9] = HIT + np.rint(relative[affected])
    return {
        "affected_fragments": int(affected.sum()),
        "old_frame_range": [int(old.min()), int(old.max())],
        "new_frame_range": [int(relative[affected].min()), int(relative[affected].max())],
    }


def main() -> None:
    started = time.monotonic()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    prepare_runtime()
    root = prepare_project()
    os.environ.update(RIVET_ASSETS=str(coupling.RUNTIME / "assets-root"), TAURUS="1", BUCKLE="1")
    sys.path.insert(0, str(r.SOURCE_STAGE))
    import project
    project.D = root
    import fixtures
    import production

    def markers(items, tick):
        del items, tick
        for y in (12., 24., 36., 48., 60.):
            yield np.array([12.06, y, .492]), np.eye(3)

    fixtures.objects = markers
    original_init = production.init
    dz = np.loadtxt(SILVER / "landing/dz.tsv", skiprows=1)[:, 1]

    def corrected(*args, **kwargs):
        world, scene = original_init(*args, **kwargs)
        world["pos"][HIT:HIT + FRAMES, 3, 2] += dz
        event_report.update(delay_secondary_events(world["events"]))
        return world, scene

    production.init = corrected
    fourway_spec = importlib.util.spec_from_file_location(
        "fourway_plate", ROOT / "research/2026-12-21-fourway/plate/build.py"
    )
    fourway = importlib.util.module_from_spec(fourway_spec)
    assert fourway_spec.loader is not None
    fourway_spec.loader.exec_module(fourway)
    from production import draw, init

    event_report: dict[str, object] = {}
    world, scene = init(samples=4)
    capture = fourway.install_measurement_bank(scene)
    scene.record = True
    scene.has_bank = True
    scene.prog["exportPass"] = 0
    scene.floor["exportPass"] = 0
    base = encoder(OUTPUT / "base-120.mp4", 120)
    event_report.update({"contact_gate_frame": EVENT_START})

    try:
        for relative in range(FRAMES):
            physical = HIT + relative
            cg = draw(world, scene, physical)
            object_ids = fourway.decode_ids(scene.mask, scene.cable)
            object_ids = fourway.add_debris_ids(object_ids, world, scene, physical)
            result = fourway.composite(
                fourway.grade_plate(fourway.load_plate(relative)), cg, object_ids
            )
            base.stdin.write(np.ascontiguousarray(result).tobytes())
            if relative % 60 == 0:
                print(f"render {relative:03d}/{FRAMES}", flush=True)
    finally:
        if base.stdin:
            base.stdin.close()
        codes = [base.wait()]
        capture.release()
        if codes != [0]:
            raise RuntimeError(codes)
    report = {
        "schema": "axle-contact-locked-render-v1",
        "native_frames": FRAMES,
        "native_fps": 120,
        "control_frames": 120,
        "control_fps": 30,
        "dimensions": [W, H],
        "contact_gate_frame": EVENT_START,
        "left_side_damage": "inherited locked sheet; no new side-load term",
        "rigid_trajectory": "Silverprint ground including landing dz; unchanged",
        "secondary_events": event_report,
        "sha256": {"base-120.mp4": sha256(OUTPUT / "base-120.mp4")},
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "renderer": scene.ctx.info.get("GL_RENDERER", "unknown"),
    }
    (OUTPUT / "render.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if "--controls" in sys.argv:
        import controls
        controls.main()
    elif "--audit" in sys.argv:
        import audit
        audit.main()
    elif "--solve-contact" in sys.argv:
        from contact import solve
        solve.main()
    else:
        main()
