#!/usr/bin/env python3
"""Build the post-impact native-contact vehicle-force revision."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
COUPLED = ROOT / "research/2026-12-18-harbor/coupled"
for path in (COUPLED,):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import coupled_solver  # type: ignore  # noqa: E402


def install_model_patch():
    sim, world = coupled_solver.install_model_patch()
    base_model_xml = sim.model_xml

    def model_xml() -> str:
        xml = base_model_xml()
        for name in ("police8", "police9"):
            start = xml.index(f'<body name="{name}"')
            end = xml.index("</body>", start)
            road_wheels = "".join(
                f'<geom name="{name}_road_wheel_{index}" type="sphere" '
                f'pos="{sx} {sy} .34" size=".20" contype="32" conaffinity="0" '
                'friction=".85 .02 .003" solref=".05 2.0" '
                'solimp=".90 .98 .004" density="0"/>'
                for index, (sx, sy) in enumerate(
                    ((-0.80, -1.46), (0.80, -1.46), (-0.80, 1.46), (0.80, 1.46))
                )
            )
            xml = xml[:end] + road_wheels + xml[end:]
        return xml

    sim.model_xml = model_xml
    world.sim.model_xml = model_xml
    return sim, world


def derived_sources(output: Path) -> Path:
    world_path = coupled_solver.derived_source(output)
    world = world_path.read_text()
    drive_anchor = "            drive(c,yaw,v,steer[j],damage[j],j>=3);\n"
    corrected_force = drive_anchor + """            if(j>=11&&damage[j]>.18){
                // Remove virtual suspension, tyre drive, damage brake and yaw
                // control after the real hit. Native wheel/road contacts remain.
                for(int dof=0;dof<6;dof++)d->qfrc_applied[6*j+dof]=0.;
                c.force(c.v*(-.5*1.225*.8*norm(c.v)),c.o);
                for(int geom=0;geom<m->ngeom;geom++){
                    if(m->geom_bodyid[geom]!=(j+1))continue;
                    const char* name=mj_id2name(m,mjOBJ_GEOM,geom);
                    if(name&&strstr(name,"_road_wheel_"))m->geom_conaffinity[geom]=1;
                }
            }
"""
    if world.count(drive_anchor) != 1:
        raise RuntimeError("continuous drive call changed")
    world = world.replace(drive_anchor, corrected_force)
    motion = "m->geom_pos[3*geom+axis]+=direction*increment;"
    wheel_compression = motion + """
    const char* impacted_name=mj_id2name(m,mjOBJ_GEOM,geom);
    if(increment>0.&&impacted_name&&strstr(impacted_name,"_crush_wheel_"))
        m->geom_pos[3*geom+2]+=.18;"""
    if world.count(motion) != 1:
        raise RuntimeError("coupled local travel block changed")
    world_path.write_text(world.replace(motion, wheel_compression))
    return world_path


def build(output: Path, library: Path) -> None:
    world = derived_sources(output)
    install_model_patch()
    import mujoco

    package = Path(mujoco.__file__).resolve().parent
    candidates = list(package.glob("libmujoco.*.dylib")) + list(package.glob("libmujoco.so.*"))
    if not candidates:
        raise FileNotFoundError(f"MuJoCo library not found in {package}")
    library.parent.mkdir(parents=True, exist_ok=True)
    command = [
        os.environ.get("CXX", "c++"), "-std=c++17", "-O3", "-shared", "-fPIC",
        f"-I{package / 'include'}", str(world), str(candidates[0]),
        f"-Wl,-rpath,{package}", "-o", str(library),
    ]
    subprocess.run(command, check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("library", type=Path)
    args = parser.parse_args()
    build(args.output, args.library)
    print(args.library)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
