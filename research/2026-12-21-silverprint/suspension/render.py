#!/usr/bin/env python3
"""Render the bidirectional correction without modifying the Rivet cache."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNTIME = ROOT / ".runtime/silverprint/suspension"
RATCHET = ROOT / "research/2026-12-21-ratchet"
sys.path.insert(0, str(RATCHET / "lock"))
import render as base_render  # noqa: E402
from prepare_shader import build  # noqa: E402


base_render.PUBLIC = HERE
base_render.OUT_120 = HERE / "coupled-120.mp4"
base_render.OUT_24 = HERE / "coupled.mp4"


def assignments(name: str, values: np.ndarray) -> str:
    lines = [f"float {name}=0.;"]
    previous = None
    for frame, value in enumerate(values):
        rounded = float(value)
        if previous is None or abs(rounded - previous) > 1e-7:
            lines.append(f"if(sampleId>={frame}) {name}={rounded:.9f};")
            previous = rounded
    return "\n".join(lines)


def prepare_project_view() -> Path:
    destination = RUNTIME / "project-root"
    shader = build(base_render.SOURCE_STAGE, destination)
    source = shader.read_text()
    lock_key = "if(lockedLeftSheet)sillShift=0.;"
    if source.count(lock_key) != 1:
        raise RuntimeError("locked exterior sheet anchor changed")
    source = source.replace(
        lock_key,
        """if(lockedLeftSheet){
    // Preserve the previously audited local side damage.  The correction below
    // is a rigid pose and suspension change, not new plastic deformation.
    response=vec4(0.);railDrop=0.;pillarShort=0.;sillShift=0.;yielded=0.;
   }""",
    )
    data = np.load(HERE / "correction.npz")
    body = assignments("coupledBodyX", data["body_x_m"])
    front = assignments("coupledFrontRoll", data["roll_rad"][:, 0])
    rear = assignments("coupledRearRoll", data["roll_rad"][:, 1])
    curb = [assignments(f"coupledCurb{index}", data["curb_x_m"][:, index]) for index in range(3)]
    anchor = " w=ori*p+centre;"
    if source.count(anchor) != 1:
        raise RuntimeError("world transform anchor changed")
    patch = anchor + """
 int sampleId=int(clamp(floor(time*120.+.5),0.,479.));
 """ + body + "\n" + front + "\n" + rear + "\n" + "\n".join(curb) + """
 if(type==2){
   float axle=mix(coupledRearRoll,coupledFrontRoll,smoothstep(-.22,.22,pos.y));
   vec3 corrected=transpose(ori)*(w-centre);
   float cs=cos(axle),sn=sin(axle);
   corrected.xz=mat2(cs,-sn,sn,cs)*corrected.xz;
   w=ori*corrected+centre;
   w.x+=coupledBodyX;
   // The penalty depth is tyre compression.  Keep the rendered sidewall on
   // the finite curb face instead of drawing the rigid tyre through concrete.
   float curbShift=w.y<9.2?coupledCurb0:(w.y<12.4?coupledCurb1:coupledCurb2);
   bool finiteCurb=w.y>6.&&w.y<13.5&&w.z<.286&&w.z>-.02;
   if(tex.x>.1&&finiteCurb){
    float face=5.614+curbShift;
    float over=max(0.,w.x-face);
    w.x-=over*smoothstep(-.02,.24,w.z);
   }
 }
 if(type==4&&mat==26&&w.x>5.6&&w.x<6.01&&w.z<.3){
   w.x+=w.y<9.2?coupledCurb0:(w.y<12.4?coupledCurb1:coupledCurb2);
 }
"""
    shader.write_text(source.replace(anchor, patch))
    return shader.parents[1]


def main() -> None:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    base_render.prepare_project_view = prepare_project_view
    result = base_render.render()
    result["schema"] = "silverprint-bidirectional-suspension-render-v1"
    result["sha256"] = {
        "coupled-120.mp4": result["sha256"].pop("locked-120.mp4"),
        "coupled.mp4": result["sha256"].pop("locked.mp4"),
    }
    report = json.loads((HERE / "report.json").read_text())
    result["coupled_solver"] = report
    result["left_damage_local_coordinates_changed"] = False
    result["shader_note"] = "Vehicle feedback is a rigid/suspension pose correction; left damage stays locked in vehicle coordinates."
    (HERE / "render.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
