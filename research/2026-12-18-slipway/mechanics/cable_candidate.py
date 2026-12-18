#!/usr/bin/env python3
"""Build a calibrated-strength cable-to-body contact candidate."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
CONTACT = ROOT / "research/2026-12-18-harbor/contact"
if str(CONTACT) not in sys.path:
    sys.path.insert(0, str(CONTACT))
import contact_solver  # type: ignore  # noqa: E402


def build(output: Path, library: Path, stiffness: float, damping: float, cap: float) -> None:
    source = contact_solver.derived_sources(output)
    text = source.read_text()
    anchor = (
        "V delta=p+(q-p)*(k/18.)-cop.p;\n"
        "                    if(abs(dot(delta,cop.x))<1.0&&abs(dot(delta,cop.y))<2.525"
        "&&abs(dot(delta,cop.z)-.8)<.75){overlap+=dt;break;}"
    )
    replacement = f"""double alpha=k/18.;
                    V cable_point=p+(q-p)*alpha,delta=cable_point-cop.p;
                    double lx=dot(delta,cop.x),ly=dot(delta,cop.y),lz=dot(delta,cop.z)-.8;
                    if(abs(lx)<1.0&&abs(ly)<2.525&&abs(lz)<.75){{
                        overlap+=dt;
                        if(j>=11&&belt[i]>1.){{
                            double gapx=1.0-abs(lx),gapy=2.525-abs(ly),gapz=.75-abs(lz);
                            V normal=cop.x*copysign(1.,lx);double depth=gapx;
                            if(gapy<depth){{depth=gapy;normal=cop.y*copysign(1.,ly);}}
                            if(gapz<depth){{depth=gapz;normal=cop.z*copysign(1.,lz);}}
                            V relative=c.vel(p)*(1.-alpha)+b.vel(q)*alpha-cop.vel(cable_point);
                            double force=clamp({stiffness:.1f}*depth+{damping:.1f}*max(0.,-dot(relative,normal)),0.,{cap:.1f});
                            V reaction=normal*force;
                            cop.force(reaction*(-1.),cable_point);
                            c.force(reaction*(1.-alpha),p);
                            b.force(reaction*alpha,q);
                        }}
                        break;
                    }}"""
    if text.count(anchor) != 1:
        raise RuntimeError("cable overlap block changed")
    source.write_text(text.replace(anchor, replacement))
    import mujoco
    package = Path(mujoco.__file__).resolve().parent
    candidates = list(package.glob("libmujoco.*.dylib")) + list(package.glob("libmujoco.so.*"))
    if not candidates:
        raise FileNotFoundError(f"MuJoCo library not found in {package}")
    library.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        os.environ.get("CXX", "c++"), "-std=c++17", "-O3", "-shared", "-fPIC",
        f"-I{package / 'include'}", str(source), str(candidates[0]),
        f"-Wl,-rpath,{package}", "-o", str(library),
    ], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("library", type=Path)
    parser.add_argument("--stiffness", type=float, default=12_000.0)
    parser.add_argument("--damping", type=float, default=500.0)
    parser.add_argument("--cap", type=float, default=9_000.0)
    args = parser.parse_args()
    build(args.output, args.library, args.stiffness, args.damping, args.cap)
    print(args.library)
