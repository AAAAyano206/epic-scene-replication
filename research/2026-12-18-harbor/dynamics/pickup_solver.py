#!/usr/bin/env python3
"""Adapt the Switchyard solver to the licensed crew-cab pickup proxy.

The released Switchyard sources remain unchanged.  This module patches their
generated MuJoCo XML and produces a derived C++ solver in a runtime directory.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
SWITCHYARD = ROOT / "research/2026-12-17-switchyard"
STUNT = SWITCHYARD / "stunt"
PHYSICS = SWITCHYARD / "physics"

MASS_KG = 2950.0
LENGTH_M = 5.70
WIDTH_M = 2.17
HEIGHT_M = 2.03
WHEELBASE_M = 3.4415
TRACK_M = 1.571
TYRE_RADIUS_M = 0.39993
EXIT_ASSIST_START_S = 59.05
COM_LOCAL_M = (0.0, 0.05, 0.84)
BLUE_HITCH_LOCAL_M = (0.67, -2.88, 0.55)
GOLD_HITCH_LOCAL_M = (-0.67, -2.88, 0.55)
VAULT_LUGS_LOCAL_M = ((-1.22, 1.53, 0.55), (1.22, 1.53, 0.55))


def import_switchyard():
    for path in (str(STUNT), str(PHYSICS)):
        if path not in sys.path:
            sys.path.insert(0, path)
    import simulate as sim  # type: ignore
    import world  # type: ignore
    return sim, world


def install_model_patch():
    sim, world = import_switchyard()
    if not hasattr(sim, "_pickup_original_car_xml"):
        sim._pickup_original_car_xml = sim.car_xml
    original = sim._pickup_original_car_xml

    def pickup_car_xml(name: str, x: float, y: float, yaw: float, mass: float, police: bool) -> str:
        if police:
            return original(name, x, y, yaw, mass, police)
        ix, iy, iz = (
            MASS_KG * (LENGTH_M * LENGTH_M + HEIGHT_M * HEIGHT_M) / 12,
            MASS_KG * (WIDTH_M * WIDTH_M + HEIGHT_M * HEIGHT_M) / 12,
            MASS_KG * (LENGTH_M * LENGTH_M + WIDTH_M * WIDTH_M) / 12,
        )
        return f"""
    <body name="{name}" pos="{x} {y} 0" quat="{sim.quat_wxyz(yaw)}">
      <freejoint name="{name}_free"/>
      <inertial pos="{COM_LOCAL_M[0]} {COM_LOCAL_M[1]} {COM_LOCAL_M[2]}" mass="{MASS_KG}"
        diaginertia="{ix:.3f} {iy:.3f} {iz:.3f}"/>
      <geom name="{name}_lower" type="box" pos="0 0 .72" size="{WIDTH_M*.47} {LENGTH_M*.47} .30"
        contype="2" conaffinity="7" friction=".55 .015 .002" solref=".014 1.5" solimp=".97 .995 .002" density="0"/>
      <geom name="{name}_upper" type="box" pos="0 .15 {HEIGHT_M*.67}" size="{WIDTH_M*.39} {LENGTH_M*.31} {HEIGHT_M*.25}"
        contype="2" conaffinity="7" friction=".48 .012 .002" solref=".014 1.5" solimp=".97 .995 .002" density="0"/>
    </body>"""

    sim.car_xml = pickup_car_xml
    world.sim.car_xml = pickup_car_xml
    return sim, world


def derived_sources(output: Path, structural_feedback: bool = False) -> tuple[Path, Path]:
    output.mkdir(parents=True, exist_ok=True)
    sweep = (STUNT / "sweep.cpp").read_text()
    old_drive = "const double mass=police?1900:2860,track=police?.8:.86,wb=police?1.46:1.59;"
    new_drive = (
        f"const double mass=police?1900:{MASS_KG:g},track=police?.8:{TRACK_M/2:.7g},"
        f"wb=police?1.46:{WHEELBASE_M/2:.7g};"
    )
    if sweep.count(old_drive) != 1:
        raise RuntimeError("Switchyard sweep.cpp vehicle constants changed")
    sweep = sweep.replace(old_drive, new_drive)
    sweep_path = output / "sweep-pickup.cpp"
    sweep_path.write_text(sweep)

    world = (STUNT / "world.cpp").read_text().replace(
        '#include "sweep.cpp"', '#include "sweep-pickup.cpp"\n#include <cstdio>'
    )
    old_hitches = (
        "V p=c.p-c.y*2.64+c.z*.54,q=b.p+b.x*(i==0?-1.22:1.22)+b.y*1.53-b.z*.85;"
    )
    new_hitches = (
        "V p=c.p+c.x*(i==0?.67:-.67)-c.y*2.88+c.z*.55,"
        "q=b.p+b.x*(i==0?-1.22:1.22)+b.y*1.53-b.z*.85;"
    )
    if world.count(old_hitches) != 1:
        raise RuntimeError("Switchyard world.cpp hitch expression changed")
    world = world.replace(old_hitches, new_hitches)
    old_damage_drive = (
        "if(j>=3&&damage[j]>.20){yaw=atan2(-c.y[0],c.y[1]);v=0;}\n"
        "            // Apply sustained countersteer on exit. Never write body transforms."
    )
    feedback = (
        "if(j>=3&&damage[j]>.20){yaw=atan2(-c.y[0],c.y[1]);v=0;}\n"
        "            // Coarse two-way crush proxy. A direct shell impulse reduces the\n"
        "            // collision envelope before the next native solver step, so the\n"
        "            // deformed roof/door support cannot behave like an intact box.\n"
        "            if(j>=11&&damage[j]>.05){\n"
        "                char upper_name[32],lower_name[32];\n"
        "                snprintf(upper_name,sizeof(upper_name),\"police%d_upper\",j-3);\n"
        "                snprintf(lower_name,sizeof(lower_name),\"police%d_lower\",j-3);\n"
        "                int ug=mj_name2id(m,mjOBJ_GEOM,upper_name),lg=mj_name2id(m,mjOBJ_GEOM,lower_name);\n"
        "                double q=clamp(damage[j],0.,1.);\n"
        "                if(ug>=0){m->geom_size[3*ug]=.7722*(1.-.22*q);m->geom_size[3*ug+2]=.4*(1.-.45*q);m->geom_pos[3*ug+2]=.672+m->geom_size[3*ug+2];}\n"
        "                if(lg>=0)m->geom_size[3*lg]=.9306*(1.-.10*q);\n"
        "            }\n"
        "            // Apply sustained countersteer on exit. Never write body transforms."
    )
    if world.count(old_damage_drive) != 1:
        raise RuntimeError("Switchyard world.cpp damage block changed")
    if structural_feedback:
        world = world.replace(old_damage_drive, feedback)
    old_assist = "time-53.15"
    if world.count(old_assist) != 2:
        raise RuntimeError("Switchyard world.cpp exit-assist timing changed")
    world = world.replace(old_assist, f"time-{EXIT_ASSIST_START_S:g}")
    world_path = output / "world-pickup.cpp"
    world_path.write_text(world)
    return sweep_path, world_path


def build_library(output: Path, library: Path, structural_feedback: bool = False) -> None:
    _sweep, world = derived_sources(output, structural_feedback)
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


def add_final_bend_speed(world, boost_mps: float) -> None:
    """Avoid an unsafe overrun while preserving the first two bends."""
    _sim, world_module = import_switchyard()
    station = np.arange(len(world.ctrl)) * 0.05
    window = world_module.slowstep(station, 850, 900) * (1 - world_module.slowstep(station, 990, 1050))
    world.ctrl[:, 4:6] += boost_mps * window[:, None]


def add_final_bend_separation(world, extra_m: float) -> None:
    """Open the tow pair before the last bend without changing earlier acts.

    The source controls already contain two target points.  Moving those points
    apart along their instantaneous cross-lane axis preserves the route and
    speed commands while keeping the full solve causal.  The ramp begins before
    the final bend and returns to the ordinary lane targets after both impacts.
    """
    _sim, world_module = import_switchyard()
    station = np.arange(len(world.ctrl)) * 0.05
    window = world_module.slowstep(station, 840, 900) * (
        1.0 - world_module.slowstep(station, 952, 960)
    )
    across = world.ctrl[:, 2:4] - world.ctrl[:, :2]
    across /= np.maximum(np.linalg.norm(across, axis=1, keepdims=True), 1e-9)
    offset = across * (extra_m * window[:, None])
    world.ctrl[:, :2] -= offset
    world.ctrl[:, 2:4] += offset


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path, help="runtime source directory")
    parser.add_argument("library", type=Path, help="compiled solver library")
    parser.add_argument("--structural-feedback", action="store_true")
    args = parser.parse_args()
    build_library(args.output, args.library, args.structural_feedback)
    print(args.library)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
