#!/usr/bin/env python3
"""Build a local-panel plastic-crush variant of the pickup finale solver.

Only police8 and police9 receive the experimental shell.  Their initial rigid
envelope is tiled by named side/front/rear panels backed by a smaller rigid
core.  A panel can translate inward only after that exact geom participates in
a native MuJoCo contact.  No body transform or artificial rollover force is
written by this experiment.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
DYNAMICS = ROOT / "research/2026-12-18-harbor/dynamics"
if str(DYNAMICS) not in sys.path:
    sys.path.insert(0, str(DYNAMICS))

import pickup_solver  # type: ignore  # noqa: E402


YIELD_IMPULSE_NS = 1200.0
EFFECTIVE_MASS_KG = 1350.0


def _geom(
    name: str,
    pos: tuple[float, float, float],
    size: tuple[float, float, float],
    axis: int = 0,
    direction: int = 0,
    max_travel: float = 0.0,
    resistance_n: float = 0.0,
) -> str:
    p = " ".join(map(str, pos))
    s = " ".join(map(str, size))
    user = f"{axis} {direction} {pos[axis]} {max_travel} {resistance_n}"
    return (
        f'<geom name="{name}" type="box" pos="{p}" size="{s}" '
        f'user="{user}" contype="2" conaffinity="7" friction=".52 .014 .002" '
        'solref=".014 1.5" solimp=".97 .995 .002" density="0"/>'
    )


def _coupled_police_xml(sim, name: str, x: float, y: float, yaw: float, mass: float) -> str:
    length, width, roof = 5.05, 1.98, 1.60
    ix = mass * (length * length + roof * roof) / 12
    iy = mass * (width * width + roof * roof) / 12
    iz = mass * (length * length + width * width) / 12
    panels: list[str] = []

    # The lower shell keeps the original 0.9306 x 2.3735 x 0.30 envelope.
    # Three side zones on each flank localise a side swipe without weakening the
    # opposite side or the whole vehicle.
    for side, direction, tag in ((-1, 1, "l"), (1, -1, "r")):
        for index, centre_y in enumerate((-1.58, 0.0, 1.58)):
            panels.append(
                _geom(
                    f"{name}_crush_lower_{tag}{index}",
                    (side * 0.8306, centre_y, 0.72),
                    (0.10, 0.79, 0.30),
                    0,
                    direction,
                    0.30,
                    185000.0,
                )
            )
    for centre_y, direction, tag in ((-2.2735, 1, "rear"), (2.2735, -1, "front")):
        panels.append(
            _geom(
                f"{name}_crush_lower_{tag}",
                (0.0, centre_y, 0.72),
                (0.73, 0.10, 0.30),
                1,
                direction,
                0.38,
                220000.0,
            )
        )
    panels.append(
        _geom(f"{name}_lower_core", (0.0, 0.0, 0.72), (0.55, 2.16, 0.30))
    )

    # Upper door/quarter zones tile the original 0.7722 x 1.5655 x 0.40 box.
    for side, direction, tag in ((-1, 1, "l"), (1, -1, "r")):
        for index, centre_y in enumerate((-0.895, 0.15, 1.195)):
            panels.append(
                _geom(
                    f"{name}_crush_upper_{tag}{index}",
                    (side * 0.6922, centre_y, 1.072),
                    (0.08, 0.523, 0.40),
                    0,
                    direction,
                    0.24,
                    145000.0,
                )
            )
    for centre_y, direction, tag in ((-1.3355, 1, "rear"), (1.6355, -1, "front")):
        panels.append(
            _geom(
                f"{name}_crush_upper_{tag}",
                (0.0, centre_y, 1.072),
                (0.60, 0.08, 0.40),
                1,
                direction,
                0.30,
                170000.0,
            )
        )
    panels.append(
        _geom(f"{name}_upper_core", (0.0, 0.15, 1.072), (0.46, 1.36, 0.40))
    )

    trips = "\n".join(
        f'<geom name="{name}_crush_wheel_{index}" type="sphere" pos="{sx} {sy} .34" size=".34" '
        f'user="0 {1 if sx < 0 else -1} {sx} .18 260000" '
        'contype="8" conaffinity="16" friction="1.20 .025 .004" '
        'solref=".008 1.6" solimp=".99 .999 .001" density="0"/>'
        for index, (sx, sy) in enumerate(
            ((-0.80, -1.46), (0.80, -1.46), (-0.80, 1.46), (0.80, 1.46))
        )
    )
    return f"""
    <body name="{name}" pos="{x} {y} 0" quat="{sim.quat_wxyz(yaw)}">
      <freejoint name="{name}_free"/>
      <inertial pos="0 0 {roof * .49}" mass="{mass}"
        diaginertia="{ix:.3f} {iy:.3f} {iz:.3f}"/>
      {''.join(panels)}
      {trips}
    </body>"""


def install_model_patch():
    sim, world = pickup_solver.install_model_patch()
    base_car_xml = sim.car_xml
    base_model_xml = sim.model_xml

    def car_xml(name: str, x: float, y: float, yaw: float, mass: float, police: bool) -> str:
        if name in ("police8", "police9"):
            return _coupled_police_xml(sim, name, x, y, yaw, mass)
        return base_car_xml(name, x, y, yaw, mass, police)

    def model_xml() -> str:
        xml = base_model_xml()
        marker = '<size nconmax="300" njmax="1200"/>'
        replacement = '<size nconmax="600" njmax="2400" nuser_geom="5"/>'
        if xml.count(marker) != 1:
            raise RuntimeError("Switchyard MuJoCo size declaration changed")
        return xml.replace(marker, replacement)

    sim.car_xml = car_xml
    sim.model_xml = model_xml
    world.sim.car_xml = car_xml
    world.sim.model_xml = model_xml
    return sim, world


def derived_source(output: Path) -> Path:
    _sweep, source = pickup_solver.derived_sources(output, structural_feedback=False)
    text = source.read_text()
    helper = f"""
