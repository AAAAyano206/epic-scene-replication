#!/usr/bin/env python3
"""G50: render real multi-surface 3D support views (correct roll vs roll-sign reversed).

Runs on the Mac with the project's existing headless GL runtime:
  .runtime/gl/bin/python research/2026-12-24-g50/tools/support_views.py [correct|reversed ...]

Unlike G49 query re-projection these are independent photographic 3D renders
used only as *input references/keyframes* to the native Ref2VA model. They are
never warped into or pasted onto a generated output. The reversed arm negates
only vehicle roll about local y; camera, road, vault, translation and timing
are identical and no horizontal mirror is used.
"""
from __future__ import annotations
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
G50 = Path(__file__).resolve().parents[1]
PROGRAMS = ROOT / "research/2026-12-23-rebar/programs"
STATES_PATH = ROOT / "research/2026-12-23-spindle/free/evidence/states.csv"

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    arms = sys.argv[1:] or ["correct", "reversed"]
    sys.path.insert(0, str(PROGRAMS))
    import render
    spec = importlib.util.spec_from_file_location("g49geom", ROOT / "research/2026-12-24-g49/tools/geometry_maps.py")
    gm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gm)
    states = np.genfromtxt(STATES_PATH, delimiter=",", names=True).view(np.recarray)
    rev, angles = gm.make_reversed_states(states)
    out = G50 / "inputs"
    meta_path = out / "support_views.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {"schema": "g50-support-views-v1", "inputs": {}, "arms": {}}
    for name, p in [("hero.png", out/"hero.png"), ("end.png", out/"end.png"), ("timing.txt", out/"timing.txt"), ("states.csv", STATES_PATH), ("sedan.glb", ROOT/"research/2026-12-17-switchyard/vehicles/assets/sedan.glb")]:
        meta["inputs"][name] = sha(p)
    for arm in arms:
        assert arm in ("correct", "reversed")
        render.a = states if arm == "correct" else rev
        d = out / f"support-{arm}"
        d.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        # The residual roof/side support audit advances every 120 Hz physics tick.
        # Evaluate all ticks in order; draw/encode only every 5th tick (24 fps).
        import cv2, time as _time
        g = render.Scene("support", np.load(ROOT / ".runtime/rebar/light.npy"))
        enc = render.encoder(d / "support.mp4", 24)
        for t in range(0, 480, 1):
            if t % 5 == 0:
                pic, seg = g.frame(t)
                enc.stdin.write(pic.tobytes())
                if t in (0, 60, 120, 155, 185, 200, 240, 300, 375, 475):
                    cv2.imwrite(str(d / f"support-{t:03}.jpg"), pic)
                if t % 60 == 0:
                    print(arm, "tick", t, round(_time.time()-t0, 1), flush=True)
            else:
                g.assemble(t)
        enc.stdin.close()
        assert enc.wait() == 0
        meta["arms"][arm] = {
            "render": str(d / "support.mp4"), "sha256": sha(d / "support.mp4"),
            "fps": 24, "frames": 96, "width": 1344, "height": 624, "duration_s": 4.0,
            "roll_axis_local_y": [0.0, 1.0, 0.0],
            "roll_sign": 1 if arm == "correct" else -1,
            "roll_angle_deg_samples": {str(f): round(float(np.degrees(angles[f*5]*(1 if arm == "correct" else -1))), 3) for f in (0, 12, 24, 31, 37, 40, 48, 60, 75, 95)},
            "render_seconds": round(time.time()-t0, 1),
        }
        meta_path.write_text(json.dumps(meta, indent=2) + "\n")
        print("DONE", arm, meta["arms"][arm]["render_seconds"], flush=True)

if __name__ == "__main__":
    main()
