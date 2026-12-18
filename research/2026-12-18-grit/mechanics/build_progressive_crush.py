#!/usr/bin/env python3
"""Build a progressive wheel/structure crush variant of weak03.

The previous implementation moved a struck wheel centre upward by 180 mm in
the same 1/240 second step that registered the vault impact.  That both ended
contact early and created a visible launch.  This variant accumulates native
contact impulse and moves the hit crush geom inward at a bounded physical rate.
No force or body transform is written by this code.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


def build(source: Path, output: Path, library: Path, mujoco_package: Path,
          crush_speed_mps: float, rolling_resistance: float) -> None:
    text = source.read_text()
    old_signature = "double local_panel_crush(mjModel* m,int geom,double impulse){"
    new_signature = (
        "double local_panel_crush(mjModel* m,int geom,double impulse,"
        "double*accumulated){"
    )
    if text.count(old_signature) != 1:
        raise RuntimeError("weak03 crush helper signature changed")
    text = text.replace(old_signature, new_signature)
    old_energy = """    if(u[3]<=0.||u[4]<=0.||impulse<=1200)return 0.;
    int axis=(int)u[0];double direction=u[1];
    double current=m->geom_pos[3*geom+axis];
    double travel=direction*(current-u[2]);
    double remaining=max(0.,u[3]-travel);
    double energy=(impulse*impulse-1200*1200)/(2.*1350);
    double increment=min(remaining,max(0.,energy/u[4]));
    m->geom_pos[3*geom+axis]+=direction*increment;
    const char* impacted_name=mj_id2name(m,mjOBJ_GEOM,geom);
    if(increment>0.&&impacted_name&&strstr(impacted_name,"_crush_wheel_"))
        m->geom_pos[3*geom+2]+=.18;
    return increment;
}"""
    new_energy = """    if(u[3]<=0.||u[4]<=0.||impulse<=0.)return 0.;
    accumulated[geom]+=impulse;
    if(accumulated[geom]<=1200.)return 0.;
    int axis=(int)u[0];double direction=u[1];
    double current=m->geom_pos[3*geom+axis];
    double travel=max(0.,direction*(current-u[2]));
    double remaining=max(0.,u[3]-travel);
    double energy=(accumulated[geom]*accumulated[geom]-1200.*1200.)/(2.*1350.);
    double target=min(u[3],max(0.,energy/u[4]));
    // A bounded crush-front speed, not an extra force.  Contact
    // remains responsible for every change in linear and angular momentum.
    double increment=min(remaining,min(max(0.,target-travel),dt*CRUSH_SPEED));
    m->geom_pos[3*geom+axis]+=direction*increment;
    const char* impacted_name=mj_id2name(m,mjOBJ_GEOM,geom);
    if(increment>0.&&impacted_name&&strstr(impacted_name,"_crush_wheel_"))
        m->geom_pos[3*geom+2]+=increment;
    return increment;
}"""
    new_energy = new_energy.replace("CRUSH_SPEED", f"{crush_speed_mps:.9g}")
    if text.count(old_energy) != 1:
        raise RuntimeError("weak03 crush helper body changed")
    text = text.replace(old_energy, new_energy)
    drag = 'c.force(c.v*(-.5*1.225*.8*norm(c.v)),c.o);'
    if text.count(drag) != 1:
        raise RuntimeError("weak03 post-hit drag anchor changed")
    rolling = drag + f"""
                V road_velocity=flat(c.v);double road_speed=norm(road_velocity);
                if(road_speed>1e-6){{
                    double rolling_force=min({rolling_resistance:.9g}*1900.*9.81,
                                             1900.*road_speed/dt);
                    c.force(road_velocity*(-rolling_force/road_speed),c.o);
                }}"""
    text = text.replace(drag, rolling)
    loop_anchor = (
        "double contact[2]={-1,-1},imp[2]={},roll[2]={},height[2]={},"
        "touch=0,overlap=0,peak=0,vend=0,other=0,old=0,escape=0;"
    )
    if text.count(loop_anchor) != 1:
        raise RuntimeError("weak03 live-state anchor changed")
    text = text.replace(
        loop_anchor,
        loop_anchor + "\n    vector<double> accumulated(m->ngeom,0.);",
    )
    if text.count("local_panel_crush(m,con.geom1,a);") != 1:
        raise RuntimeError("weak03 first crush call changed")
    text = text.replace(
        "local_panel_crush(m,con.geom1,a);",
        "local_panel_crush(m,con.geom1,a,accumulated.data());",
    ).replace(
        "local_panel_crush(m,con.geom2,a);",
        "local_panel_crush(m,con.geom2,a,accumulated.data());",
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text)
    candidates = sorted(mujoco_package.glob("libmujoco.[0-9]*.dylib"))
    if not candidates:
        candidates = sorted(mujoco_package.glob("libmujoco.so.*"))
    if not candidates:
        raise FileNotFoundError("MuJoCo runtime library not found")
    command = [
        "c++", "-std=c++17", "-O3", "-shared", "-fPIC",
        f"-I{mujoco_package / 'include'}", f"-I{source.parent}",
        str(output), str(candidates[-1]),
        f"-Wl,-rpath,{mujoco_package}", "-o", str(library),
    ]
    subprocess.run(command, check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--mujoco-package", type=Path, required=True)
    parser.add_argument("--crush-speed-mps", type=float, default=2.4)
    parser.add_argument("--rolling-resistance", type=float, default=.008)
    args = parser.parse_args()
    if not 0.1 <= args.crush_speed_mps <= 50.0:
        parser.error("--crush-speed-mps must be between 0.1 and 50")
    if not 0 <= args.rolling_resistance <= .03:
        parser.error("--rolling-resistance must be between 0 and .03")
    build(
        args.source, args.output, args.library, args.mujoco_package,
        args.crush_speed_mps, args.rolling_resistance,
    )
    print(args.library)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