// Local plastic travel for a geom that actually participated in contact.
// geom_user = axis, inward direction, initial centre, max travel, resistance N.
double local_panel_crush(mjModel* m,int geom,double impulse){{
    if(geom<0||m->nuser_geom<5)return 0.;
    double* u=m->geom_user+geom*m->nuser_geom;
    #ifdef COUPLED_TRACE_CONTACTS
    if(u[3]>0.&&impulse>1.)fprintf(stderr,"COUPLED_PANEL %s %.3f\\n",mj_id2name(m,mjOBJ_GEOM,geom),impulse);
    #endif
    if(u[3]<=0.||u[4]<=0.||impulse<={YIELD_IMPULSE_NS:g})return 0.;
    int axis=(int)u[0];double direction=u[1];
    double current=m->geom_pos[3*geom+axis];
    double travel=direction*(current-u[2]);
    double remaining=max(0.,u[3]-travel);
    double energy=(impulse*impulse-{YIELD_IMPULSE_NS:g}*{YIELD_IMPULSE_NS:g})/(2.*{EFFECTIVE_MASS_KG:g});
    double increment=min(remaining,max(0.,energy/u[4]));
    m->geom_pos[3*geom+axis]+=direction*increment;
    return increment;
}}
"""
    anchor = "double heading(V p,const double*q){"
    if text.count(anchor) != 1:
        raise RuntimeError("derived pickup solver heading anchor changed")
    text = text.replace(anchor, helper + "\n" + anchor)
    contact = "double a=abs(f[0])*dt;"
    coupled = (
        contact
        + "\n#ifdef COUPLED_TRACE_CONTACTS"
        + "\n            if(i==2&&j>=11&&a>700){"
        + "fprintf(stderr,\"COUPLED_CONTACT %.5f %s %s %.3f\\n\",time,"
        + "mj_id2name(m,mjOBJ_GEOM,con.geom1),mj_id2name(m,mjOBJ_GEOM,con.geom2),a);}"
        + "\n#endif"
        + "\n            local_panel_crush(m,con.geom1,a);"
        + "\n            local_panel_crush(m,con.geom2,a);"
    )
    if text.count(contact) != 1:
        raise RuntimeError("derived pickup solver contact anchor changed")
    text = text.replace(contact, coupled)
    source.write_text(text)
    return source


def build(output: Path, library: Path, trace_contacts: bool = False) -> None:
    source = derived_source(output)
    install_model_patch()
    import mujoco

    package = Path(mujoco.__file__).resolve().parent
    candidates = list(package.glob("libmujoco.*.dylib")) + list(package.glob("libmujoco.so.*"))
    if not candidates:
        raise FileNotFoundError(f"MuJoCo library not found in {package}")
    library.parent.mkdir(parents=True, exist_ok=True)
    command = [
        os.environ.get("CXX", "c++"),
        "-std=c++17",
        "-O3",
        "-shared",
        "-fPIC",
    ]
    if trace_contacts:
        command.append("-DCOUPLED_TRACE_CONTACTS")
    command.extend([
        f"-I{package / 'include'}",
        str(source),
        str(candidates[0]),
        f"-Wl,-rpath,{package}",
        "-o",
        str(library),
    ])
    subprocess.run(command, check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("library", type=Path)
    parser.add_argument("--trace-contacts", action="store_true")
    args = parser.parse_args()
    build(args.output, args.library, args.trace_contacts)
    print(args.library)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
