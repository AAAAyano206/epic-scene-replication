#!/usr/bin/env python3
"""Create the private shader view used by the locked-damage retake.

The inherited vertex program applies a late safety-cell sill response after
the vault has left the struck side. That response is valid for the internal
rocker member, but it must not keep folding the already-dented exterior door
skin. This transformation suppresses only that late exterior-sill coupling.
Roof rails and window pillars keep their independent ground-load response.
"""

from __future__ import annotations

import argparse
from pathlib import Path


def transform(source: str) -> str:
    old = """   float sillShift=response.z*structure.z*innerFollow;
   p.z-=railDrop+pillarShort+.16*sillShift;
"""
    new = """   float sillShift=response.z*structure.z*innerFollow;
   // Lock only painted exterior sheet below the window-frame load paths.
   // Negative local X is vehicle left. At .675 s the vault is separated and
   // damage has reached its persistent plastic state. Roof and pillar
   // memberships are deliberately excluded from this gate.
   bool lockedLeftSheet=(time>.675&&pos.x<-.08&&pos.z>-.55&&pos.z<.58
                         &&pos.y>-2.05&&pos.y<1.35&&(mat==0||mat==1)
                         &&max(structure.x,structure.y)<.02);
   if(lockedLeftSheet)sillShift=0.;
   p.z-=railDrop+pillarShort+.16*sillShift;
"""
    if old not in source:
        raise ValueError("sill coupling anchor not found")
    source = source.replace(
        "uniform float spin,damage,sidewear;",
        "uniform float spin,damage,sidewear,time;",
    )
    source = source.replace(old, new)
    if source.count("lockedLeftSheet") != 2:
        raise AssertionError("shader transformation was not singular")
    return source


def build(source_stage: Path, destination_root: Path) -> Path:
    stage = destination_root / "stage"
    stage.mkdir(parents=True, exist_ok=True)
    for name in ("print.frag", "surface.vert", "surface.frag"):
        target = stage / name
        if target.is_symlink():
            target.unlink()
        if not target.exists():
            target.symlink_to(source_stage / name)
    fleet = destination_root / "fleet"
    if fleet.is_symlink():
        fleet.unlink()
    if not fleet.exists():
        fleet.symlink_to(source_stage.parent / "fleet")

    # Keep the inherited Taurus package read-only, except for the generated
    # rear-lamp fixture. The old ellipsoid stood 134 mm proud of the rear and
    # looked detached when the car was inverted. A 60 mm lens sits flush with
    # the rear panel without altering any body or collision vertices.
    source_taurus = source_stage.parent / "taurus"
    taurus = destination_root / "taurus"
    if taurus.is_symlink():
        taurus.unlink()
    taurus.mkdir(exist_ok=True)
    for source in source_taurus.iterdir():
        if source.name == "trim.py":
            continue
        target = taurus / source.name
        if not target.exists():
            target.symlink_to(source)
    trim = (source_taurus / "trim.py").read_text()
    old_lamp = "lens((h*.659,-2.266,.11),(.237,.134,.119),9,h*.51)"
    new_lamp = "lens((h*.659,-2.185,.018),(.205,.060,.075),9,h*.51)"
    if trim.count(old_lamp) != 1:
        raise ValueError("rear lamp anchor not found")
    (taurus / "trim.py").write_text(trim.replace(old_lamp, new_lamp))
    output = stage / "camera.vert"
    output.write_text(transform((source_stage / "camera.vert").read_text()))
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source_stage", type=Path)
    parser.add_argument("destination_root", type=Path)
    args = parser.parse_args()
    print(build(args.source_stage, args.destination_root))


if __name__ == "__main__":
    main()
