#!/usr/bin/env python3
"""Render one complete forward replay through Rebar F's native 3D renderer.

Only the police/vault/tow/cable/contact state is replaced.  Camera code,
vehicle mesh, deformation, tyres, light response and photographic plate
sequence remain those of Rebar F, which makes the three replays comparable.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
REBAR = ROOT / "research/2026-12-23-rebar/programs"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scale", choices=("090", "100", "110"), required=True)
    parser.add_argument("--rate", type=int, choices=(0, 24, 120), default=120)
    args = parser.parse_args()
    state_path = ROOT / f"research/2026-12-23-forge/substeps/evidence/forward-roof-{args.scale}.csv"
    contact_path = ROOT / f"research/2026-12-23-forge/substeps/evidence/contacts-roof-{args.scale}.csv"
    state = np.genfromtxt(state_path, delimiter=",", names=True).view(np.recarray)
    contact = np.genfromtxt(contact_path, delimiter=",", names=True).reshape(480, 4).view(np.recarray)
    assert len(state) == 480 and np.array_equal(state.tick, np.arange(480))

    sys.path.insert(0, str(REBAR))
    import props
    import render
    # Camera modules imported by render retain the published parent state.
    # Geometry and moving objects consume this replay's complete state.
    props.a = state
    props.p = contact
    render.a = state
    render.props.a = state
    render.props.p = contact

    stage = HERE / "frames" / args.scale
    output_name = f"replay-{args.scale}"
    render.run("support", args.rate, stage, output_name)
    camera_path = ROOT / "research/2026-12-23-rebar/evidence/camera.npz"
    report = {
        "scale": args.scale,
        "state": str(state_path.relative_to(ROOT)), "state_sha256": sha(state_path),
        "contacts": str(contact_path.relative_to(ROOT)), "contacts_sha256": sha(contact_path),
        "camera_source": "Rebar F parent camera, held fixed across 090/100/110",
        "camera_cache_sha256": sha(camera_path) if camera_path.exists() else None,
        "plate_source": "96 Málaga Extract 04 photographic time plates; registered fallback, not novel-view 3DGS",
        "render_variant": "support", "rate": args.rate,
    }
    (stage / "render.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
